#!/usr/bin/env bash
# Task runner (FR3.2). Runs in Git Bash on Windows and on Linux:
#
#   bash support-agent/scripts/task.sh <target>
#
#   setup    once per clone: switch on the git hooks, install frontend and Python dev deps
#   dev      backend (uvicorn --reload) and frontend (vite) dev servers
#   test     backend pytest suite (needs Postgres) and frontend Vitest tests
#   check    the full local check (scripts/check.sh --full), the same one CI runs
#   reset    restore the demo shop data and load new or changed policy documents
#   kb-sync  sync the knowledge base with backend/knowledge/ [--allow-empty] [--rebuild]
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

TARGETS="setup dev test check reset kb-sync"
REPO_DIR="$(dirname "$PROJECT_DIR")"

python_or_die() {
  find_python || die "task: no Python 3.11+ found (create support-agent/.venv or set PYTHON)"
}

task_setup() {
  git -C "$REPO_DIR" config core.hooksPath .githooks || die "task setup: git config failed"
  chmod +x "$REPO_DIR"/.githooks/* "$SCRIPT_DIR"/*.sh 2>/dev/null || true
  echo "git hooks switched on (.githooks)"
  if [ ! -d "$PROJECT_DIR/.venv" ] && [ -z "${PYTHON:-}" ]; then
    local base
    base="$(find_python)" || die "task setup: no Python 3.11+ to create support-agent/.venv"
    "$base" -m venv "$PROJECT_DIR/.venv" || die "task setup: could not create .venv"
  fi
  local py
  py="$(python_or_die)" || exit 1
  "$py" -m pip install --require-hashes -r "$PROJECT_DIR/backend/requirements-dev.txt" \
    || die "task setup: Python dev install failed"
  (cd "$PROJECT_DIR/frontend" && npm ci) || die "task setup: npm ci failed"
  echo "setup done"
}

task_dev() {
  local py
  py="$(python_or_die)" || exit 1
  (cd "$PROJECT_DIR/backend" && "$py" -m uvicorn app.main:app --reload) &
  local backend_pid=$!
  trap 'kill "$backend_pid" 2>/dev/null' EXIT INT TERM
  (cd "$PROJECT_DIR/frontend" && npm run dev)
}

task_test() {
  local py
  py="$(python_or_die)" || exit 1
  (cd "$PROJECT_DIR/backend" && "$py" -m pytest -q) || die "task test: backend tests failed"
  (cd "$PROJECT_DIR/frontend" && npm test) || die "task test: frontend tests failed"
}

task_check() { exec bash "$SCRIPT_DIR/check.sh" --full; }

task_reset() {
  local py
  py="$(python_or_die)" || exit 1
  (
    cd "$PROJECT_DIR/backend" \
      && "$py" db/seed.py \
      && "$py" db/apply_migrations.py \
      && "$py" rag/ingest.py
  ) || die "task reset: failed (is the database up? docker compose up -d --wait db)"
}

# kb-sync [--allow-empty] [--rebuild]: the only way to remove chunks of deleted policy files.
# Passes the exit code of rag/ingest.py through: 0 done, 1 refused or a file skipped,
# 2 usage error, 3 the sync failed and was rolled back.
task_kb_sync() {
  local arg
  for arg in "$@"; do
    case "$arg" in
      --allow-empty | --rebuild) ;;
      *)
        echo "task kb-sync: unknown option $arg (use --allow-empty and/or --rebuild)" >&2
        exit 2
        ;;
    esac
  done
  local py
  py="$(python_or_die)" || exit 1
  cd "$PROJECT_DIR/backend" || die "task kb-sync: no backend folder"
  "$py" rag/ingest.py --sync "$@"
  exit $?
}

usage() {
  echo "usage: task.sh <target>" >&2
  echo "targets: $TARGETS" >&2
  exit 2
}

target="${1:-}"
case " $TARGETS " in
  *" $target "*) [ -n "$target" ] || usage; "task_${target//-/_}" "${@:2}" ;;
  *) usage ;;
esac
