from fastapi import APIRouter

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.get("/{case_id}/search")
def search_evidence(case_id: str, q: str = "", k: int = 5):
    return {"case_id": case_id, "query": q, "k": k, "results": []}
