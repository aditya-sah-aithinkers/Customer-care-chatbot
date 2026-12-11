"""Scenario runner endpoint: reset the demo data, then run every edge-case order through MCP."""

import uuid

from fastapi import APIRouter, Depends

from app.api.admin import reset
from app.dependencies import manager
from app.operator_auth import require_operator
from app.services.mcp_manager import call_mcp_tool
from app.services.scenario_cases import (
    ScenarioCase,
    closing_cases,
    middle_cases,
    opening_cases,
)

# Operator only (u5, FR8.1): 404 with operator mode off, 401 without the token.
router = APIRouter(prefix="/api", tags=["admin"], dependencies=[Depends(require_operator)])


def _result_pass(result: dict, predicate) -> bool:
    try:
        return bool(predicate(result))
    except Exception:
        return False


def _fresh(label):
    return f"ui-{label}-{uuid.uuid4().hex}"


async def _run_case(case: ScenarioCase) -> dict:
    response = await call_mcp_tool(manager, case.server, case.tool, case.arguments)
    return {
        "scenario": case.name,
        "expected": case.expected,
        "actual": response["result"],
        "pass": _result_pass(response["result"], case.predicate),
        "elapsed_ms": response["elapsed_ms"],
    }


async def _boundary_row() -> dict:
    """E1010: a refund of exactly 100.00 is eligible, 100.01 is not."""
    r100 = await call_mcp_tool(
        manager,
        "payments",
        "check_refund_eligibility",
        {"order_id": "E1010", "customer_email": "sara@example.com", "amount": 100.00},
    )
    r10001 = await call_mcp_tool(
        manager,
        "payments",
        "check_refund_eligibility",
        {"order_id": "E1010", "customer_email": "sara@example.com", "amount": 100.01},
    )
    return {
        "scenario": "E1010 eligibility boundaries",
        "expected": "eligible true; 100.01 EXCEEDS_BALANCE",
        "actual": {"100.00": r100["result"], "100.01": r10001["result"]},
        "pass": r100["result"].get("eligible") is True
        and r10001["result"].get("code") == "EXCEEDS_BALANCE",
        "elapsed_ms": r100["elapsed_ms"] + r10001["elapsed_ms"],
    }


async def _lost_then_eligible_row() -> dict:
    """E1013: once the package is reported lost, a refund becomes eligible."""
    report = await call_mcp_tool(
        manager,
        "shipping",
        "report_lost_package",
        {
            "order_id": "E1013",
            "customer_email": "mina@example.com",
            "details": "scenario lost package",
        },
    )
    eligibility = await call_mcp_tool(
        manager,
        "payments",
        "check_refund_eligibility",
        {"order_id": "E1013", "customer_email": "mina@example.com", "amount": 79.00},
    )
    return {
        "scenario": "E1013 lost then eligible",
        "expected": "report success; eligible true",
        "actual": {"report": report["result"], "eligibility": eligibility["result"]},
        "pass": report["result"].get("success") is True
        and eligibility["result"].get("eligible") is True,
        "elapsed_ms": report["elapsed_ms"] + eligibility["elapsed_ms"],
    }


@router.post("/scenarios/run")
async def run_scenarios():
    reset_result = await reset()
    rows = []
    for case in opening_cases(_fresh):
        rows.append(await _run_case(case))
    rows.append(await _boundary_row())
    for case in middle_cases(_fresh):
        rows.append(await _run_case(case))
    rows.append(await _lost_then_eligible_row())
    for case in closing_cases():
        rows.append(await _run_case(case))
    return {"reset": reset_result, "rows": rows}
