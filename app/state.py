"""VendorGate state schema.

REDUCER DECISION
----------------
Only `audit_log` uses a reducer (`operator.add`). Everything else is a
plain overwrite. Why:

- This graph has no parallel branches -- it's a strictly sequential
  pipeline with one loop-back path (Pending -> Intake) and one
  human-gated branch. Plain overwrite is not at risk of two nodes
  racing on the same key, so there's no correctness reason to reduce
  every field.
- `audit_log` is different: it is written to by literally every node
  in the graph, across the *entire* run, including after we loop back
  through Pending -> Intake to re-validate a resumed application. If
  `audit_log` were a plain overwrite, the node that runs last would
  wipe out every audit entry written before it -- and reconstructing
  "every step, every score, every decision" (required for scenario 8)
  would be impossible. `operator.add` turns each node's
  `{"audit_log": [entry]}` return value into an *append*, so the log
  is always the full, ordered history of the run, however many times
  we loop.
- Per-signal fields (years_risk_band, category_risk, credit_terms_flag,
  insurance_flag, sanctions_flag) are deliberately plain overwrite and
  deliberately *separate* from each other, rather than one running
  "flags" list that every node appends to. That's what lets a loop
  back through Pending -> Intake -> Verify -> ... cleanly *recompute*
  each signal from scratch on the resumed data, instead of stacking
  duplicate/stale flags from the first pass on top of the new ones.
  The final human-readable `flags` list is assembled once, at tiering
  time, from these independent fields -- so it's always a fresh
  snapshot, never an accumulation.
"""

import operator
from typing import Annotated, Optional, TypedDict


class VendorApplication(TypedDict, total=False):
    company_name: str
    registration_number: str
    years_in_business: Optional[int]
    category: str
    annual_revenue: Optional[float]
    requested_terms: str
    has_business_license: bool
    has_insurance_certificate: bool
    insurance_amount: Optional[float]
    has_compliance_attestation: bool
    screening_name: str


class VendorGateState(TypedDict, total=False):
    # --- raw application data (mutated in place when missing info is supplied) ---
    application: VendorApplication

    # --- intake ---
    missing_fields: list[str]

    # --- per-signal computed results (plain overwrite -- see module docstring) ---
    years_risk_band: str            # "low" | "medium" | "high"
    category_risk: str              # "standard" | "elevated"
    credit_terms_flag: bool
    insurance_flag: bool
    sanctions_flag: bool

    # --- tiering ---
    flags: list[str]                # human-readable, assembled fresh at tiering time
    tier: str                       # "LOW" | "MEDIUM" | "HIGH"
    review_priority: str            # "standard" | "urgent" | "critical"

    # --- human review ---
    review_decision: str            # "approve" | "reject" | "more_info"
    review_reason: str

    # --- final outcome ---
    status: str                     # "pending_info" | "auto_approved" | "in_review" | "approved" | "rejected"
    outcome: dict

    # --- audit trail (append-only across the whole run -- see module docstring) ---
    audit_log: Annotated[list[dict], operator.add]
