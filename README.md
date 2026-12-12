# VendorGate

A vendor-onboarding workflow built with **LangGraph**. Vendor applications go through automated checks, get a risk tier, and either auto-approve or pause for a **human reviewer** (`interrupt()`), with durable state so a run can be stopped and resumed from a completely separate process.

## Flow

`intake → (pending ⇄ intake) → verify → financial → compliance → insurance → tier → auto_approve | human_review → outcome`

- **Intake / Pending** – validates required fields; missing info parks the case until supplied, then loops back.
- **Scoring nodes** – years-in-business, category risk & credit terms, sanctions screening (stubbed watchlist), insurance minimums.
- **Tiering** – combines the signals into a tier and review priority.
- **Human review** – `interrupt()` pauses the graph; the reviewer approves, rejects or requests more info.
- **Audit trail** – append-only `audit_log` (the only reducer in the state) reconstructs the whole run.
- **Persistence** – `SqliteSaver` checkpointer (swap for `PostgresSaver` in production).

See [DESIGN_NOTES.md](DESIGN_NOTES.md) for the state-schema, reducer and checkpointer reasoning.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
pytest                          # 22 tests
python run_core_scenarios.py    # the 8 scenarios
python demo_pause_resume_part1.py && python demo_pause_resume_part2.py   # pause/resume across processes
python demo_audit_trail.py
python demo_streaming.py
```
