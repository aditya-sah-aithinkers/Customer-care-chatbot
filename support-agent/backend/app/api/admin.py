"""Demo reset, concurrency race demo, gateway demo, and scenario runner endpoints."""
import asyncio
import subprocess
import sys
import time
import uuid

from fastapi import APIRouter, HTTPException

from app.api.tools import gateway_set
from app.config import BACKEND_ROOT
from app.dependencies import db_connect, manager, reset_lock, session_store
from app.schemas import GatewayRequest
from app.services.mcp_manager import call_mcp_tool

router = APIRouter(prefix="/api", tags=["admin"])


async def run_command(*args: str) -> str:
    """Run a backend script in a worker thread so Windows SelectorEventLoop works safely."""
    try:
        process = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, *args],
            cwd=BACKEND_ROOT,
            capture_output=True,
        )
    except OSError as err:
        raise RuntimeError(f"could not start {' '.join(args)}: {err}") from err
    if process.returncode != 0:
        output = (process.stderr or process.stdout).decode("utf-8", "replace").strip()
        raise RuntimeError(
            f"{' '.join(args)} exited with code {process.returncode}: {output or '(no output)'}"
        )
    return (process.stdout or b"").decode("utf-8", "replace")


@router.post("/reset")
async def reset():
    if reset_lock.locked():
        raise HTTPException(409, "A reset is already running.")
    async with reset_lock:
        if session_store.any_busy():
            raise HTTPException(
                409,
                "The assistant is still writing a reply. Try again when it has finished.",
            )
        started = time.perf_counter()
        try:
            seed_output = await run_command("db/seed.py")
            migration_output = await run_command("db/apply_migrations.py")
            knowledge_output = await run_command("rag/ingest.py")
        except Exception as err:
            message = str(err).strip() or type(err).__name__
            raise HTTPException(500, f"Reset failed: {message[-1500:]}") from err
        await manager.restart()
        chats_ended = session_store.clear()
        return {
            "success": True,
            "seed": seed_output.strip(),
            "migration": migration_output.strip(),
            "knowledge": knowledge_output.strip(),
            "servers": manager.server_status,
            "chats_ended": chats_ended,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
        }


@router.post("/race")
async def race():
    prefix = f"ui-race-{uuid.uuid4().hex[:12]}"
    calls = [
        call_mcp_tool(
            manager,
            "payments",
            "issue_refund",
            {
                "order_id": "E1007",
                "customer_email": "omar@example.com",
                "amount": 20.0,
                "reason": "race demo",
                "idempotency_key": f"{prefix}-a",
            },
        ),
        call_mcp_tool(
            manager,
            "payments",
            "issue_refund",
            {
                "order_id": "E1007",
                "customer_email": "omar@example.com",
                "amount": 20.0,
                "reason": "race demo",
                "idempotency_key": f"{prefix}-b",
            },
        ),
    ]
    return await asyncio.gather(*calls)


@router.post("/gateway-demo")
async def gateway_demo():
    with db_connect() as conn:
        row = conn.execute(
            """
            SELECT o.order_id, o.total, c.email
            FROM orders o
            JOIN customers c USING (customer_id)
            WHERE o.status = 'delivered'
              AND o.delivered_at IS NOT NULL
              AND o.delivered_at >= now() - interval '25 days'
              AND o.total <= 90
              AND NOT EXISTS (
                  SELECT 1 FROM refunds r
                  WHERE r.order_id = o.order_id AND r.status IN ('pending', 'completed')
              )
              AND NOT EXISTS (SELECT 1 FROM store_credits s WHERE s.order_id = o.order_id)
              AND NOT EXISTS (
                  SELECT 1 FROM order_items i JOIN products p USING (product_id)
                  WHERE i.order_id = o.order_id AND p.returnable = false
              )
            ORDER BY o.delivered_at DESC
            LIMIT 1
            """
        ).fetchone()
    if not row:
        return {
            "success": False,
            "code": "NO_FRESH_ORDER",
            "message": "No suitable delivered order was found",
        }

    key = f"ui-gateway-{uuid.uuid4().hex}"
    set_timeout = await gateway_set(GatewayRequest(mode="timeout_after"))
    pending = await call_mcp_tool(
        manager,
        "payments",
        "issue_refund",
        {
            "order_id": row["order_id"],
            "customer_email": row["email"],
            "amount": float(row["total"]),
            "reason": "gateway timeout demo",
            "idempotency_key": key,
        },
    )
    set_ok = await gateway_set(GatewayRequest(mode="ok"))
    refund_id = pending["result"].get("refund_id")
    completed = (
        await call_mcp_tool(
            manager,
            "payments",
            "get_refund_status",
            {"refund_id": refund_id, "customer_email": row["email"]},
        )
        if refund_id is not None
        else {"result": {"success": False, "code": "NO_REFUND_ID"}, "elapsed_ms": 0}
    )
    return {
        "order": {"order_id": row["order_id"], "email": row["email"], "total": str(row["total"])},
        "set_timeout": set_timeout,
        "pending": pending,
        "set_ok": set_ok,
        "completed": completed,
    }


def _result_pass(result: dict, predicate) -> bool:
    try:
        return bool(predicate(result))
    except Exception:
        return False


@router.post("/scenarios/run")
async def run_scenarios():
    reset_result = await reset()
    fresh = lambda label: f"ui-{label}-{uuid.uuid4().hex}"
    rows = []

    async def run(name, expected, server, tool, arguments, predicate):
        response = await call_mcp_tool(manager, server, tool, arguments)
        rows.append(
            {
                "scenario": name,
                "expected": expected,
                "actual": response["result"],
                "pass": _result_pass(response["result"], predicate),
                "elapsed_ms": response["elapsed_ms"],
            }
        )

    await run("E1001 refund", "success, status completed", "payments", "issue_refund",
              {"order_id": "E1001", "customer_email": "ravi@example.com", "amount": 59.99,
               "reason": "scenario", "idempotency_key": fresh("s1")},
              lambda r: r.get("success") is True and r.get("status") == "completed")
    await run("E1002 refund", "NEEDS_HUMAN", "payments", "issue_refund",
              {"order_id": "E1002", "customer_email": "mina@example.com", "amount": 149.00,
               "reason": "scenario", "idempotency_key": fresh("s2")},
              lambda r: r.get("code") == "NEEDS_HUMAN")
    await run("E1003 refund", "NOT_DELIVERED", "payments", "issue_refund",
              {"order_id": "E1003", "customer_email": "john@example.com", "amount": 19.99,
               "reason": "scenario", "idempotency_key": fresh("s3")},
              lambda r: r.get("code") == "NOT_DELIVERED")
    await run("E1004 refund", "WINDOW_EXPIRED", "payments", "issue_refund",
              {"order_id": "E1004", "customer_email": "sara@example.com", "amount": 45.00,
               "reason": "scenario", "idempotency_key": fresh("s4")},
              lambda r: r.get("code") == "WINDOW_EXPIRED")
    await run("E1005 cancel", "success and cancelled true", "orders", "cancel_order",
              {"order_id": "E1005", "customer_email": "ravi@example.com", "reason": "scenario"},
              lambda r: r.get("success") is True and r.get("cancelled") is True)
    await run("E1006 refund", "NOT_RETURNABLE", "payments", "issue_refund",
              {"order_id": "E1006", "customer_email": "lena@example.com", "amount": 50.00,
               "reason": "scenario", "idempotency_key": fresh("s6")},
              lambda r: r.get("code") == "NOT_RETURNABLE")
    await run("E1007 refund", "EXCEEDS_BALANCE", "payments", "issue_refund",
              {"order_id": "E1007", "customer_email": "omar@example.com", "amount": 25.00,
               "reason": "scenario", "idempotency_key": fresh("s7")},
              lambda r: r.get("code") == "EXCEEDS_BALANCE")
    await run("E1008 refund", "EXCEEDS_BALANCE", "payments", "issue_refund",
              {"order_id": "E1008", "customer_email": "mina@example.com", "amount": 10.00,
               "reason": "scenario", "idempotency_key": fresh("s8")},
              lambda r: r.get("code") == "EXCEEDS_BALANCE")
    await run("E1009 eligibility", "eligible true", "payments", "check_refund_eligibility",
              {"order_id": "E1009", "customer_email": "john@example.com", "amount": 49.00},
              lambda r: r.get("eligible") is True)
    r100 = await call_mcp_tool(manager, "payments", "check_refund_eligibility",
                               {"order_id": "E1010", "customer_email": "sara@example.com", "amount": 100.00})
    r10001 = await call_mcp_tool(manager, "payments", "check_refund_eligibility",
                                 {"order_id": "E1010", "customer_email": "sara@example.com", "amount": 100.01})
    rows.append({
        "scenario": "E1010 eligibility boundaries",
        "expected": "eligible true; 100.01 EXCEEDS_BALANCE",
        "actual": {"100.00": r100["result"], "100.01": r10001["result"]},
        "pass": r100["result"].get("eligible") is True and r10001["result"].get("code") == "EXCEEDS_BALANCE",
        "elapsed_ms": r100["elapsed_ms"] + r10001["elapsed_ms"],
    })
    await run("E1011 refund", "NOT_DELIVERED", "payments", "issue_refund",
              {"order_id": "E1011", "customer_email": "omar@example.com", "amount": 10.00,
               "reason": "scenario", "idempotency_key": fresh("s11")},
              lambda r: r.get("code") == "NOT_DELIVERED")
    await run("E1012 eligibility", "NEEDS_HUMAN", "payments", "check_refund_eligibility",
              {"order_id": "E1012", "customer_email": "lena@example.com", "amount": 269.50},
              lambda r: r.get("code") == "NEEDS_HUMAN")
    report = await call_mcp_tool(manager, "shipping", "report_lost_package",
                                 {"order_id": "E1013", "customer_email": "mina@example.com",
                                  "details": "scenario lost package"})
    eligibility = await call_mcp_tool(manager, "payments", "check_refund_eligibility",
                                      {"order_id": "E1013", "customer_email": "mina@example.com", "amount": 79.00})
    rows.append({
        "scenario": "E1013 lost then eligible",
        "expected": "report success; eligible true",
        "actual": {"report": report["result"], "eligibility": eligibility["result"]},
        "pass": report["result"].get("success") is True and eligibility["result"].get("eligible") is True,
        "elapsed_ms": report["elapsed_ms"] + eligibility["elapsed_ms"],
    })
    await run("E1014 lost package", "success", "shipping", "report_lost_package",
              {"order_id": "E1014", "customer_email": "john@example.com", "details": "scenario lost package"},
              lambda r: r.get("success") is True)
    await run("wrong customer E1001", "ORDER_NOT_FOUND", "orders", "verify_customer",
              {"customer_email": "mina@example.com", "order_id": "E1001"},
              lambda r: r.get("code") == "ORDER_NOT_FOUND")
    return {"reset": reset_result, "rows": rows}
