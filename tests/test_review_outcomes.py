"""Tests for human review outcomes: medium/high priority routing,
rejection with a real reason, and the request-more-info loop back
through pending that recomputes flags."""

from langgraph.types import Command

from scenarios.scenario_data import SCENARIOS


def test_scenario_2_medium_standard_priority(graph, config):
    result = graph.invoke({"application": SCENARIOS[2]["application"]}, config)
    payload = result["__interrupt__"][0].value
    assert payload["tier"] == "MEDIUM"
    assert payload["priority"] == "standard"

    final = graph.invoke(
        Command(resume={"action": "approve", "reason": "Signals reviewed, acceptable."}), config
    )
    assert final["status"] == "approved"


def test_scenario_3_high_urgent_priority_multiple_flags(graph, config):
    result = graph.invoke({"application": SCENARIOS[3]["application"]}, config)
    payload = result["__interrupt__"][0].value
    assert payload["tier"] == "HIGH"
    assert payload["priority"] == "urgent"
    assert len(payload["flags"]) >= 3


def test_scenario_6_rejection_carries_the_real_reviewer_reason(graph, config):
    scenario = SCENARIOS[6]
    result = graph.invoke({"application": scenario["application"]}, config)
    assert result["__interrupt__"][0].value["tier"] == "MEDIUM"

    final = graph.invoke(
        Command(resume={"action": "reject", "reason": scenario["review_reason"]}), config
    )
    assert final["status"] == "rejected"
    assert final["outcome"]["type"] == "rejection"
    assert final["outcome"]["reason"] == scenario["review_reason"]


def test_scenario_7_more_info_loops_back_and_recomputes_flags(graph, config):
    scenario = SCENARIOS[7]

    result = graph.invoke({"application": scenario["application"]}, config)
    flags_before = result["__interrupt__"][0].value["flags"]
    assert "insurance_below_category_minimum" in flags_before

    result = graph.invoke(
        Command(
            resume={
                "action": "more_info",
                "reason": scenario["review_reason"],
                "missing_fields": ["updated_insurance_certificate"],
            }
        ),
        config,
    )
    pending_payload = result["__interrupt__"][0].value
    assert pending_payload["reason"] == "awaiting_more_info"
    assert pending_payload["review_reason"] == scenario["review_reason"]

    result = graph.invoke(Command(resume=scenario["resume_info"]), config)
    flags_after = result["__interrupt__"][0].value["flags"]

    # the insurance flag genuinely cleared -- not stacked on top of the old list
    assert "insurance_below_category_minimum" not in flags_after
    assert flags_after != flags_before

    final = graph.invoke(
        Command(resume={"action": "approve", "reason": "Updated certificate satisfies requirement."}),
        config,
    )
    assert final["status"] == "approved"
