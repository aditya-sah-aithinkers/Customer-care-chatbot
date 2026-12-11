from datetime import UTC, datetime
from decimal import Decimal

from mcp_server import policy


def test_automatic_refund_limit_is_cumulative_per_order():
    common = (
        "delivered",
        datetime.now(UTC),
        False,
        Decimal("200.00"),
    )
    assert (
        policy.refund_denial(*common, Decimal("10.00"), already_refunded=Decimal("90.00")) is None
    )

    denial = policy.refund_denial(*common, Decimal("10.01"), already_refunded=Decimal("90.00"))
    assert denial[0] == "NEEDS_HUMAN"
