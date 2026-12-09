from __future__ import annotations

import os

import httpx

from aml_engine.core.logging import configure_logging


def notify_high(entity_id: str, score: float, rule_hits: list[str]) -> None:
    url = os.getenv("AML_WEBHOOK_URL")
    if not url:
        return
    payload = {"entity_id": entity_id, "score": score, "classification": "HIGH", "rule_hits": rule_hits}
    try:
        with httpx.Client(timeout=5.0) as c:
            for _ in range(3):
                r = c.post(url, json=payload)
                if r.status_code < 500:
                    return
    except Exception:
        # best-effort; never break the pipeline
        return
