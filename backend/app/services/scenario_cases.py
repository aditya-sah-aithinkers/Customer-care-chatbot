"""The single-call demo scenarios run by POST /api/scenarios/run, in the order they run.

Each case is one MCP tool call and a predicate over its result. The two scenarios that need
two calls (E1010 boundaries, E1013 lost then eligible) are built in `app/api/scenarios.py`,
which runs `opening_cases`, the E1010 pair, `middle_cases`, the E1013 pair, then
`closing_cases`. `fresh(label)` returns a new idempotency key for each refund.
"""

from collections.abc import Callable
from typing import Any, NamedTuple


class ScenarioCase(NamedTuple):
    name: str
    expected: str
    server: str
    tool: str
    arguments: dict[str, Any]
    predicate: Callable[[dict], Any]


def _refund(order_id: str, email: str, amount: float, key: str) -> dict[str, Any]:
    return {
        "order_id": order_id,
        "customer_email": email,
        "amount": amount,
        "reason": "scenario",
        "idempotency_key": key,
    }


def _eligibility(order_id: str, email: str, amount: float) -> dict[str, Any]:
    return {"order_id": order_id, "customer_email": email, "amount": amount}


def _code_is(code: str) -> Callable[[dict], bool]:
    return lambda r: r.get("code") == code


def opening_cases(fresh: Callable[[str], str]) -> list[ScenarioCase]:
    """E1001 to E1009."""
    return [
        ScenarioCase(
            "E1001 refund",
            "success, status completed",
            "payments",
            "issue_refund",
            _refund("E1001", "ravi@example.com", 59.99, fresh("s1")),
            lambda r: r.get("success") is True and r.get("status") == "completed",
        ),
        ScenarioCase(
            "E1002 refund",
            "NEEDS_HUMAN",
            "payments",
            "issue_refund",
            _refund("E1002", "mina@example.com", 149.00, fresh("s2")),
            _code_is("NEEDS_HUMAN"),
        ),
        ScenarioCase(
            "E1003 refund",
            "NOT_DELIVERED",
            "payments",
            "issue_refund",
            _refund("E1003", "john@example.com", 19.99, fresh("s3")),
            _code_is("NOT_DELIVERED"),
        ),
        ScenarioCase(
            "E1004 refund",
            "WINDOW_EXPIRED",
            "payments",
            "issue_refund",
            _refund("E1004", "sara@example.com", 45.00, fresh("s4")),
            _code_is("WINDOW_EXPIRED"),
        ),
        ScenarioCase(
            "E1005 cancel",
            "success and cancelled true",
            "orders",
            "cancel_order",
            {"order_id": "E1005", "customer_email": "ravi@example.com", "reason": "scenario"},
            lambda r: r.get("success") is True and r.get("cancelled") is True,
        ),
        ScenarioCase(
            "E1006 refund",
            "NOT_RETURNABLE",
            "payments",
            "issue_refund",
            _refund("E1006", "lena@example.com", 50.00, fresh("s6")),
            _code_is("NOT_RETURNABLE"),
        ),
        ScenarioCase(
            "E1007 refund",
            "EXCEEDS_BALANCE",
            "payments",
            "issue_refund",
            _refund("E1007", "omar@example.com", 25.00, fresh("s7")),
            _code_is("EXCEEDS_BALANCE"),
        ),
        ScenarioCase(
            "E1008 refund",
            "EXCEEDS_BALANCE",
            "payments",
            "issue_refund",
            _refund("E1008", "mina@example.com", 10.00, fresh("s8")),
            _code_is("EXCEEDS_BALANCE"),
        ),
        ScenarioCase(
            "E1009 eligibility",
            "eligible true",
            "payments",
            "check_refund_eligibility",
            _eligibility("E1009", "john@example.com", 49.00),
            lambda r: r.get("eligible") is True,
        ),
    ]


def middle_cases(fresh: Callable[[str], str]) -> list[ScenarioCase]:
    """E1011 and E1012, run after the E1010 boundary pair."""
    return [
        ScenarioCase(
            "E1011 refund",
            "NOT_DELIVERED",
            "payments",
            "issue_refund",
            _refund("E1011", "omar@example.com", 10.00, fresh("s11")),
            _code_is("NOT_DELIVERED"),
        ),
        ScenarioCase(
            "E1012 eligibility",
            "NEEDS_HUMAN",
            "payments",
            "check_refund_eligibility",
            _eligibility("E1012", "lena@example.com", 269.50),
            _code_is("NEEDS_HUMAN"),
        ),
    ]


def closing_cases() -> list[ScenarioCase]:
    """E1014 and the wrong-customer check, run after the E1013 pair."""
    return [
        ScenarioCase(
            "E1014 lost package",
            "success",
            "shipping",
            "report_lost_package",
            {
                "order_id": "E1014",
                "customer_email": "john@example.com",
                "details": "scenario lost package",
            },
            lambda r: r.get("success") is True,
        ),
        ScenarioCase(
            "wrong customer E1001",
            "ORDER_NOT_FOUND",
            "orders",
            "verify_customer",
            {"customer_email": "mina@example.com", "order_id": "E1001"},
            _code_is("ORDER_NOT_FOUND"),
        ),
    ]
