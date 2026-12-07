"""Condition-scoped recovery: a warning clears only on its counter-condition.

A node can be Ready while still under memory pressure, so a later
NodeReadyTransition must not downgrade NodeMemoryPressure to normal.
"""

import pytest

from intelliaide.coe.pipeline import load_default_coe_config
from intelliaide.coe.step7_combine.combine_outputs import _classify_entity

CFG7 = {
    "hard_failure_reasons": [
        "NodeMemoryPressure",
        "NodeDiskPressure",
        "NodeNotReadyTransition",
        "ClusterOperatorDegraded",
    ],
    "happy_ending_positive_reasons": [
        "NodeReadyTransition",
        "NodeHasSufficientMemory",
        "NodeHasNoDiskPressure",
    ],
    "suppress_recovered_hard_failures": True,
}


def _chain(*steps):
    return {"chain": list(steps)}


def _step(reason, event_type="Normal"):
    return {
        "reason": reason,
        "event_type": event_type,
        "cluster_key": f"node|{reason}|{event_type}|tmpl",
    }


def test_ready_does_not_clear_active_memory_pressure():
    """MemoryPressure=True 09:00, Ready=True 10:00 -> still actionable."""
    data = _chain(
        _step("NodeMemoryPressure", "Warning"),
        _step("NodeReadyTransition"),
    )
    tier, reasons, suppressed = _classify_entity(data, CFG7)
    assert tier == "requires_attention"
    assert "NodeMemoryPressure" in reasons
    assert "NodeMemoryPressure" not in suppressed


def test_matching_counter_condition_clears_pressure():
    data = _chain(
        _step("NodeMemoryPressure", "Warning"),
        _step("NodeHasSufficientMemory"),
    )
    tier, _reasons, suppressed = _classify_entity(data, CFG7)
    assert tier == "normal"
    assert "NodeMemoryPressure" in suppressed


def test_wrong_counter_condition_does_not_clear_pressure():
    """NoDiskPressure must not clear a *memory* pressure warning."""
    data = _chain(
        _step("NodeMemoryPressure", "Warning"),
        _step("NodeHasNoDiskPressure"),
    )
    tier, reasons, _sup = _classify_entity(data, CFG7)
    assert tier == "requires_attention"
    assert "NodeMemoryPressure" in reasons


def test_ready_still_clears_not_ready():
    """Regression guard: ordinary Ready recovery keeps working."""
    data = _chain(
        _step("NodeNotReadyTransition", "Warning"),
        _step("NodeReadyTransition"),
    )
    tier, _reasons, suppressed = _classify_entity(data, CFG7)
    assert tier == "normal"
    assert "NodeNotReadyTransition" in suppressed


def test_pod_warnings_keep_generic_happy_ending():
    """Non-condition warnings are unaffected by the scoped rule."""
    data = _chain(_step("BackOff", "Warning"), _step("Started"))
    tier, _reasons, suppressed = _classify_entity(
        data,
        {
            "hard_failure_reasons": ["BackOff"],
            "happy_ending_positive_reasons": ["Started"],
            "suppress_recovered_hard_failures": True,
        },
    )
    assert tier == "normal"
    assert "BackOff" in suppressed


@pytest.mark.parametrize(
    "warning",
    [
        "NodeMemoryPressure",
        "NodeDiskPressure",
        "ClusterOperatorDegraded",
    ],
)
def test_condition_warnings_survive_unrelated_positive(warning):
    data = _chain(_step(warning, "Warning"), _step("NodeReadyTransition"))
    tier, reasons, _sup = _classify_entity(data, CFG7)
    assert tier == "requires_attention"
    assert warning in reasons


def test_config_can_disable_condition_scoping():
    """An empty map restores the old generic behaviour."""
    cfg7 = dict(CFG7, condition_recovery_reasons={})
    data = _chain(
        _step("NodeMemoryPressure", "Warning"),
        _step("NodeReadyTransition"),
    )
    tier, _reasons, _sup = _classify_entity(data, cfg7)
    assert tier == "normal"


def test_packaged_config_ships_the_recovery_map():
    cfg = load_default_coe_config()
    recovery = cfg["step7_combine"]["condition_recovery_reasons"]
    assert recovery["NodeMemoryPressure"] == ["NodeHasSufficientMemory"]
    assert "NodeReadyTransition" not in recovery["NodeMemoryPressure"]


def test_packaged_config_classifies_pressure_as_requires_attention():
    """End-to-end over the shipped rules, not a hand-built cfg."""
    cfg7 = load_default_coe_config()["step7_combine"]
    data = _chain(
        _step("NodeMemoryPressure", "Warning"),
        _step("NodeReadyTransition"),
    )
    tier, reasons, _sup = _classify_entity(data, cfg7)
    assert tier == "requires_attention"
    assert "NodeMemoryPressure" in reasons
