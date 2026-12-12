"""Live status streaming -- a simple 'intake -> ... -> awaiting human review'
trace using stream_mode='updates' (just the diff each node produced, which
is the right mode for a step-by-step live trace rather than full state dumps
or token-level output).

Run:
    python demo_streaming.py
"""

from app.graph import build_graph, get_checkpointer
from scenarios.scenario_data import SCENARIOS

THREAD_ID = "scenario-3-streaming-demo"

STEP_LABEL = {
    "intake": "intake",
    "pending": "awaiting more info",
    "verify": "verifying business registration",
    "financial": "scoring financial risk",
    "compliance": "screening sanctions/compliance",
    "insurance": "validating insurance",
    "tier": "computing risk tier",
    "auto_approve": "auto-approving",
    "human_review": "awaiting human review",
    "outcome": "generating outcome",
}


def main():
    with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}}
        application = SCENARIOS[3]["application"]

        print(f"Streaming live status for {application['company_name']!r}:\n")
        trace = []
        for update in graph.stream({"application": application}, config, stream_mode="updates"):
            for node_name in update:
                label = "PAUSED (interrupt)" if node_name == "__interrupt__" else STEP_LABEL.get(node_name, node_name)
                trace.append(label)
                print(f"  -> {label}")
        print("\nFull trace:", " -> ".join(trace))


if __name__ == "__main__":
    main()
