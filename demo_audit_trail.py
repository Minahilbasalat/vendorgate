"""Scenario 8: full audit trail reconstruction on a completed case, using
get_state_history (time travel) rather than reading application logs.

Run:
    python demo_audit_trail.py
"""

from app.graph import build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS

THREAD_ID = "scenario-8-demo"

SCORE_FIELDS = (
    "years_risk_band", "category_risk", "credit_terms_flag",
    "insurance_flag", "sanctions_flag", "tier", "status",
)


def main():
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}}

        application = SCENARIOS[8]["application"]
        result = graph.invoke({"application": application}, config)
        print(f"Case completed: status={result['status']}, tier={result['tier']}\n")

        print("--- Reconstructing every step via get_state_history (time travel) ---")
        history = list(graph.get_state_history(config))
        history.reverse()  # oldest checkpoint first

        for i, snapshot in enumerate(history):
            entries = snapshot.values.get("audit_log", [])
            last_entry = entries[-1] if entries else None
            print(f"\ncheckpoint {i}  (next to run: {snapshot.next})")
            if last_entry:
                print(f"  step just logged: [{last_entry['step']}] {last_entry['detail']}")
            known_scores = {k: snapshot.values[k] for k in SCORE_FIELDS if k in snapshot.values}
            if known_scores:
                print(f"  scores known at this point: {known_scores}")

        print("\n--- Final get_state() snapshot ---")
        final_snapshot = graph.get_state(config)
        print("outcome:", final_snapshot.values["outcome"])
        print("\nFull ordered audit log (every decision that led here):")
        for entry in final_snapshot.values["audit_log"]:
            print(f"  [{entry['step']}] {entry['detail']}")


if __name__ == "__main__":
    main()
