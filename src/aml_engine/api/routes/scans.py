from fastapi import APIRouter, Depends

from aml_engine.analysis.layering_analysis import detect_layering_chains
from aml_engine.analysis.mule_analysis import compute_mule_indicators
from aml_engine.analysis.structuring_analysis import detect_structuring
from aml_engine.database.connection import session_scope
from aml_engine.database.models import TransactionModel
from aml_engine.entities.transaction import Transaction
from aml_engine.security.auth import require_user

router = APIRouter(prefix="/api/scans", tags=["scans"], dependencies=[Depends(require_user)])


def _load_txns():
    with session_scope() as s:
        rows = s.query(TransactionModel).all()
        return [Transaction(
            transaction_id=r.transaction_id, source_account=r.source_account,
            destination_account=r.destination_account, amount=r.amount,
            currency=r.currency, transaction_time=r.transaction_time,
            payment_channel=r.payment_channel,
            transaction_reference=r.transaction_reference,
            merchant_id=r.merchant_id, transaction_purpose=r.transaction_purpose,
        ) for r in rows]


@router.get("/mule")
def mule_scan():
    return compute_mule_indicators(_load_txns())


@router.get("/structuring")
def structuring_scan():
    return detect_structuring(_load_txns())


@router.get("/layering")
def layering_scan(max_hops: int = 4):
    return detect_layering_chains(_load_txns(), max_hops=max_hops)
