"""Scenario 5, part 1 of 2 -- run this first.

This is a SEPARATE process from part 2 on purpose: it invokes the graph on
a vendor application that's missing its insurance certificate, lets it hit
the `pending` interrupt, and then just exits. No resume call happens in
this process at all -- everything part 2 knows comes from the checkpoint
file this process leaves behind on disk.

Run:
    python demo_pause_resume_part1.py

Then, whenever you like -- close this terminal if you want, wait an hour,
whatever -- run demo_pause_resume_part2.py in a FRESH terminal/process to
prove the pause genuinely survived a real process restart.
"""

import os

from app.graph import DB_PATH, build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS

THREAD_ID = "scenario-5-demo"


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)  # clean slate for this specific demo

    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}}

        application = SCENARIOS[5]["application"]
        print(f"Submitting application for {application['company_name']!r} "
              f"-- deliberately missing its insurance certificate.")

        result = graph.invoke({"application": application}, config)

        assert "__interrupt__" in result, "expected intake to pause on missing fields"
        payload = result["__interrupt__"][0].value
        print("\nGraph paused. Interrupt payload surfaced:")
        for k, v in payload.items():
            print(f"  {k}: {v}")

        print(f"\nCheckpoint written to disk at: {os.path.abspath(DB_PATH)}")
        print(f"thread_id: {THREAD_ID!r}")
        print("\nThis process is now exiting. Nothing is running in the background.")
        print("Run `python demo_pause_resume_part2.py` -- in a NEW terminal if you want -- to resume.")


if __name__ == "__main__":
    main()
