from fastapi import APIRouter
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.database.models import TransactionModel

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("")
def list_transactions():
    with session_scope() as s:
        rows = s.scalars(select(TransactionModel).order_by(TransactionModel.transaction_time.desc())).all()
        return [
            {
                "transaction_id": t.transaction_id,
                "source_account": t.source_account,
                "destination_account": t.destination_account,
                "amount": float(t.amount),
                "currency": t.currency,
                "transaction_time": t.transaction_time.isoformat(),
                "payment_channel": t.payment_channel,
                "transaction_reference": t.transaction_reference,
                "merchant_id": t.merchant_id,
                "transaction_purpose": t.transaction_purpose,
            }
            for t in rows
        ]
