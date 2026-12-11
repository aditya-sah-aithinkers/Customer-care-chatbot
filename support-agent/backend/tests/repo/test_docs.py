"""Hand-off docs checks (u7: FR9.1, FR9.2, FR10.4; BR2.1, BR2.2, BR6.1; NFR5.30-NFR5.32).

Each check is a small function run against the real docs (happy path) and against
temporary fixture docs (failure cases). No database or LLM is needed.
"""

import re
from pathlib import Path

import pytest
from fastapi.routing import Mount, iter_route_contexts
from repo_paths import ancestor

from app.main import app
from app.operator_auth import DOCS_PATHS

SA = ancestor(Path(__file__).resolve(), 3)  # support-agent/
DOCS = SA / "docs" if SA else None
if DOCS is None or not DOCS.is_dir():
    pytest.skip("docs are not part of this checkout", allow_module_level=True)

REPO = SA.parent
STALE_GUIDES = ("SETUP.md", "RAG_SETUP.md", "AGENT_SETUP.md")
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"OPERATOR_TOKEN=[^\s<`'\"]{32,}"),
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
)
OPERATIONS_TERMS = (
    "OPERATOR_MODE",
    "32",
    "Bearer",
    "docker-compose.operator.yml",
    "nginx.local.conf",
)
PROOF = re.compile(r"([\w./-]+\.(?:py|ts|tsx))::(\w+)")


def registered_routes(application):
    """Sorted (METHOD, path) for every route except the API-docs routes."""
    found = set()
    for context in iter_route_contexts(application.routes):
        if isinstance(context.original_route, Mount) or context.path in DOCS_PATHS:
            continue
        for method in getattr(context.route, "methods", None) or ():
            if method != "HEAD":
                found.add((method, context.path))
    return sorted(found)


def undocumented_routes(contract_text, routes):
    """Routes with no contract line naming `METHOD /path` and its access level."""
    missing = []
    for method, path in routes:
        entry = re.compile(re.escape(f"{method} {path}") + r"(?![\w/{}-])")
        lines = [line for line in contract_text.splitlines() if entry.search(line)]
        if not any(re.search(r"\b(public|operator)\b", line) for line in lines):
            missing.append(f"{method} {path}")
    return missing


def checklist_problems(text, base):
    """Issues 1-26 exactly once, each with a requirement and a proof that exists."""
    rows = {}
    problems = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.lstrip().startswith("|") or not cells[0].isdigit():
            continue
        number = int(cells[0])
        if number in rows:
            problems.append(f"issue {number} listed twice")
        rows[number] = cells
        if len(cells) < 6 or not cells[2] or not cells[4]:
            problems.append(f"issue {number} lacks a requirement or a proof")
            continue
        for path, name in PROOF.findall(cells[4]):
            target = base / path
            if not target.is_file():
                problems.append(f"issue {number}: proof file {path} does not exist")
            elif path.endswith(".py") and f"def {name}" not in target.read_text(encoding="utf-8"):
                problems.append(f"issue {number}: {path} has no test {name}")
    problems += [f"issue {n} missing" for n in range(1, 27) if n not in rows]
    problems += [f"issue {n} is not a mentor issue" for n in rows if not 1 <= n <= 26]
    return problems


def stale_guides(root):
    return [name for name in STALE_GUIDES if (root / name).exists()]


def doc_files(sa):
    readmes = [sa.parent / "README.md", sa / "README.md"]
    return [p for p in readmes if p.is_file()] + sorted((sa / "docs").rglob("*.md"))


def secrets_in(paths):
    found = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        found += [
            f"{path.name}: {m.group(0)[:6]}..." for p in SECRET_PATTERNS for m in p.finditer(text)
        ]
    return found


def missing_terms(text, terms):
    return [term for term in terms if term not in text]


def cloud_plan_problems(text):
    headings = [h.strip().lower() for h in re.findall(r"^#{2,3} (.+)$", text, re.M)]
    problems = [
        f"no {name} section"
        for name in ("secrets", "rollback")
        if not any(h.startswith(name) for h in headings)
    ]
    return problems + ([] if "approval" in text.lower() else ["no approval"])


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# BR2.2: every route is documented with its access level.
def test_every_route_is_in_the_contract_with_its_access():
    routes = registered_routes(app)
    assert ("POST", "/api/chat/stream") in routes
    contract = (DOCS / "api-contract.md").read_text(encoding="utf-8")
    assert undocumented_routes(contract, routes) == []


def test_a_route_missing_from_the_contract_is_named():
    contract = "| `GET /health/live` | public | - |\n"
    routes = [("GET", "/health/live"), ("POST", "/api/new-thing")]
    assert undocumented_routes(contract, routes) == ["POST /api/new-thing"]


def test_a_route_without_access_or_only_as_a_longer_path_is_undocumented():
    contract = "- `GET /api/db` returns tables\n- `GET /api/db/{name}` operator\n"
    routes = [("GET", "/api/db"), ("GET", "/api/db/{name}"), ("GET", "/api/d")]
    assert undocumented_routes(contract, routes) == ["GET /api/db", "GET /api/d"]


# BR6.1: the mentor checklist is complete and every proof exists.
def test_mentor_checklist_is_complete_and_its_proofs_exist():
    text = (DOCS / "mentor-issues-checklist.md").read_text(encoding="utf-8")
    assert checklist_problems(text, SA) == []


def _row(n, proof="backend/tests/repo/test_docs.py::test_docs_fixture"):
    return f"| {n} | issue | FR1 | change | {proof} | done |"


def test_checklist_with_a_missing_or_doubled_issue_fails(tmp_path):
    write(tmp_path / "backend/tests/repo/test_docs.py", "def test_docs_fixture(): ...\n")
    rows = [_row(n) for n in range(1, 26)] + [_row(3)]
    problems = checklist_problems("\n".join(rows), tmp_path)
    assert problems == ["issue 3 listed twice", "issue 26 missing"]


def test_checklist_proof_that_does_not_exist_or_is_empty_fails(tmp_path):
    write(tmp_path / "backend/tests/repo/test_docs.py", "def test_docs_fixture(): ...\n")
    rows = [_row(n) for n in range(4, 27)]
    rows += [
        _row(1, "backend/tests/test_gone.py::test_x"),
        _row(2, "backend/tests/repo/test_docs.py::test_nope"),
        _row(3, ""),
    ]
    assert checklist_problems("\n".join(rows), tmp_path) == [
        "issue 1: proof file backend/tests/test_gone.py does not exist",
        "issue 2: backend/tests/repo/test_docs.py has no test test_nope",
        "issue 3 lacks a requirement or a proof",
    ]


# BR2.1: the stale guides are merged and gone.
def test_stale_guides_are_gone():
    assert stale_guides(SA) == []


def test_a_stale_guide_left_behind_is_named(tmp_path):
    write(tmp_path / "RAG_SETUP.md", "# old\n")
    assert stale_guides(tmp_path) == ["RAG_SETUP.md"]


def test_every_stale_guide_left_behind_is_named(tmp_path):
    for name in STALE_GUIDES:
        write(tmp_path / name, "# old\n")
    assert stale_guides(tmp_path) == list(STALE_GUIDES)


# NFR5.30: no secrets in the docs; placeholders are fine.
def test_docs_contain_no_secrets():
    paths = doc_files(SA)
    assert REPO / "README.md" in paths
    assert secrets_in(paths) == []


def test_placeholders_are_not_secrets(tmp_path):
    doc = write(
        tmp_path / "a.md", "OPERATOR_TOKEN=<OPERATOR_TOKEN>\nkey sk-... `OPERATOR_TOKEN=...`\n"
    )
    assert secrets_in([doc]) == []


def test_a_real_looking_key_or_token_is_found(tmp_path):
    doc = write(tmp_path / "a.md", "sk-" + "a" * 24 + "\nOPERATOR_TOKEN=" + "b" * 40 + "\n")
    assert secrets_in([doc]) == ["a.md: sk-aaa...", "a.md: OPERAT..."]


# NFR5.31: the operations guide covers operator mode safely.
def test_operations_guide_covers_operator_mode():
    text = (DOCS / "operations.md").read_text(encoding="utf-8")
    assert missing_terms(text, OPERATIONS_TERMS) == []


def test_operations_guide_without_the_local_only_files_fails():
    text = "OPERATOR_MODE off by default, token of 32 characters, Bearer header."
    assert missing_terms(text, OPERATIONS_TERMS) == [
        "docker-compose.operator.yml",
        "nginx.local.conf",
    ]


def test_empty_operations_guide_misses_every_term():
    assert missing_terms("", OPERATIONS_TERMS) == list(OPERATIONS_TERMS)


# NFR5.32: the cloud plan has Secrets and Rollback sections and a manual approval.
def test_cloud_plan_has_secrets_rollback_and_approval():
    text = (DOCS / "cloud-deployment-plan.md").read_text(encoding="utf-8")
    assert cloud_plan_problems(text) == []


def test_cloud_plan_without_sections_fails():
    text = "# Plan\nSecrets live in a vault. Rollback by redeploying. Manual approval.\n"
    assert cloud_plan_problems(text) == ["no secrets section", "no rollback section"]


def test_cloud_plan_without_approval_fails():
    text = "## Secrets\nvault\n## Rollback\nredeploy\n"
    assert cloud_plan_problems(text) == ["no approval"]
