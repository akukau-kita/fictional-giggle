from aml_engine.risk.combination import detect_combinations


def test_mule_and_structuring_combine():
    combos = detect_combinations({"AML-007", "AML-008"})
    assert any(c["combination"] == "COMBO-MULE-STRUCT" for c in combos)


def test_single_rule_does_not_combine():
    assert detect_combinations({"AML-007"}) == []


def test_triple_combination_has_high_bonus():
    combos = detect_combinations({"AML-007", "AML-008", "AML-010"})
    assert any(c["combination"] == "COMBO-STRUCT-MULE-LAYER" for c in combos)
    assert max(c["bonus"] for c in combos) >= 0.30
