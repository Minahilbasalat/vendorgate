"""Tests for scenario 5 (pending pause/resume) and scenario 8 (audit
trail reconstruction via get_state_history).

Note: this tests the pending/resume *mechanics* in-process, which is a
valid and useful correctness check -- but it is NOT a substitute for the
genuine cross-process test. That's what demo_pause_resume_part1.py /
demo_pause_resume_part2.py are for, and that distinction matters: pytest
can't prove a checkpoint survives a real process restart, only that the
resume logic is correct once you're holding a valid state to resume.
"""

from langgraph.types import Command

from scenarios.scenario_data import SCENARIOS


def test_scenario_5_pending_pauses_and_resumes(graph, config):
    result = graph.invoke({"application": SCENARIOS[5]["application"]}, config)
    assert "__interrupt__" in result

    payload = result["__interrupt__"][0].value
    assert payload["missing_fields"] == ["insurance_certificate"]

    # get_state independently confirms the pause, not just the invoke() return value
    snapshot = graph.get_state(config)
    assert snapshot.next == ("pending",)

    final = graph.invoke(Command(resume=SCENARIOS[5]["resume_info"]), config)
    # this vendor's category is elevated -- routes on to human review next
    assert "__interrupt__" in final
    assert final["__interrupt__"][0].value["tier"] == "MEDIUM"


def test_scenario_8_audit_trail_is_fully_reconstructable(graph, config):
    result = graph.invoke({"application": SCENARIOS[8]["application"]}, config)
    assert result["status"] == "approved"

    history = list(graph.get_state_history(config))
    steps_seen = {
        entry["step"]
        for snapshot in history
        for entry in snapshot.values.get("audit_log", [])
    }

    expected_steps = {
        "intake",
        "business_verification",
        "financial_risk_scoring",
        "compliance_sanctions_screening",
        "insurance_validation",
        "risk_tiering",
        "auto_approve",
        "outcome_generation",
    }
    assert expected_steps.issubset(steps_seen)

    # every intermediate checkpoint should be individually inspectable,
    # not just the final one
    tiering_checkpoint = next(
        s for s in history
        if any(e["step"] == "risk_tiering" for e in s.values.get("audit_log", []))
    )
    assert tiering_checkpoint.values["tier"] == "LOW"
