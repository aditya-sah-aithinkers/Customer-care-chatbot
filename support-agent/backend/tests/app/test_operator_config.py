"""Operator settings from the environment (u5: FR8.1; BR1.1-BR1.3; NFR5.1, NFR5.2, NFR5.4,
NFR9.10, NFR9.13).

The settings are loaded from a plain dict, so no test reads the real .env. The start-up
refusal is also checked by importing app.config in a fresh interpreter.
"""

import dataclasses
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.operator_auth import (
    MIN_TOKEN_LENGTH,
    OperatorConfigError,
    OperatorSettings,
    load_operator_settings,
    log_operator_mode,
)

BACKEND = Path(__file__).resolve().parents[2]
TOKEN_40 = "test-operator-token-0123456789abcdefghij"
TOKEN_31 = "t" * 31


def operator_lines(caplog):
    return [
        r.getMessage() for r in caplog.records if r.getMessage().startswith("component=operator")
    ]


@pytest.mark.parametrize("env", [{}, {"OPERATOR_MODE": "off"}, {"OPERATOR_MODE": " OFF "}])
def test_mode_is_off_unless_on(env):
    settings = load_operator_settings(env)
    assert settings.mode == "off" and settings.enabled is False


def test_mode_on_with_a_long_token():
    settings = load_operator_settings({"OPERATOR_MODE": "on", "OPERATOR_TOKEN": TOKEN_40})
    assert settings.mode == "on" and settings.enabled is True
    assert settings.token == TOKEN_40
    assert MIN_TOKEN_LENGTH == 32


def test_exactly_32_characters_is_enough():
    token = "x" * 32
    assert load_operator_settings({"OPERATOR_MODE": "on", "OPERATOR_TOKEN": token}).enabled


@pytest.mark.parametrize(
    "env",
    [
        {"OPERATOR_MODE": "on", "OPERATOR_TOKEN": TOKEN_31},
        {"OPERATOR_MODE": "on", "OPERATOR_TOKEN": ""},
        {"OPERATOR_MODE": "on"},
    ],
    ids=["31-characters", "empty", "missing"],
)
def test_mode_on_refuses_a_short_or_missing_token(env, caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    with pytest.raises(OperatorConfigError) as refused:
        load_operator_settings(env)
    message = str(refused.value)
    assert "OPERATOR_TOKEN" in message and "32" in message
    if env.get("OPERATOR_TOKEN"):
        assert env["OPERATOR_TOKEN"] not in message
        assert all(env["OPERATOR_TOKEN"] not in line for line in operator_lines(caplog))
    assert operator_lines(caplog) == [
        "component=operator event=config_invalid variable=OPERATOR_TOKEN"
    ]


def test_unknown_mode_refuses_naming_the_variable(caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    with pytest.raises(OperatorConfigError) as refused:
        load_operator_settings({"OPERATOR_MODE": "maybe", "OPERATOR_TOKEN": TOKEN_40})
    message = str(refused.value)
    assert "OPERATOR_MODE" in message and "on" in message and "off" in message
    assert "maybe" not in message and TOKEN_40 not in message
    assert operator_lines(caplog) == [
        "component=operator event=config_invalid variable=OPERATOR_MODE"
    ]


def test_repr_and_str_hide_the_token():
    settings = OperatorSettings(mode="on", token=TOKEN_40)
    assert TOKEN_40 not in repr(settings)
    assert TOKEN_40 not in str(settings)
    assert "on" in repr(settings)


def test_there_is_no_default_token():
    defaults = {f.name: f.default for f in dataclasses.fields(OperatorSettings)}
    assert defaults["token"] is None
    assert defaults["mode"] == "off"
    assert load_operator_settings({}).token is None


def test_settings_cannot_be_changed_after_loading():
    settings = load_operator_settings({})
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.mode = "on"


@pytest.mark.parametrize("mode", ["on", "off"])
def test_start_up_logs_the_mode_once_without_the_token(mode, caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    log_operator_mode(OperatorSettings(mode=mode, token=TOKEN_40))
    assert operator_lines(caplog) == [f"component=operator event=mode value={mode}"]
    assert TOKEN_40 not in caplog.text


def _import_config(**overrides):
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPERATOR_")}
    env.update(overrides)
    code = "import app.config as c; print(c.OPERATOR.mode)"
    return subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True
    )


def test_app_config_loads_the_settings_at_import():
    result = _import_config(OPERATOR_MODE="on", OPERATOR_TOKEN=TOKEN_40)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "on"
    assert TOKEN_40 not in result.stdout + result.stderr


def test_a_bad_configuration_stops_start_up():
    result = _import_config(OPERATOR_MODE="on", OPERATOR_TOKEN=TOKEN_31)
    assert result.returncode != 0
    assert "OPERATOR_TOKEN" in result.stderr
    assert TOKEN_31 not in result.stdout + result.stderr
