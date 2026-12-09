from datetime import datetime, timedelta, timezone
from decimal import Decimal

from aml_engine.analysis.layering_analysis import detect_layering_chains
from aml_engine.entities.transaction import Transaction


def test_chain_detected_with_preserved_amount():
    now = datetime.now(timezone.utc)
    txns = [
        Transaction(transaction_id="a", source_account="A", destination_account="B",
                    amount=Decimal("3000"), currency="MYR",
                    transaction_time=now, payment_channel="w"),
        Transaction(transaction_id="b", source_account="B", destination_account="C",
                    amount=Decimal("3000"), currency="MYR",
                    transaction_time=now + timedelta(minutes=20), payment_channel="w"),
        Transaction(transaction_id="c", source_account="C", destination_account="D",
                    amount=Decimal("3000"), currency="MYR",
                    transaction_time=now + timedelta(minutes=40), payment_channel="w"),
    ]
    chains = detect_layering_chains(txns, max_hops=4)
    assert any(c["path"] == ["A", "B", "C", "D"] for c in chains)


def test_no_chain_when_amount_drifts():
    now = datetime.now(timezone.utc)
    txns = [
        Transaction(transaction_id="a", source_account="A", destination_account="B",
                    amount=Decimal("1000"), currency="MYR",
                    transaction_time=now, payment_channel="w"),
        Transaction(transaction_id="b", source_account="B", destination_account="C",
                    amount=Decimal("500"), currency="MYR",
                    transaction_time=now + timedelta(minutes=5), payment_channel="w"),
        Transaction(transaction_id="c", source_account="C", destination_account="D",
                    amount=Decimal("200"), currency="MYR",
                    transaction_time=now + timedelta(minutes=10), payment_channel="w"),
    ]
    assert detect_layering_chains(txns) == []
