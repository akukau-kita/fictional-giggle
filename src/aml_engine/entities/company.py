from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Company:
    company_id: str
    company_name: str
    registration_number: Optional[str] = None
    business_type: Optional[str] = None
    merchant_id: Optional[str] = None
    risk_status: str = "UNASSESSED"
    suspected_gambling_link: bool = False
    owner_id: Optional[str] = None
