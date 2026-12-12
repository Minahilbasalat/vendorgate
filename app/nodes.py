"""VendorGate graph nodes.

Each node returns only the fields it changed (LangGraph merges the rest).
Every node also appends one entry to `audit_log` -- that's the whole audit
trail requirement satisfied for free, just by being disciplined about it
in each node rather than bolting logging on separately.

INTERRUPT PLACEMENT
--------------------
There are exactly two `interrupt()` calls, and they're deliberately the
*same mechanism* used for two different purposes:

1. `pending_node` -- pauses when intake is incomplete, or when a human
   reviewer asked for more info. Surfaces exactly what's missing so
   whoever resumes it knows precisely what to supply.
2. `human_review_node` -- pauses when tiering routes to a human. Surfaces
   the tier, priority, and the *specific* flags that triggered it (never
   just "please review") so a reviewer can decide without digging through
   the audit log.

Why the same mechanism for both, instead of the "end the run at a pending
state, start a fresh one later" alternative the brief raises: `interrupt()`
already gives us everything that alternative pattern is trying to achieve
-- it genuinely stops execution (no process spinning, no resources held)
and the checkpoint sits there indefinitely until something calls
`Command(resume=...)`, whether that's ten seconds or ten weeks later. The
alternative (end the run, manually re-invoke later) would require us to
reconstruct "where were we" ourselves; `interrupt()` does that for free
via the checkpoint. The one real cost is that both pause points now share
one primitive instead of two, so the payload shape has to carry enough
context (which one is this, what's needed) for whoever's resuming to
know what to send back -- which is why both payloads are structured
dicts, not bare strings.
"""

from langgraph.types import interrupt

from app.business_rules import (
    category_risk,
    compute_tier,
    credit_terms_flag,
    find_missing_fields,
    insurance_below_minimum,
    is_sanctions_flagged,
    now,
    years_in_business_band,
)


def _log(step: str, detail: dict) -> dict:
    return {"audit_log": [{"step": step, "timestamp": now(), "detail": detail}]}


def intake_node(state: dict) -> dict:
    application = state["application"]
    missing = find_missing_fields(application)
    update = _log("intake", {"missing_fields": missing})
    update["missing_fields"] = missing
    if not missing:
        update["status"] = "in_progress"
    return update


def route_after_intake(state: dict) -> str:
    return "pending" if state.get("missing_fields") else "verify"


def pending_node(state: dict) -> dict:
    payload = {
        "reason": "awaiting_more_info",
        "missing_fields": state.get("missing_fields", []),
        "review_reason": state.get("review_reason"),  # set if we got here from a "more_info" review decision
        "company_name": state["application"].get("company_name"),
        "instructions": "Resume with Command(resume={...fields to update on the application...})",
    }
    supplied = interrupt(payload)
    updated_application = {**state["application"], **supplied}
    update = _log("pending_resumed", {"supplied_fields": list(supplied.keys())})
    update["application"] = updated_application
    update["status"] = "in_progress"
    return update


def verify_node(state: dict) -> dict:
    band = years_in_business_band(state["application"]["years_in_business"])
    update = _log("business_verification", {"years_risk_band": band})
    update["years_risk_band"] = band
    return update


def financial_node(state: dict) -> dict:
    application = state["application"]
    cat_risk = category_risk(application["category"])
    credit_flag = credit_terms_flag(application["annual_revenue"], application["requested_terms"])
    update = _log(
        "financial_risk_scoring",
        {"category_risk": cat_risk, "credit_terms_flag": credit_flag},
    )
    update["category_risk"] = cat_risk
    update["credit_terms_flag"] = credit_flag
    return update


def compliance_node(state: dict) -> dict:
    sanctions = is_sanctions_flagged(state["application"]["screening_name"])
    update = _log("compliance_sanctions_screening", {"sanctions_flag": sanctions})
    update["sanctions_flag"] = sanctions
    return update


def insurance_node(state: dict) -> dict:
    application = state["application"]
    ins_flag = insurance_below_minimum(application["insurance_amount"], state["category_risk"])
    update = _log("insurance_validation", {"insurance_flag": ins_flag})
    update["insurance_flag"] = ins_flag
    return update


def tier_node(state: dict) -> dict:
    tier, flags, priority = compute_tier(
        state["years_risk_band"],
        state["category_risk"],
        state["credit_terms_flag"],
        state["insurance_flag"],
        state["sanctions_flag"],
    )
    update = _log("risk_tiering", {"tier": tier, "priority": priority, "flags": flags})
    update["tier"] = tier
    update["flags"] = flags
    update["review_priority"] = priority
    return update


def route_after_tier(state: dict) -> str:
    return "auto_approve" if state["tier"] == "LOW" else "human_review"


def auto_approve_node(state: dict) -> dict:
    update = _log("auto_approve", {"tier": state["tier"]})
    update["status"] = "auto_approved"
    return update


def human_review_node(state: dict) -> dict:
    application = state["application"]
    payload = {
        "reason": "human_review_required",
        "company_name": application["company_name"],
        "tier": state["tier"],
        "priority": state["review_priority"],
        "flags": state["flags"],
        "application_summary": {
            "years_in_business": application["years_in_business"],
            "category": application["category"],
            "annual_revenue": application["annual_revenue"],
            "requested_terms": application["requested_terms"],
            "insurance_amount": application["insurance_amount"],
            "screening_name": application["screening_name"],
        },
        "instructions": (
            "Resume with Command(resume={'action': 'approve'|'reject'|'more_info', "
            "'reason': '...'})"
        ),
    }
    decision = interrupt(payload)
    update = _log(
        "human_review_decision",
        {"action": decision["action"], "reason": decision.get("reason", "")},
    )
    update["review_decision"] = decision["action"]
    update["review_reason"] = decision.get("reason", "")
    if decision["action"] == "more_info":
        # feed the reviewer's reason forward so pending_node's interrupt payload
        # carries *why* more info is needed, not just "missing_fields" (which
        # may be empty -- the reviewer is asking for something beyond intake's
        # required-field checklist, e.g. "updated insurance certificate").
        update["missing_fields"] = decision.get("missing_fields", [])
    return update


def route_after_human_review(state: dict) -> str:
    return "pending" if state["review_decision"] == "more_info" else "outcome"


def outcome_node(state: dict) -> dict:
    application = state["application"]

    if state.get("status") == "auto_approved":
        outcome = {
            "type": "approval",
            "contract_terms": application["requested_terms"],
            "reason": "Auto-approved: no risk flags on any signal.",
        }
        final_status = "approved"
    elif state.get("review_decision") == "approve":
        outcome = {
            "type": "approval",
            "contract_terms": application["requested_terms"],
            "reason": state.get("review_reason") or "Approved after human review.",
        }
        final_status = "approved"
    else:
        outcome = {
            "type": "rejection",
            "reason": state.get("review_reason") or "Rejected after human review.",
        }
        final_status = "rejected"

    update = _log("outcome_generation", outcome)
    update["outcome"] = outcome
    update["status"] = final_status
    return update
