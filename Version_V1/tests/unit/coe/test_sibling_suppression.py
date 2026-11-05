"""Sibling pod suppression with namespace/kind entity keys."""

from intelliaide.coe.step7_combine.combine_outputs import _apply_sibling_suppression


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
