from datetime import datetime, timedelta, timezone
from decimal import Decimal

from aml_engine.analysis.structuring_analysis import detect_structuring
from aml_engine.entities.transaction import Transaction


def test_structuring_detected_below_threshold():
    now = datetime.now(timezone.utc)
    txns = [Transaction(
        transaction_id=f"s{i}", source_account="smurfer",
        destination_account="mule", amount=Decimal("2900"), currency="MYR",
        transaction_time=now - timedelta(hours=i), payment_channel="ew")
        for i in range(5)]
    hits = detect_structuring(txns, thresholds=(3000,), min_count=3)
    assert len(hits) == 1
    assert hits[0]["account_id"] == "smurfer"
    assert hits[0]["txn_count"] == 5


def test_aggregate_must_exceed_threshold():
    now = datetime.now(timezone.utc)
    txns = [Transaction(
        transaction_id=f"s{i}", source_account="x", destination_account="y",
        amount=Decimal("100"), currency="MYR",
        transaction_time=now, payment_channel="ew") for i in range(10)]
    assert detect_structuring(txns, thresholds=(3000,)) == []
