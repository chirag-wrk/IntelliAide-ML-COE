"""Sibling pod suppression and node/cluster level severity rules."""

from intelliaide.coe.step7_combine.combine_outputs import (
    _apply_sibling_suppression,
    _classify_entity,
    _reason_variants,
)


def _deployment_pod_name(workload: str, revision: str, pod_id: str = "s5q4d") -> str:
    return f"{workload}-{revision}-{pod_id}"


def test_sibling_suppression_with_namespace_pod_keys():
    old_ek = f"demo/Pod/{_deployment_pod_name('web', '7666b9ddd7', 'abcde')}#uid=old"
    new_ek = f"demo/Pod/{_deployment_pod_name('web', '7666b9ddd7', 'vwxyz')}#uid=new"

    buckets = {
        "requires_attention": {
            old_ek: {
                "severity": "requires_attention",
                "warning_reasons": ["FailedScheduling"],
                "chain": [
                    {
                        "reason": "FailedScheduling",
                        "first_seen": "2026-01-01T10:00:00",
                        "last_seen": "2026-01-01T10:00:00",
                    },
                ],
            },
        },
        "normal": {
            new_ek: {
                "severity": "normal",
                "chain": [
                    {
                        "reason": "Scheduled",
                        "first_seen": "2026-01-01T09:00:00",
                        "last_seen": "2026-01-01T09:00:00",
                    },
                    {
                        "reason": "Started",
                        "first_seen": "2026-01-01T10:05:00",
                        "last_seen": "2026-01-01T10:05:00",
                    },
                ],
            },
        },
        "investigate": {},
    }

    cfg7 = {
        "suppress_superseded_siblings": True,
        "supersede_terminal_reasons": ["FailedScheduling"],
    }
    entity_ns = {old_ek: "demo", new_ek: "demo"}

    count = _apply_sibling_suppression(buckets, cfg7, entity_ns)
    assert count >= 1
    assert old_ek not in buckets["requires_attention"]
    assert old_ek in buckets["normal"]
    assert buckets["normal"][old_ek].get("superseded_by") == new_ek


# ── Node and cluster level severity ─────────────────────────────────────
#
# Cluster-state upgrade reasons embed the version (ClusterUpgradeCompleted_4.19.18)
# so template mining keeps distinct upgrades apart; severity rules are
# configured on the unversioned stem.


def _chain(*steps):
    """Wrap step dicts in an entity-like dict with a chain list."""
    return {"chain": list(steps)}


def _step(reason, event_type="Normal"):
    """Build a minimal chain step with cluster_key encoding."""
    return {
        "reason": reason,
        "event_type": event_type,
        "cluster_key": f"ent|{reason}|{event_type}|tmpl",
    }


def test_versioned_reason_exposes_stem():
    assert _reason_variants("ClusterUpgradeCompleted_4.19.18") == (
        "ClusterUpgradeCompleted_4.19.18",
        "ClusterUpgradeCompleted",
    )


def test_plain_reason_has_no_stem():
    assert _reason_variants("BackOff") == ("BackOff",)


def test_underscored_non_version_reason_is_left_alone():
    assert _reason_variants("Some_Reason") == ("Some_Reason",)


def test_degraded_operator_requires_attention():
    data = _chain(_step("ClusterOperatorDegraded", "Warning"))
    tier, reasons, _sup = _classify_entity(
        data, {"hard_failure_reasons": ["ClusterOperatorDegraded"]}
    )
    assert tier == "requires_attention"
    assert "ClusterOperatorDegraded" in reasons


def test_partial_upgrade_matches_on_stem():
    """Config lists the stem; the reason carries a version suffix."""
    data = _chain(_step("ClusterUpgradePartial_4.19.18", "Warning"))
    tier, _reasons, _sup = _classify_entity(
        data, {"hard_failure_reasons": ["ClusterUpgradePartial"]}
    )
    assert tier == "requires_attention"


def test_completed_upgrade_is_a_happy_ending():
    data = _chain(
        _step("ClusterUpgradePartial_4.19.18", "Warning"),
        _step("ClusterUpgradeCompleted_4.20.3"),
    )
    tier, _reasons, _sup = _classify_entity(
        data,
        {
            "hard_failure_reasons": ["ClusterUpgradePartial"],
            "happy_ending_positive_reasons": ["ClusterUpgradeCompleted"],
            "suppress_recovered_hard_failures": True,
        },
    )
    assert tier == "normal"


def test_restart_suppresses_following_unreachable_warning():
    """Warnings right after a restart are teardown noise."""
    data = _chain(
        _step("Reboot"),
        _step("NodeNotReadyTransition", "Warning"),
    )
    tier, _reasons, suppressed = _classify_entity(
        data,
        {
            "lifecycle_terminal_reasons": ["Reboot"],
            "warnings_ignore_after_terminal": ["NodeNotReadyTransition"],
            "hard_failure_reasons": ["NodeNotReadyTransition"],
        },
    )
    assert tier == "normal"
    assert "NodeNotReadyTransition" in suppressed


def test_disk_pressure_requires_attention():
    data = _chain(_step("NodeDiskPressure", "Warning"))
    tier, _reasons, _sup = _classify_entity(
        data, {"hard_failure_reasons": ["NodeDiskPressure"]}
    )
    assert tier == "requires_attention"


def test_healthy_node_chain_is_normal():
    data = _chain(_step("NodeReadyTransition"))
    tier, reasons, _sup = _classify_entity(data, {})
    assert tier == "normal"
    assert reasons == []

