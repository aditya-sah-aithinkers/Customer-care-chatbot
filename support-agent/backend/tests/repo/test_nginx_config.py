"""Proxy configs (u5: FR8.2; BR5.1, BR5.2; NFR5.7, NFR5.18, NFR9.12).

The nginx files are parsed as plain text. The running-stack check (encoded, double-slash
and trailing-slash forms through the frontend port) is a step of scripts/verify.sh.
"""

import re
from pathlib import Path

import pytest

from app.operator_auth import OPERATOR_PATHS

SUPPORT_AGENT = Path(__file__).resolve().parents[3]
INFRA = SUPPORT_AGENT / "infra"
if not (INFRA / "nginx.conf").is_file():
    # The backend image holds backend/ only; this runs on the host and in CI.
    pytest.skip("support-agent/infra is not in this tree", allow_module_level=True)

LOCATION = re.compile(r"location\s+(\^~\s+)?(\S+)\s*\{([^}]*)\}")
PUBLIC = ["/api/chat/start", "/api/chat/stream", "/api/customers", "/api/llm",
          "/api/operator/status", "/health/live", "/health/ready"]  # fmt: skip


def locations(name):
    text = (INFRA / name).read_text(encoding="utf-8")
    return [(bool(mod), path, body) for mod, path, body in LOCATION.findall(text)]


def blocked(blocks):
    return [(path, body) for prefix_only, path, body in blocks if prefix_only]


def forwarded_by(blocks, path):
    """The longest plain prefix block matching the path (nginx's choice), with its body."""
    plain = [(p, body) for prefix_only, p, body in blocks if not prefix_only and path.startswith(p)]
    return max(plain, key=lambda item: len(item[0]), default=(None, ""))


def operator_prefix(path):
    return path.split("{")[0]


def test_every_operator_path_is_answered_404_by_nginx():
    blocks = blocked(locations("nginx.conf"))
    assert blocks, "nginx.conf has no `location ^~` operator blocks"
    for path, body in blocks:
        assert re.search(r"return\s+404\s*;", body), f"{path} does not return 404"
        assert "proxy_pass" not in body, f"{path} is forwarded"
    prefixes = [path for path, _ in blocks]
    for path in OPERATOR_PATHS:
        assert any(operator_prefix(path).startswith(p) for p in prefixes), f"{path} not blocked"


def test_operator_blocks_come_before_the_generic_api_block():
    blocks = locations("nginx.conf")
    generic = next(i for i, (mod, path, _) in enumerate(blocks) if not mod and path == "/api/")
    operator_blocks = [i for i, (mod, _, _) in enumerate(blocks) if mod]
    assert operator_blocks and max(operator_blocks) < generic


@pytest.mark.parametrize("path", PUBLIC)
def test_public_paths_are_still_forwarded(path):
    blocks = locations("nginx.conf")
    assert not any(path.startswith(p) for p, _ in blocked(blocks)), f"{path} is blocked"
    prefix, body = forwarded_by(blocks, path)
    assert prefix in {"/api/", "/health/"} and "proxy_pass http://backend:8000" in body


def test_the_local_config_forwards_everything():
    blocks = locations("nginx.local.conf")
    assert blocked(blocks) == []
    text = (INFRA / "nginx.local.conf").read_text(encoding="utf-8")
    assert "return 404" not in text
    for path in ("/api/reset", "/api/db/orders", "/api/chat/stream", "/health/ready"):
        prefix, body = forwarded_by(blocks, path)
        assert prefix and "proxy_pass http://backend:8000" in body, path


def test_the_operator_override_mounts_the_local_config_and_turns_the_mode_on():
    text = (SUPPORT_AGENT / "docker-compose.operator.yml").read_text(encoding="utf-8")
    frontend = text.split("frontend:", 1)[1]
    backend = text.split("backend:", 1)[1].split("frontend:", 1)[0]
    assert "./infra/nginx.local.conf:/etc/nginx/conf.d/default.conf" in frontend
    assert re.search(r"OPERATOR_MODE:\s*\"on\"", backend)
    assert not re.search(r"OPERATOR_TOKEN\s*[:=]", text)  # the token comes from .env only


def test_the_default_stack_uses_the_public_config():
    compose = (SUPPORT_AGENT / "docker-compose.yml").read_text(encoding="utf-8")
    dockerfile = (INFRA / "frontend.Dockerfile").read_text(encoding="utf-8")
    assert "nginx.local.conf" not in compose
    assert "OPERATOR_MODE" not in compose  # off unless .env or the override says on
    assert "COPY infra/nginx.conf /etc/nginx/conf.d/default.conf" in dockerfile
