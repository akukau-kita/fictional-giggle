from __future__ import annotations

from collections import defaultdict
from datetime import timedelta


def detect_structuring(transactions, thresholds=(3_000, 25_000),
                       proximity_pct: float = 0.05, min_count: int = 3,
                       window_hours: int = 24) -> list[dict]:
    """Cluster sub-threshold transactions whose aggregate exceeds the threshold."""
    hits = []
    by_source = defaultdict(list)
    for t in transactions:
        by_source[t.source_account].append(t)

    for source, txns in by_source.items():
        txns.sort(key=lambda x: x.transaction_time)
        for threshold in thresholds:
            lo = threshold * (1 - proximity_pct)
            hi = threshold
            near = [t for t in txns if lo <= float(t.amount) < hi]
            for i, t in enumerate(near):
                window_end = t.transaction_time + timedelta(hours=window_hours)
                cluster = [x for x in near[i:] if x.transaction_time <= window_end]
                if len(cluster) >= min_count:
                    aggregate = sum(float(x.amount) for x in cluster)
                    if aggregate >= threshold:
                        hits.append({
                            "account_id": source,
                            "threshold": threshold,
                            "txn_count": len(cluster),
                            "aggregate": round(aggregate, 2),
                            "window_start": cluster[0].transaction_time,
                            "window_end": cluster[-1].transaction_time,
                            "evidence": {
                                "amounts": [float(x.amount) for x in cluster],
                                "ids": [x.transaction_id for x in cluster],
                            },
                        })
                        break
    return hits
