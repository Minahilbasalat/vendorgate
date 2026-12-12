"""Phase 2 smoke test -- confirms the graph itself is wired correctly.

Run:
    python check_graph.py

Deletes any existing checkpoint DB first so this is repeatable.
"""

import os

from langgraph.types import Command

from app.graph import DB_PATH, build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS


def run_straight_through():
    print("\n=== Scenario 1: clean vendor, should auto-approve with zero interrupts ===")
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "smoke-scenario-1"}}
        initial_state = {"application": SCENARIOS[1]["application"]}
        result = graph.invoke(initial_state, config)
        print("status:", result["status"])
        print("tier:", result["tier"])
        print("outcome:", result["outcome"])
        print("audit_log steps:", [e["step"] for e in result["audit_log"]])
        assert result["status"] == "approved"
        assert "__interrupt__" not in result
        print("PASS")


def run_sanctions_gate_interrupt():
    print("\n=== Scenario 4: sanctions match, must interrupt for human review ===")
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": "smoke-scenario-4"}}
        initial_state = {"application": SCENARIOS[4]["application"]}

        result = graph.invoke(initial_state, config)
        assert "__interrupt__" in result, "expected the graph to pause for human review"
        interrupt_payload = result["__interrupt__"][0].value
        print("interrupt payload surfaced to reviewer:")
        for k, v in interrupt_payload.items():
            print(f"  {k}: {v}")
        assert interrupt_payload["priority"] == "critical"
        assert "SANCTIONS_SCREENING_MATCH" in interrupt_payload["flags"]

        final = graph.invoke(
            Command(resume={"action": "approve", "reason": "Manual review cleared the name match as a false positive."}),
            config,
        )
        print("final status:", final["status"])
        print("final outcome:", final["outcome"])
        assert final["status"] == "approved"
        print("PASS")


if __name__ == "__main__":
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    run_straight_through()
    run_sanctions_gate_interrupt()