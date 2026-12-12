"""Tests for the compiled graph's core routing behavior."""

from langgraph.types import Command

from scenarios.scenario_data import SCENARIOS


def test_scenario_1_auto_approves_with_no_interrupt(graph, config):
    result = graph.invoke({"application": SCENARIOS[1]["application"]}, config)
    assert "__interrupt__" not in result
    assert result["status"] == "approved"
    assert result["tier"] == "LOW"
    assert result["outcome"]["type"] == "approval"


def test_scenario_4_sanctions_gate_forces_review(graph, config):
    result = graph.invoke({"application": SCENARIOS[4]["application"]}, config)
    assert "__interrupt__" in result

    payload = result["__interrupt__"][0].value
    assert payload["priority"] == "critical"
    assert "SANCTIONS_SCREENING_MATCH" in payload["flags"]

    final = graph.invoke(
        Command(resume={"action": "approve", "reason": "Manual review cleared the false positive."}),
        config,
    )
    assert final["status"] == "approved"
