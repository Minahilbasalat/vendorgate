"""Phase 3: scenarios 2, 3, 6, 7.

Run:
    python run_core_scenarios.py

Uses fresh thread_ids per scenario so this is safely re-runnable.
"""

import os

from langgraph.types import Command

from app.graph import DB_PATH, build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS


def interrupt_payload(result):
    return result["__interrupt__"][0].value


def scenario_2_medium_standard_review():
    print("\n=== Scenario 2: medium-risk vendor -> standard-priority human review ===")
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "scenario-2"}}
        result = graph.invoke({"application": SCENARIOS[2]["application"]}, config)

        payload = interrupt_payload(result)
        print("interrupt payload:", payload)
        assert payload["tier"] == "MEDIUM"
        assert payload["priority"] == "standard"

        final = graph.invoke(
            Command(resume={"action": "approve", "reason": "Signals reviewed, acceptable."}),
            config,
        )
        assert final["status"] == "approved"
        print("final status:", final["status"], "| outcome:", final["outcome"])
        print("PASS")


def scenario_3_high_urgent_review():
    print("\n=== Scenario 3: high-risk vendor -> urgent-priority review, multiple flags ===")
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "scenario-3"}}
        result = graph.invoke({"application": SCENARIOS[3]["application"]}, config)

        payload = interrupt_payload(result)
        print("interrupt payload:", payload)
        assert payload["tier"] == "HIGH"
        assert payload["priority"] == "urgent"
        assert len(payload["flags"]) >= 3

        final = graph.invoke(
            Command(resume={"action": "approve", "reason": "Accepted with elevated terms."}),
            config,
        )
        assert final["status"] == "approved"
        print("final status:", final["status"], "| outcome:", final["outcome"])
        print("PASS")


def scenario_6_medium_rejected():
    print("\n=== Scenario 6: medium-risk vendor -> reviewer rejects ===")
    scenario = SCENARIOS[6]
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "scenario-6"}}
        result = graph.invoke({"application": scenario["application"]}, config)

        payload = interrupt_payload(result)
        assert payload["tier"] == "MEDIUM"

        final = graph.invoke(
            Command(resume={"action": "reject", "reason": scenario["review_reason"]}),
            config,
        )
        assert final["status"] == "rejected"
        assert final["outcome"]["type"] == "rejection"
        assert final["outcome"]["reason"] == scenario["review_reason"]
        print("final status:", final["status"])
        print("final outcome:", final["outcome"])
        print("PASS -- rejection carries the actual reviewer reason, not a generic message")


def scenario_7_high_more_info_loop():
    print("\n=== Scenario 7: high-risk vendor -> reviewer requests more info -> loops back ===")
    scenario = SCENARIOS[7]
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "scenario-7"}}

        result = graph.invoke({"application": scenario["application"]}, config)
        payload = interrupt_payload(result)
        print("1st interrupt (human_review):", payload)
        assert payload["tier"] == "HIGH"
        flags_before = payload["flags"]

        result = graph.invoke(
            Command(resume={"action": "more_info", "reason": scenario["review_reason"], "missing_fields": ["updated_insurance_certificate"]}),
            config,
        )
        payload = interrupt_payload(result)
        print("2nd interrupt (pending, reviewer's ask):", payload)
        assert payload["reason"] == "awaiting_more_info"
        assert payload["review_reason"] == scenario["review_reason"]

        # supply the updated info -- this loops: pending -> intake -> verify -> ...
        # -> tier -> human_review, recomputing every signal fresh.
        result = graph.invoke(Command(resume=scenario["resume_info"]), config)
        audit_steps_so_far = [e["step"] for e in result["audit_log"]]
        print("audit_log after the loop-back so far:", audit_steps_so_far)

        payload = interrupt_payload(result)
        print("3rd interrupt (human_review again, recomputed flags):", payload)
        flags_after = payload["flags"]
        # insurance flag should have cleared (2.2M now clears the 2M elevated-category
        # minimum), but years-in-business and aggressive-credit-terms flags are still
        # real -- so the flag set genuinely changed, it wasn't just stacked on top of
        # the old one.
        assert "insurance_below_category_minimum" in flags_before
        assert "insurance_below_category_minimum" not in flags_after
        assert flags_after != flags_before

        final = graph.invoke(
            Command(resume={"action": "approve", "reason": "Updated insurance certificate satisfies requirement."}),
            config,
        )
        assert final["status"] == "approved"
        print("final status:", final["status"], "| outcome:", final["outcome"])
        print("full audit trail:", [e["step"] for e in final["audit_log"]])
        print("PASS -- flags were recomputed fresh on loop-back, not accumulated")


if __name__ == "__main__":
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    scenario_2_medium_standard_review()
    scenario_3_high_urgent_review()
    scenario_6_medium_rejected()
    scenario_7_high_more_info_loop()