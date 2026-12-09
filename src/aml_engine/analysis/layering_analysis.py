from __future__ import annotations

import networkx as nx


def detect_layering_chains(transactions, max_hops: int = 4,
                           max_duration_hours: float = 6.0,
                           amount_tolerance: float = 0.10) -> list[dict]:
    """Find A→B→C→D chains where amount is preserved and each hop is fast."""
    g = nx.DiGraph()
    for t in transactions:
        g.add_edge(t.source_account, t.destination_account,
                   amount=float(t.amount), time=t.transaction_time,
                   txn_id=t.transaction_id)

    chains = []
    for node in g.nodes:
        for path in nx.all_simple_paths(g, node, [n for n in g.nodes if n != node],
                                        cutoff=max_hops):
            if len(path) < 3:
                continue
            edge_data = [g[path[i]][path[i + 1]] for i in range(len(path) - 1)]
            first_amt = edge_data[0]["amount"]
            if not all(abs(e["amount"] - first_amt) / max(first_amt, 1) <= amount_tolerance
                       for e in edge_data):
                continue
            times = [e["time"] for e in edge_data]
            if times != sorted(times):
                continue
            duration_h = (times[-1] - times[0]).total_seconds() / 3600
            if duration_h > max_duration_hours:
                continue
            chains.append({
                "path": path,
                "amount": first_amt,
                "duration_hours": round(duration_h, 2),
                "hops": len(path) - 1,
                "txn_ids": [e["txn_id"] for e in edge_data],
            })
    # dedupe by path
    seen = set()
    out = []
    for c in chains:
        key = tuple(c["path"])
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
