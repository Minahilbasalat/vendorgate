"""Phase 1 smoke test.

No LangGraph here on purpose -- this just runs the pure business-rule
functions against all 8 required scenarios so we can eyeball correctness
of the tiering/sanctions/insurance logic *before* wiring any graph.

Run:
    python check_rules.py
"""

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
    return {
        "tier": tier,
        "priority": priority,
        "flags": flags,
    }


def main() -> None:
    for number, scenario in SCENARIOS.items():
        print(f"\n--- Scenario {number}: {scenario['description']} ---")
        result = evaluate(scenario["application"])

        if "missing_fields" in result:
            print(f"  MISSING FIELDS (pauses at intake): {result['missing_fields']}")
            continue

        expected = scenario.get("expected_tier")
        status = "OK" if expected is None or result["tier"] == expected else "MISMATCH"
        print(f"  tier={result['tier']}  priority={result['priority']}  [{status}, expected={expected}]")
        for f in result["flags"]:
            print(f"    - {f}")


if __name__ == "__main__":
    main()
