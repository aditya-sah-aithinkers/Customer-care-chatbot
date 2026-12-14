from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def _simultaneous_calls(callables):
    barrier = Barrier(len(callables))

    def run(call):
        barrier.wait()
        return call()

    with ThreadPoolExecutor(max_workers=len(callables)) as executor:
        futures = [executor.submit(run, call) for call in callables]
        return [future.result() for future in futures]


def test_concurrent_distinct_refunds_respect_remaining_balance(server, test_pool, write_scope):
    key, _ = write_scope
    results = _simultaneous_calls(
        [
            lambda: server.issue_refund(
                "E1007", "omar@example.com", 20.00, "concurrent", key("concurrent-a")
            ),
            lambda: server.issue_refund(
                "E1007", "omar@example.com", 20.00, "concurrent", key("concurrent-b")
            ),
        ]
    )
    assert sum(result["success"] is True for result in results) == 1
    denied = next(result for result in results if result["success"] is False)
    assert denied["code"] == "EXCEEDS_BALANCE"
    with test_pool.connection() as conn:
        audit = conn.execute(
            """SELECT outcome FROM audit_log
               WHERE tool='issue_refund' AND order_id='E1007'
               ORDER BY audit_id DESC LIMIT 1"""
        ).fetchone()
        totals = conn.execute(
            """SELECT COALESCE(SUM(r.amount),0) AS refunded, o.total
               FROM orders o LEFT JOIN refunds r USING (order_id)
               WHERE o.order_id='E1007'
               GROUP BY o.total"""
        ).fetchone()
    assert audit["outcome"] == "denied"
    assert totals["refunded"] <= totals["total"]


def test_concurrent_same_key_creates_one_refund(server, test_pool, write_scope):
    key, _ = write_scope
    shared_key = key("shared")
    results = _simultaneous_calls(
        [
            lambda: server.issue_refund(
                "E1001", "ravi@example.com", 20.00, "same concurrent request", shared_key
            ),
            lambda: server.issue_refund(
                "E1001", "ravi@example.com", 20.00, "same concurrent request", shared_key
            ),
        ]
    )
    assert all(result["success"] is True for result in results)
    with test_pool.connection() as conn:
        count = conn.execute(
            "SELECT count(*) AS n FROM refunds WHERE idempotency_key=%s",
            (shared_key,),
        ).fetchone()["n"]
    assert count == 1
