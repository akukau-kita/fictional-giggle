from __future__ import annotations

from collections import defaultdict
from datetime import timedelta


def compute_mule_indicators(transactions, window_hours: int = 24,
                            min_fan_in: int = 5, max_hold_hours: float = 6.0,
                            min_velocity: int = 20) -> list[dict]:
    """Fan-in/out, hold-time, velocity and round-amount detection per account."""
    by_account = defaultdict(lambda: {"inflow": [], "outflow": []})
    for t in transactions:
        by_account[t.destination_account]["inflow"].append(t)
        by_account[t.source_account]["outflow"].append(t)

    results = []
    for account, groups in by_account.items():
        inflow = groups["inflow"]
        outflow = groups["outflow"]

        fan_in = len({t.source_account for t in inflow})
        fan_out = len({t.destination_account for t in outflow})

        hold_times = []
        for out_t in outflow:
            matches = [
                in_t for in_t in inflow
                if abs(float(in_t.amount) - float(out_t.amount)) / max(float(out_t.amount), 1) < 0.05
                and in_t.transaction_time <= out_t.transaction_time
            ]
            if matches:
                earliest = min(m.transaction_time for m in matches)
                delta_h = (out_t.transaction_time - earliest).total_seconds() / 3600
                hold_times.append(delta_h)
        avg_hold = sum(hold_times) / len(hold_times) if hold_times else 999.0

        all_t = sorted(inflow + outflow, key=lambda x: x.transaction_time)
        max_velocity = 0
        for i, t in enumerate(all_t):
            end = t.transaction_time + timedelta(hours=window_hours)
            cnt = sum(1 for x in all_t[i:] if x.transaction_time <= end)
            max_velocity = max(max_velocity, cnt)

        round_count = sum(1 for t in inflow + outflow if float(t.amount) % 100 == 0)
        round_ratio = round_count / max(len(inflow) + len(outflow), 1)

        score = 0.0
        if fan_in >= min_fan_in:
            score += 0.25
        if fan_out >= min_fan_in:
            score += 0.15
        if avg_hold <= max_hold_hours:
            score += 0.30
        if max_velocity >= min_velocity:
            score += 0.20
        if round_ratio >= 0.7:
            score += 0.10

        if score > 0:
            results.append({
                "account_id": account,
                "fan_in": fan_in,
                "fan_out": fan_out,
                "avg_hold_hours": round(avg_hold, 2),
                "txn_count_24h": max_velocity,
                "round_amount_ratio": round(round_ratio, 3),
                "mule_score": round(score, 3),
            })
    return sorted(results, key=lambda r: r["mule_score"], reverse=True)
