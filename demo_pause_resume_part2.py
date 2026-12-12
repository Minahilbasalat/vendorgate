"""Scenario 5, part 2 of 2 -- run this AFTER demo_pause_resume_part1.py has
already exited. This is a completely fresh Python process with no memory
of part 1 whatsoever -- everything it knows about the paused run comes
from reading the on-disk checkpoint file part 1 left behind.

Run:
    python demo_pause_resume_part2.py
"""

import os

from langgraph.types import Command

from app.graph import DB_PATH, build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS

THREAD_ID = "scenario-5-demo"


def main():
    if not os.path.exists(DB_PATH):
        raise SystemExit("No checkpoint file found -- run demo_pause_resume_part1.py first.")

    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}}

        # Prove the pause survived: read the paused state back WITHOUT resuming yet.
        snapshot = graph.get_state(config)
        print("Reading back the paused thread's state from disk (no resume yet):")
        print("  status:", snapshot.values.get("status"))
        print("  missing_fields:", snapshot.values.get("missing_fields"))
        print("  next node to run:", snapshot.next)
        print(f"  audit_log has {len(snapshot.values.get('audit_log', []))} entries so far")

        resume_info = SCENARIOS[5]["resume_info"]
        print(f"\nSupplying the missing insurance certificate now: {resume_info}")
        result = graph.invoke(Command(resume=resume_info), config)

        if "__interrupt__" in result:
            # Intake now passes -- but this vendor is in an elevated (health &
            # wellness) category, which alone routes to human review, standard
            # priority, even with every numeric signal clean.
            payload = result["__interrupt__"][0].value
            print("\nIntake now passes validation -- routed on to human review:")
            for k, v in payload.items():
                print(f"  {k}: {v}")

            final = graph.invoke(
                Command(resume={"action": "approve", "reason": "Elevated category only, no other risk signals."}),
                config,
            )
            print("\nFinal status:", final["status"])
            print("Final outcome:", final["outcome"])
        else:
            print("\nFinal status:", result["status"])
            print("Final outcome:", result["outcome"])

        print("\nFull audit trail for this thread, reconstructed entirely from the checkpoint file on disk:")
        for entry in graph.get_state(config).values["audit_log"]:
            print(f"  [{entry['step']}] {entry['detail']}")


if __name__ == "__main__":
    main()
