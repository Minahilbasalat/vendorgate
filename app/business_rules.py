"""Pure business-rule functions -- the fixed rules from the project brief.

Deliberately has zero LangGraph imports. These are plain functions on
plain data, so you can sanity-check the tiering logic against the 8
required scenarios (see check_rules.py) before any graph exists at all.
"""

from datetime import datetime, timezone

# Hardcoded stand-in for a real sanctions/watchlist screening API.
FLAGGED_NAMES = {
    "redline logistics",
    "acme shell holdings",
    "north star trading co",
    "blackgate imports",
}

ELEVATED_CATEGORIES = {"food & beverage", "health & wellness products"}

INSURANCE_MINIMUMS = {
    "standard": 1_000_000,
    "elevated": 2_000_000,
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def find_missing_fields(application: dict) -> list[str]:
    """Returns a list of human-readable missing-item names, or [] if complete."""
    missing: list[str] = []

    def need(key: str, label: str | None = None) -> None:
        value = application.get(key)
        if value is None or value == "":
            missing.append(label or key)

    need("company_name")
    need("registration_number")
    need("years_in_business")
    need("category")
    need("annual_revenue")
    need("requested_terms")
    need("screening_name")

    if not application.get("has_business_license"):
        missing.append("business_license")
    if not application.get("has_compliance_attestation"):
        missing.append("compliance_attestation")
    if not application.get("has_insurance_certificate") or application.get("insurance_amount") in (None, ""):
        missing.append("insurance_certificate")

    return missing


def years_in_business_band(years: int) -> str:
    if years >= 5:
        return "low"
    if years >= 2:
        return "medium"
    return "high"


def category_risk(category: str) -> str:
    return "elevated" if category.strip().lower() in ELEVATED_CATEGORIES else "standard"


def credit_terms_flag(annual_revenue: float, requested_terms: str) -> bool:
    """Flag from the brief: revenue under $500K requesting NET-60+ is aggressive."""
    return annual_revenue < 500_000 and _parse_term_days(requested_terms) >= 60


def _parse_term_days(requested_terms: str) -> int:
    digits = "".join(ch for ch in requested_terms if ch.isdigit())
    return int(digits) if digits else 0


def insurance_below_minimum(insurance_amount: float, cat_risk: str) -> bool:
    return insurance_amount < INSURANCE_MINIMUMS[cat_risk]


def is_sanctions_flagged(screening_name: str) -> bool:
    return screening_name.strip().lower() in FLAGGED_NAMES


def compute_tier(
    years_band: str,
    cat_risk: str,
    credit_flag: bool,
    ins_flag: bool,
    sanctions: bool,
) -> tuple[str, list[str], str]:
    """Combine signals into (tier, human-readable flags, review_priority).

    Exact rules from the brief, evaluated in this order:
      1. Sanctions flag present -> mandatory human review, always, tier
         reported HIGH, priority "critical" -- independent of every other signal.
      2. LOW: zero flags -> eligible for auto-approval.
      3. HIGH: an elevated-risk category combined with >=1 other flag,
         OR three or more flags total -> priority "urgent".
      4. Otherwise (1-2 flags, no sanctions) -> MEDIUM, priority "standard".
    """
    flags: list[str] = []
    if years_band == "high":
        flags.append("years_in_business_high_risk (< 2 years)")
    elif years_band == "medium":
        flags.append("years_in_business_medium_risk (2-4 years)")
    if credit_flag:
        flags.append("aggressive_credit_terms_vs_revenue")
    if ins_flag:
        flags.append("insurance_below_category_minimum")
    if cat_risk == "elevated":
        flags.append("elevated_risk_category")
    if sanctions:
        flags.append("SANCTIONS_SCREENING_MATCH")

    if sanctions:
        return "HIGH", flags, "critical"

    flag_count = len(flags)

    if flag_count == 0:
        return "LOW", flags, "standard"

    if (cat_risk == "elevated" and flag_count >= 2) or flag_count >= 3:
        return "HIGH", flags, "urgent"

    return "MEDIUM", flags, "standard"
