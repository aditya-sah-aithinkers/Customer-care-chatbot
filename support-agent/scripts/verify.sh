#!/usr/bin/env bash
# Verify a completed unit end to end (the intent's recorded verification command):
#
#     bash support-agent/scripts/verify.sh        # from any folder
#
#   1. pre-flight: .env present, Docker running, Docker Compose >= v2.20
#   2. docker compose up -d --build --wait (db -> init -> backend healthy -> frontend)
#   3. operator paths: the public nginx (frontend port 3000) answers 404 itself (u5, FR8.2)
#   4. backend test suite inside the backend container, against shop_test (never shop)
#   5. frontend typecheck and build
#   6. skeleton check: one policy question must get a grounded, approved answer
#
# Stops at the first failing step, names it and exits non-zero. Prints no .env values.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR" || exit 1

fail() {
  echo "verify: FAILED at step: $1" >&2
  exit 1
}

step() {
  echo
  echo "== verify: $1"
}

seconds_between() {  # two docker timestamps -> whole seconds
  echo $(( $(date -d "$2" +%s) - $(date -d "$1" +%s) ))
}

step "1/6 pre-flight"
[ -f .env ] || fail "pre-flight: support-agent/.env is missing. Copy .env.example to .env and set your LLM key"
docker info >/dev/null 2>&1 || fail "pre-flight: Docker is not running. Start Docker Desktop and retry"
compose_version="$(docker compose version --short 2>/dev/null)" \
  || fail "pre-flight: 'docker compose' is not available"
compose_version="${compose_version#v}"
major="${compose_version%%.*}"
minor_rest="${compose_version#*.}"
minor="${minor_rest%%.*}"
if [ "$major" -lt 2 ] || { [ "$major" -eq 2 ] && [ "$minor" -lt 20 ]; }; then
  fail "pre-flight: Docker Compose $compose_version is older than v2.20 (needed for --wait with the init service)"
fi
echo "Docker Compose $compose_version"

step "2/6 docker compose up --build --wait"
docker compose up -d --build --wait || {
  docker compose ps -a
  docker compose logs --tail 40 init backend
  fail "docker compose up (see the init and backend logs above)"
}
init_id="$(docker compose ps -a -q init)"
backend_id="$(docker compose ps -q backend)"
if [ -n "$init_id" ] && [ -n "$backend_id" ]; then
  init_times="$(docker inspect -f '{{.State.StartedAt}} {{.State.FinishedAt}}' "$init_id")"
  backend_started="$(docker inspect -f '{{.State.StartedAt}}' "$backend_id")"
  echo "init step: $(seconds_between ${init_times}) s"
  echo "backend start until healthy: $(( $(date +%s) - $(date -d "$backend_started" +%s) )) s (upper bound)"
fi

step "3/6 operator paths blocked by the public proxy"
# Each form must get nginx's own 404 page (not the backend's JSON 404): the request never
# reaches the backend (NFR5.7). --path-as-is keeps //, %72 and the trailing slash as sent.
command -v curl >/dev/null 2>&1 || fail "operator paths: curl is not on PATH"
for path in "/api/reset" "/api/reset/" "/api/reset?x=1" "/api/%72eset" "/api//reset" \
  "/api/db/orders"; do
  answer="$(curl -s --path-as-is -X POST -w '\n%{http_code}' "http://localhost:3000$path")" \
    || fail "operator paths: no answer from the frontend port for $path"
  code="${answer##*$'\n'}"
  if [ "$code" != "404" ] || ! printf '%s' "$answer" | grep -qi "nginx"; then
    fail "operator paths: $path answered $code, not a 404 from nginx"
  fi
  echo "$path -> 404 from nginx"
done

step "4/6 backend tests (in the backend container, shop_test)"
docker compose exec -T \
  -e DATABASE_URL_TEST=postgresql://support:support@db:5432/shop_test \
  backend python -m pytest -q || fail "backend tests"

step "5/6 frontend typecheck and build"
(
  cd frontend \
    && npm install --no-audit --no-fund \
    && npm run typecheck \
    && npm run build
) || fail "frontend typecheck/build"

step "6/6 skeleton check"
PYTHON_BIN="${PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then
  for candidate in python3 python; do
    if "$candidate" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
fi
[ -n "$PYTHON_BIN" ] || fail "skeleton check: no Python 3 on PATH (set PYTHON=/path/to/python)"
"$PYTHON_BIN" scripts/skeleton_check.py || fail "skeleton check"

echo
echo "verify: all steps passed"
