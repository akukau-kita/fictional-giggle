from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from aml_engine.database.connection import session_scope
from aml_engine.database.init import init_db
from aml_engine.database.models import CompanyModel, TransactionModel


def _history(days: int = 30) -> list[dict]:
    """30 days of normal baseline — makes the trends chart look alive."""
    random.seed(7)
    now = datetime.now(timezone.utc)
    out = []
    for d in range(days, 0, -1):
        for h in range(0, 24, 3):
            ts = now - timedelta(days=d, hours=h)
            out.append({
                "transaction_id": f"TX-HIST-{d:02d}-{h:02d}",
                "source_account": f"EWALLET-H{h % 5}",
                "destination_account": "C-ECOM-003",
                "amount": Decimal(random.randint(20, 200)),
                "currency": "MYR",
                "transaction_time": ts,
                "payment_channel": "ewallet_transfer",
                "transaction_reference": f"REF-H{d}{h}",
                "merchant_id": "M-ECOM-003",
                "transaction_purpose": "purchase",
            })
    return out


def generate() -> tuple[list[dict], list[dict]]:
    now = datetime.now(timezone.utc)
    companies = [
        {
            "company_id": "C-GAMB-001",
            "company_name": "Lucky Spin Entertainment",
            "registration_number": "REG-1001",
            "business_type": "gaming",
            "merchant_id": "M-GAMB-001",
            "risk_status": "UNASSESSED",
            "suspected_gambling_link": True,
            "owner_id": "OWNER-9",
        },
        {
            "company_id": "C-ECOM-002",
            "company_name": "BrightMart Online",
            "registration_number": "REG-2002",
            "business_type": "groceries",
            "merchant_id": "M-ECOM-002",
            "risk_status": "UNASSESSED",
            "suspected_gambling_link": False,
            "owner_id": "OWNER-9",
        },
        {
            "company_id": "C-ECOM-003",
            "company_name": "DailyNeeds Market",
            "registration_number": "REG-3003",
            "business_type": "e-commerce",
            "merchant_id": "M-ECOM-003",
            "risk_status": "UNASSESSED",
            "suspected_gambling_link": False,
            "owner_id": "OWNER-2",
        },
    ]

    txns: list[dict] = []
    # Suspicious cluster: e-wallet -> suspected gambling operator
    for i in range(12):
        txns.append({
            "transaction_id": f"TX-SUSP-{i:03d}",
            "source_account": f"EWALLET-{i % 3}",
            "destination_account": "C-GAMB-001",
            "amount": Decimal("550.00"),
            "currency": "MYR",
            "transaction_time": now - timedelta(hours=12, minutes=i * 15),
            "payment_channel": "ewallet_transfer",
            "transaction_reference": None if i % 4 == 0 else f"REF-S{i}",
            "merchant_id": "M-GAMB-001",
            "transaction_purpose": "top up" if i % 2 == 0 else "invoice",
        })

    # Funds moving from suspected operator to e-commerce account
    for i in range(4):
        txns.append({
            "transaction_id": f"TX-FLOW-{i:03d}",
            "source_account": "C-GAMB-001",
            "destination_account": "C-ECOM-002",
            "amount": Decimal("1200.00"),
            "currency": "MYR",
            "transaction_time": now - timedelta(hours=6, minutes=i * 20),
            "payment_channel": "bank_transfer",
            "transaction_reference": f"REF-F{i}",
            "merchant_id": "M-ECOM-002",
            "transaction_purpose": "invoice",
        })

    txns.extend(_history(30))
    txns.extend(_advanced_patterns(now))
    return companies, txns


def _advanced_patterns(now):
    """Realistic patterns for mule/structuring/layering/intermediary rules."""
    rows = []
    # Mule network: 8 senders -> EWALLET-MULE-01, then out fast
    for i in range(8):
        rows.append({
            "transaction_id": f"TX-MULE-IN-{i:02d}",
            "source_account": f"EWALLET-RANDOM-{i}",
            "destination_account": "EWALLET-MULE-01",
            "amount": Decimal(["500","1000","1500"][i % 3]),
            "currency": "MYR",
            "transaction_time": now - timedelta(minutes=30 * i),
            "payment_channel": "ewallet_transfer",
            "transaction_reference": f"MULE-IN-{i}",
            "merchant_id": None,
            "transaction_purpose": "transfer",
        })
    for i in range(6):
        rows.append({
            "transaction_id": f"TX-MULE-OUT-{i:02d}",
            "source_account": "EWALLET-MULE-01",
            "destination_account": "C-GAMB-001",
            "amount": Decimal("1000"),
            "currency": "MYR",
            "transaction_time": now - timedelta(minutes=20 * i),
            "payment_channel": "ewallet_transfer",
            "transaction_reference": f"MULE-OUT-{i}",
            "merchant_id": "M-GAMB-001",
            "transaction_purpose": "top up",
        })
    # Structuring: 5x RM2,900 below RM3,000 threshold
    for i in range(5):
        rows.append({
            "transaction_id": f"TX-STRUCT-{i:02d}",
            "source_account": "EWALLET-STRUCT-01",
            "destination_account": "C-GAMB-001",
            "amount": Decimal("2900"),
            "currency": "MYR",
            "transaction_time": now - timedelta(hours=i),
            "payment_channel": "ewallet_transfer",
            "transaction_reference": f"STR-{i}",
            "merchant_id": "M-GAMB-001",
            "transaction_purpose": "top up",
        })
    # Layering chain: A -> B -> C -> D preserving amount 3000
    chain = ["C-GAMB-001", "EWALLET-SHELL-01", "C-ECOM-002", "EWALLET-EXIT"]
    for i in range(len(chain) - 1):
        rows.append({
            "transaction_id": f"TX-LAYER-{i:02d}",
            "source_account": chain[i],
            "destination_account": chain[i + 1],
            "amount": Decimal("3000"),
            "currency": "MYR",
            "transaction_time": now - timedelta(minutes=15 * i),
            "payment_channel": "merchant_payment",
            "transaction_reference": f"LAYER-{i}",
            "merchant_id": None,
            "transaction_purpose": "invoice",
        })
    # Payment intermediary settlement
    for i in range(3):
        rows.append({
            "transaction_id": f"TX-PSP-{i:02d}",
            "source_account": "PSP-AGGREGATOR-01",
            "destination_account": "C-ECOM-002",
            "amount": Decimal("50000"),
            "currency": "MYR",
            "transaction_time": now - timedelta(hours=6 + i),
            "payment_channel": "aggregated_settlement",
            "transaction_reference": "",
            "merchant_id": "M-ECOM-002",
            "transaction_purpose": "settlement",
        })
    return rows


def main() -> None:
    init_db()
    companies, txns = generate()
    with session_scope() as s:
        # idempotent-ish: clear demo tables
        s.query(TransactionModel).delete()
        s.query(CompanyModel).delete()
        for c in companies:
            s.add(CompanyModel(**c))
        for t in txns:
            s.add(TransactionModel(**t))
    print(f"Seeded {len(companies)} companies and {len(txns)} transactions.")


if __name__ == "__main__":
    main()
