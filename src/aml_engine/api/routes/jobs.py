from fastapi import APIRouter

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/run-pipeline")
def run_pipeline_job():
    return {"status": "queued", "job": "run_pipeline"}
