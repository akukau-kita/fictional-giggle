"""Multi-signal combinations that individually wouldn't escalate but together do."""

COMBINATIONS = {
    "COMBO-MULE-STRUCT": {
        "rules": {"AML-007", "AML-008"},
        "bonus": 0.20,
        "narrative": "Mule account behaviour + structuring pattern — hallmark of coordinated laundering.",
    },
    "COMBO-SHELL-LAYER": {
        "rules": {"AML-009", "AML-010"},
        "bonus": 0.25,
        "narrative": "Corporate-form disguise + multi-hop layering — classic shell-chain.",
    },
    "COMBO-GAMB-MULE": {
        "rules": {"AML-001", "AML-007"},
        "bonus": 0.15,
        "narrative": "Suspected gambling exposure flowing through mule infrastructure.",
    },
    "COMBO-STRUCT-MULE-LAYER": {
        "rules": {"AML-007", "AML-008", "AML-010"},
        "bonus": 0.30,
        "narrative": "Structuring + mule + layering — mature laundering network.",
    },
}


def detect_combinations(rule_ids: set[str]) -> list[dict]:
    out = []
    for name, spec in COMBINATIONS.items():
        if spec["rules"].issubset(rule_ids):
            out.append({
                "combination": name,
                "rules": sorted(spec["rules"]),
                "bonus": spec["bonus"],
                "narrative": spec["narrative"],
            })
    return out
