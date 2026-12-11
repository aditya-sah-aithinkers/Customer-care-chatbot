#!/usr/bin/env bash
# Shared helpers for check.sh and task.sh. Source it; it sets no options of its own.
#
#   SCRIPT_DIR   support-agent/scripts
#   PROJECT_DIR  support-agent

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

die() {
  echo "$*" >&2
  exit 1
}

# $PYTHON when set, else the project virtualenv's Python (Windows or Linux layout),
# else python3 / python (3.11 or newer).
find_python() {
  local candidate
  if [ -n "${PYTHON:-}" ]; then
    echo "$PYTHON"
    return 0
  fi
  for candidate in "$PROJECT_DIR/.venv/Scripts/python" "$PROJECT_DIR/.venv/bin/python"; do
    if [ -x "$candidate" ] || [ -x "$candidate.exe" ]; then
      echo "$candidate"
      return 0
    fi
  done
  for candidate in python3 python; do
    if "$candidate" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" \
      >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

# Read DIFF_COVERAGE_MIN from the tracked gates.conf; never from the environment.
load_gates() {
  local conf="$SCRIPT_DIR/checks/gates.conf" value
  [ -f "$conf" ] || die "check: $conf is missing; it holds DIFF_COVERAGE_MIN"
  value="$(sed -n 's/^DIFF_COVERAGE_MIN=\([^[:space:]]*\)[[:space:]]*$/\1/p' "$conf" | tail -n 1)"
  [ -n "$value" ] || die "check: DIFF_COVERAGE_MIN is missing from scripts/checks/gates.conf"
  case "$value" in
    *[!0-9]*) die "check: DIFF_COVERAGE_MIN in scripts/checks/gates.conf is not a number: $value" ;;
  esac
  DIFF_COVERAGE_MIN="$value"
}

# run_step <name> <command...>: run one step; stop the whole run at the first failure.
run_step() {
  local name="$1"
  shift
  echo
  echo "== check: $name"
  "$@" || die "check failed at step: $name"
}
