"""Tests for the pure business-rule functions -- no LangGraph involved.
This is the same logic check_rules.py runs manually, restructured as
real pytest assertions.
"""

import pytest

from app.business_rules import (
    category_risk,
    compute_tier,
    credit_terms_flag,
    find_missing_fields,
    insurance_below_minimum,
    is_sanctions_flagged,
    years_in_business_band,
)
from scenarios.scenario_data import SCENARIOS


def evaluate(application: dict) -> dict:
    missing = find_missing_fields(application)
    if missing:
        return {"missing_fields": missing}

    years_band = years_in_business_band(application["years_in_business"])
    cat_risk = category_risk(application["category"])
    credit_flag = credit_terms_flag(application["annual_revenue"], application["requested_terms"])
    ins_flag = insurance_below_minimum(application["insurance_amount"], cat_risk)
    sanctions = is_sanctions_flagged(application["screening_name"])

    tier, flags, priority = compute_tier(years_band, cat_risk, credit_flag, ins_flag, sanctions)
    return {"tier": tier, "priority": priority, "flags": flags}


@pytest.mark.parametrize("number", [1, 2, 3, 4, 6, 7, 8])
def test_tier_matches_brief_expectation(number):
    scenario = SCENARIOS[number]
    result = evaluate(scenario["application"])
    assert result["tier"] == scenario["expected_tier"]


def test_scenario_5_flags_missing_insurance_certificate():
    result = evaluate(SCENARIOS[5]["application"])
    assert result == {"missing_fields": ["insurance_certificate"]}


def test_scenario_1_has_zero_flags():
    result = evaluate(SCENARIOS[1]["application"])
    assert result["flags"] == []
    assert result["priority"] == "standard"


def test_scenario_4_sanctions_gate_forces_critical_priority():
    """The hard gate: mandatory review regardless of every other clean signal."""
    result = evaluate(SCENARIOS[4]["application"])
    assert result["priority"] == "critical"
    assert "SANCTIONS_SCREENING_MATCH" in result["flags"]


def test_scenario_3_high_risk_has_multiple_flags():
    result = evaluate(SCENARIOS[3]["application"])
    assert result["priority"] == "urgent"
    assert len(result["flags"]) >= 3


def test_credit_terms_flag_thresholds():
    # revenue under 500K + NET-60 -> flagged
    assert credit_terms_flag(400_000, "NET-60") is True
    # revenue under 500K but NET-30 -> not flagged
    assert credit_terms_flag(400_000, "NET-30") is False
    # revenue at/above 500K, even NET-90 -> not flagged
    assert credit_terms_flag(500_000, "NET-90") is False


def test_insurance_minimum_is_category_dependent():
    assert insurance_below_minimum(1_200_000, "standard") is False
    assert insurance_below_minimum(1_200_000, "elevated") is True  # needs 2M for elevated
    assert insurance_below_minimum(2_000_000, "elevated") is False


def test_years_in_business_bands():
    assert years_in_business_band(5) == "low"
    assert years_in_business_band(8) == "low"
    assert years_in_business_band(4) == "medium"
    assert years_in_business_band(2) == "medium"
    assert years_in_business_band(1) == "high"
    assert years_in_business_band(0) == "high"
