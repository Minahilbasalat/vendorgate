"""Vendor applications for the 8 required use-case scenarios from the brief.

Each dict is a complete, valid `VendorApplication` unless the scenario is
specifically testing missing info (scenario 5), in which case a required
field/document is deliberately left out.
"""

SCENARIOS: dict[int, dict] = {
    # 1. Clean, low-risk vendor -> straight-through auto-approval, zero human touch.
    1: {
        "description": "Clean low-risk vendor",
        "expected_tier": "LOW",
        "application": {
            "company_name": "Harborline Office Supplies",
            "registration_number": "REG-10001",
            "years_in_business": 8,
            "category": "general merchandise",
            "annual_revenue": 2_000_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 1_500_000,
            "has_compliance_attestation": True,
            "screening_name": "Harborline Office Supplies",
        },
    },
    # 2. Medium-risk vendor (3 years in business, otherwise clean).
    2: {
        "description": "Medium-risk vendor (3 years in business)",
        "expected_tier": "MEDIUM",
        "application": {
            "company_name": "Cedar & Vine Goods",
            "registration_number": "REG-10002",
            "years_in_business": 3,
            "category": "general merchandise",
            "annual_revenue": 1_000_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 1_500_000,
            "has_compliance_attestation": True,
            "screening_name": "Cedar & Vine Goods",
        },
    },
    # 3. High-risk vendor: <2 years, food category, aggressive terms, insurance below minimum.
    3: {
        "description": "High-risk vendor (new, food category, aggressive terms, underinsured)",
        "expected_tier": "HIGH",
        "application": {
            "company_name": "Quickbite Snack Co",
            "registration_number": "REG-10003",
            "years_in_business": 1,
            "category": "food & beverage",
            "annual_revenue": 300_000,
            "requested_terms": "NET-60",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 500_000,
            "has_compliance_attestation": True,
            "screening_name": "Quickbite Snack Co",
        },
    },
    # 4. Otherwise low-risk vendor that fails sanctions screening -- the hard gate.
    4: {
        "description": "Otherwise-clean vendor that fails sanctions screening",
        "expected_tier": "HIGH",  # sanctions gate: mandatory review, priority "critical"
        "application": {
            "company_name": "Redline Logistics",
            "registration_number": "REG-10004",
            "years_in_business": 9,
            "category": "general merchandise",
            "annual_revenue": 3_000_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 2_000_000,
            "has_compliance_attestation": True,
            "screening_name": "Redline Logistics",
        },
    },
    # 5. Vendor missing a required document (no insurance certificate) -> pauses, resumable.
    5: {
        "description": "Vendor missing insurance certificate",
        "expected_tier": None,  # never reaches tiering until resumed
        "application": {
            "company_name": "Ironwood Wellness Supply",
            "registration_number": "REG-10005",
            "years_in_business": 6,
            "category": "health & wellness products",
            "annual_revenue": 1_800_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": False,
            "insurance_amount": None,
            "has_compliance_attestation": True,
            "screening_name": "Ironwood Wellness Supply",
        },
        # supplied later, after the "real time gap", to unblock intake:
        "resume_info": {
            "has_insurance_certificate": True,
            "insurance_amount": 2_500_000,
        },
    },
    # 6. Human reviewer rejects a medium-risk vendor.
    6: {
        "description": "Medium-risk vendor, reviewer rejects",
        "expected_tier": "MEDIUM",
        "application": {
            "company_name": "Fernbrook Trading",
            "registration_number": "REG-10006",
            "years_in_business": 4,
            "category": "general merchandise",
            "annual_revenue": 900_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 1_200_000,
            "has_compliance_attestation": True,
            "screening_name": "Fernbrook Trading",
        },
        "review_decision": "reject",
        "review_reason": "Registration number could not be verified against state records.",
    },
    # 7. Human reviewer requests more info on a high-risk vendor -> loops back to Pending.
    7: {
        "description": "High-risk vendor, reviewer requests more info",
        "expected_tier": "HIGH",
        "application": {
            "company_name": "Sparrowgate Foods",
            "registration_number": "REG-10007",
            "years_in_business": 1,
            "category": "food & beverage",
            "annual_revenue": 250_000,
            "requested_terms": "NET-60",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 400_000,
            "has_compliance_attestation": True,
            "screening_name": "Sparrowgate Foods",
        },
        "review_decision": "more_info",
        "review_reason": "Need an updated insurance certificate showing at least $2M coverage before we can proceed.",
        "resume_info": {
            "insurance_amount": 2_200_000,
        },
    },
    # 8. Full audit trail reconstruction on a completed case (reuse scenario 1's shape).
    8: {
        "description": "Completed case for full audit-trail / time-travel reconstruction",
        "expected_tier": "LOW",
        "application": {
            "company_name": "Millbrook General Store",
            "registration_number": "REG-10008",
            "years_in_business": 10,
            "category": "general merchandise",
            "annual_revenue": 4_000_000,
            "requested_terms": "NET-30",
            "has_business_license": True,
            "has_insurance_certificate": True,
            "insurance_amount": 1_800_000,
            "has_compliance_attestation": True,
            "screening_name": "Millbrook General Store",
        },
    },
}
