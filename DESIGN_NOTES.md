# VendorGate — State Schema & Design Decisions

This covers the two things the brief asks for explicitly: the state
schema / reducer reasoning, and where `interrupt()` is placed and why.
It also covers the two checkpointer decisions that came up during
development, since "be ready to explain what you'd use in production
and why" is one of the brief's explicit asks.

---

## 1. State schema

The full schema is in `app/state.py`. Shape, roughly:

- `application` — the raw vendor-submitted data. Mutated in place (not
  accumulated) whenever missing info is supplied, since it represents
  "the current, correct version of what the vendor told us," not a log.
- Five independent per-signal fields — `years_risk_band`,
  `category_risk`, `credit_terms_flag`, `insurance_flag`,
  `sanctions_flag` — one written by exactly one node each.
- `flags` / `tier` / `review_priority` — assembled once, at tiering
  time, from the five signal fields above.
- `review_decision` / `review_reason` — the human reviewer's verdict.
- `status` / `outcome` — the final disposition.
- `audit_log` — the append-only history of the whole run.

## 2. The reducer decision

**Only `audit_log` uses a reducer** (`operator.add`). Every other field
is a plain overwrite. Two separate design choices sit behind that:

**Why `audit_log` needs one at all.** It's written to by every single
node across the entire run, including after looping back through
`Pending -> Intake`. A plain overwrite would mean whichever node runs
last wipes out everything logged before it — and scenario 8 (full audit
trail reconstruction) would be impossible, since there'd be nothing left
to reconstruct except the final node's own entry. `operator.add` turns
each node's `{"audit_log": [entry]}` return value into an *append*
instead, so the log is always the complete, ordered history, no matter
how many loops the run takes.

**Why nothing else needs one.** This graph has no parallel branches — a
strictly sequential pipeline with one loop-back edge and one
human-gated branch. Reducers exist to solve the problem of *two nodes
racing to write the same key at the same super-step*; nothing here does
that, so a reducer elsewhere would just be unnecessary complexity.

**Why the five signal fields are separate fields, not one running
`flags` list that every node appends to.** This was a genuine
alternative I considered and rejected. If `flags` were itself an
accumulating list, looping back through `Pending -> Intake -> Verify ->
...` after a reviewer asks for more info would re-run every scoring
node and *append* their freshly computed flags on top of the stale ones
from the first pass, rather than replacing them — you'd get duplicate
or contradictory flags sitting in the same list. Keeping each signal in
its own plain-overwrite field means a loop-back cleanly recomputes each
one from scratch, and the final `flags` list (built fresh at `tier_node`
from the five current field values) is always an accurate snapshot of
*this* pass, not an accumulation across passes. Scenario 7 is a direct
demonstration of this: the second time through, `insurance_flag` flips
from `True` to `False` and the resulting `flags` list genuinely shrinks
— it doesn't carry the old, now-resolved flag forward.

## 3. `interrupt()` placement

There are exactly two `interrupt()` calls, in `pending_node` and
`human_review_node`, and they're deliberately the *same primitive* used
for two different purposes rather than two different mechanisms.

**`pending_node`** — fires when intake finds required fields/documents
missing, or when a reviewer's decision was "more info needed." The
payload always includes `missing_fields` and, when it originated from a
review decision, the reviewer's own `review_reason` — so whoever
resumes it (which might be a completely different person than the
original submitter, e.g. someone in procurement chasing down a
document) knows exactly what's being asked for without reading the
audit log first.

**`human_review_node`** — fires whenever tiering routes to a human
(`MEDIUM`, `HIGH`, or a sanctions match). The payload surfaces the
`tier`, `review_priority` (`standard` / `urgent` / `critical`), the
*specific* `flags` that triggered review, and a condensed
`application_summary` of the numbers a reviewer actually needs (years
in business, category, revenue, requested terms, insurance amount,
screening name). The brief's requirement here was explicit — "not just
'please review'" — so the design goal was: a reviewer should be able to
make a correct decision from this payload alone, without opening the
audit log or the original application.

**Why one mechanism for both instead of the "end the run, resume fresh
later" alternative the brief raises as a real option:** `interrupt()`
already delivers everything that alternative pattern is trying to
achieve. Per the concepts doc, it genuinely stops execution — no
background process, no held resources — and the checkpoint just sits
there until something calls `Command(resume=...)`, whether that's
seconds or months later (demo_pause_resume_part1/2.py proves this
concretely: two totally separate processes, one just reading the
checkpoint the other left on disk). Building a second, different
"end-and-manually-restart" pattern on top of that would mean
reimplementing the exact "where were we, and what does the resumer need
to see" bookkeeping that `interrupt()` already does for free. The one
real cost of sharing one primitive for both purposes is that both
payloads have to be self-describing structured dicts (each carries a
`reason` field identifying which kind of pause it is) rather than a
bare string, since whoever's building the resume tooling needs to know
which of the two situations they're looking at.

## 4. Checkpointer choice

Used: `SqliteSaver`, writing to a single file on disk
(`vendorgate_checkpoints.sqlite`).

`InMemorySaver` was the obvious first candidate — it's the default
"dev checkpointer" in most LangGraph material — but it's disqualified
by this project's own requirements: scenario 5 explicitly has to survive
"actually stopping your process and resuming it later... with a fresh
script run against the same `thread_id`." `InMemorySaver`'s state lives
in the Python process's RAM; the moment that process exits, it's gone,
and a second script invocation has nothing to resume from no matter
what `thread_id` it's given.

I also tried `PostgresSaver` during development, since Postgres was
already installed locally and it's arguably the more production-honest
choice (multiple server instances can share one Postgres database;
they can't share one SQLite file the same way). I reverted to SQLite
after losing time to a local Postgres authentication issue unrelated to
LangGraph itself — a reasonable trade for a project like this, since
the two are functionally interchangeable behind the same
`get_checkpointer()` interface (both are `from_conn_string(...)`
context managers with the same shape), and switching back later is a
small, contained change to `app/graph.py`.

In an actual production deployment, this would be `PostgresSaver` or
`RedisSaver` against a real database server, for reasons SQLite
genuinely can't cover: multiple application server instances need to
share one source of truth for checkpoint state (a single SQLite file on
one machine's disk doesn't work once you have more than one server),
and you want the durability/backup/replication story a real database
server provides rather than "hope nothing happens to this one file."
