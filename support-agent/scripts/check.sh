#!/usr/bin/env bash
# The local check (FR11.1), the same steps for task.sh check, the git hooks and CI:
#
#   bash support-agent/scripts/check.sh [--fast|--full] [--list] [--only <step>]
#
#   --fast  (default) lock files, structure checks, lint, format, typecheck, frontend tests
#   --full  adds: database up, backend tests with coverage, frontend build, frontend
#           coverage and changed-line coverage (DIFF_COVERAGE_MIN in checks/gates.conf)
#   --list  print the steps of the mode, in order, and run nothing
#   --only  run one named step
#
# Stops at the first failing step with "check failed at step: <name>". Prints no secrets.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

FAST_STEPS="lockfiles structure ruff ruff-format eslint prettier typecheck vitest"
FULL_STEPS="$FAST_STEPS database backend-tests frontend-build vitest-coverage diff-coverage"
BACKEND_COV="--cov=app --cov=agent --cov=mcp_server --cov=rag --cov=db --cov=../scripts"

in_backend() { (cd "$PROJECT_DIR/backend" && "$@"); }
in_frontend() { (cd "$PROJECT_DIR/frontend" && "$@"); }

step_lockfiles() { "$PY" "$SCRIPT_DIR/checks/lockfiles.py" "$PROJECT_DIR"; }

step_structure() {
  local check status=0
  for check in architecture file_size claude_context docs_paths; do
    echo "-- $check"
    "$PY" "$SCRIPT_DIR/checks/$check.py" "$PROJECT_DIR" || status=1
  done
  return "$status"
}

step_ruff() { in_backend "$PY" -m ruff check --config pyproject.toml . ../scripts; }
step_ruff_format() { in_backend "$PY" -m ruff format --check --config pyproject.toml . ../scripts; }
step_eslint() { in_frontend npm run --silent lint; }
step_prettier() { in_frontend npm run --silent format:check; }
step_typecheck() { in_frontend npm run --silent typecheck; }
step_vitest() { in_frontend npm test --silent; }

step_database() {
  docker info >/dev/null 2>&1 || { echo "Docker is not running; start Docker Desktop" >&2; return 1; }
  (cd "$PROJECT_DIR" && docker compose up -d --wait db)
}

step_backend_tests() {
  # conftest.py refuses any DATABASE_URL_TEST whose database name does not end in _test.
  # shellcheck disable=SC2086
  in_backend "$PY" -m pytest -q $BACKEND_COV --cov-report=xml:coverage.xml
}

step_frontend_build() { in_frontend npm run --silent build; }
step_vitest_coverage() { in_frontend npm run --silent test:coverage; }

# Base for changed lines: COVERAGE_BASE when set (CI: the push's "before" commit), HEAD~1 on
# main, else the merge base with main.
coverage_base() {
  if [ -n "${COVERAGE_BASE:-}" ]; then
    echo "$COVERAGE_BASE"
  elif [ "$(git -C "$PROJECT_DIR" symbolic-ref --short -q HEAD)" = "main" ]; then
    echo "HEAD~1"
  else
    git -C "$PROJECT_DIR" merge-base HEAD main
  fi
}

step_diff_coverage() {
  local base report reports=("backend/coverage.xml" "frontend/coverage/cobertura-coverage.xml")
  for report in "${reports[@]}"; do
    [ -f "$PROJECT_DIR/$report" ] || { echo "coverage report missing: $report" >&2; return 1; }
  done
  base="$(coverage_base)" || { echo "no coverage base: no merge base with main" >&2; return 1; }
  git -C "$PROJECT_DIR" rev-parse -q --verify "$base^{commit}" >/dev/null \
    || { echo "coverage base '$base' is not a commit" >&2; return 1; }
  echo "changed-line coverage against $base, minimum $DIFF_COVERAGE_MIN%"
  (cd "$PROJECT_DIR" && "$PY" -m diff_cover.diff_cover_tool "${reports[@]}" \
    --compare-branch="$base" --fail-under="$DIFF_COVERAGE_MIN")
}

run_named() {
  local name="$1" fn="step_${1//-/_}"
  declare -F "$fn" >/dev/null || die "check: unknown step: $name"
  run_step "$name" "$fn"
}

main() {
  local mode="fast" list=0 only="" steps name
  while [ $# -gt 0 ]; do
    case "$1" in
      --fast) mode="fast" ;;
      --full) mode="full" ;;
      --list) list=1 ;;
      --only) only="${2:-}"; shift ;;
      *) die "usage: check.sh [--fast|--full] [--list] [--only <step>] (got: $1)" ;;
    esac
    shift
  done
  load_gates
  if [ "$mode" = "full" ]; then steps="$FULL_STEPS"; else steps="$FAST_STEPS"; fi
  if [ "$list" = 1 ]; then
    printf '%s\n' $steps
    return 0
  fi
  if [ -n "$only" ]; then
    case " $FULL_STEPS " in *" $only "*) ;; *) die "check: unknown step: $only" ;; esac
    steps="$only"
  fi
  PY="$(find_python)" || die "check: no Python 3.11+ found (create support-agent/.venv or set PYTHON)"
  for name in $steps; do run_named "$name"; done
  echo
  echo "check ($mode${only:+, only $only}): all steps passed"
}

main "$@"
