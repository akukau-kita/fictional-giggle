from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class Transaction:
    transaction_id: str
    source_account: str
    destination_account: str
    amount: Decimal
    currency: str
    transaction_time: datetime
    payment_channel: str
    transaction_reference: Optional[str] = None
    merchant_id: Optional[str] = None
    transaction_purpose: Optional[str] = None
