from datetime import datetime, timedelta, timezone
from decimal import Decimal

from aml_engine.analysis.mule_analysis import compute_mule_indicators
from aml_engine.entities.transaction import Transaction


def test_mule_flags_fan_in_hold_time():
    now = datetime.now(timezone.utc)
    txns = []
    for i in range(6):
        txns.append(Transaction(
            transaction_id=f"in{i}", source_account=f"src-{i}",
            destination_account="mule", amount=Decimal("500"), currency="MYR",
            transaction_time=now - timedelta(hours=2, minutes=i), payment_channel="ew"))
    for i in range(3):
        txns.append(Transaction(
            transaction_id=f"out{i}", source_account="mule",
            destination_account="out", amount=Decimal("500"), currency="MYR",
            transaction_time=now - timedelta(hours=1, minutes=i), payment_channel="ew"))
    results = compute_mule_indicators(txns)
    mule = next(r for r in results if r["account_id"] == "mule")
    assert mule["fan_in"] >= 5
    assert mule["mule_score"] >= 0.6


def test_normal_account_not_flagged():
    now = datetime.now(timezone.utc)
    txns = [Transaction(
        transaction_id="n1", source_account="person", destination_account="shop",
        amount=Decimal("50"), currency="MYR", transaction_time=now,
        payment_channel="ew")]
    results = compute_mule_indicators(txns)
    assert not any(r["account_id"] == "person" and r["mule_score"] >= 0.6
                   for r in results)
