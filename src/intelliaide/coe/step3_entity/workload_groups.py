"""Group pod entity keys into workload continuity keys.

Grouping is by *verified owner* (see ``step3_entity.ownership``): pods that
resolve to the same Deployment / StatefulSet / DaemonSet / Job / ReplicaSet
UID share one group, so three failing revisions of one workload collapse
into one card. Pods with unknown ownership -- and any non-pod entity --
stay in their own group and are never merged on a name-pattern guess: a
name like ``collect-profiles-29533800-d6lkg`` is a CronJob-spawned pod
whose numeric segment is a schedule timestamp, not a ReplicaSet hash, and
name-based grouping demonstrably produced false groups on real archives.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Dict, List, Optional

from intelliaide.coe.entity_keys import parse_entity_key
from intelliaide.coe.step3_entity.ownership import (
    OWNERSHIP_DIRECT,
    OWNERSHIP_EVENT_FALLBACK,
    resolve_pod,
)

# Retained for callers that want the legacy name-derived key (strips
# ``-kf-N`` / ``-N`` suffixes). It is NOT used for grouping any more.
_DEFAULT_PATTERNS = [
    re.compile(r"-kf-\d+$"),
    re.compile(r"-\d+$"),
]


def workload_key_for_entity(entity_key: str, display_name: str, cfg: dict) -> str:
    """Derive the legacy name-pattern key for one entity (not grouping)."""
    name = display_name.split("/", 1)[-1] if "/" in display_name else entity_key
    patterns_cfg = cfg.get("step3_entity", {}).get("workload_name_patterns", [])
    patterns: List[re.Pattern[str]] = []
    for pat in patterns_cfg:
        patterns.append(re.compile(str(pat)))
    if not patterns:
        patterns = _DEFAULT_PATTERNS

    for pattern in patterns:
        m = pattern.search(name)
        if m:
            return pattern.sub("", name)
    return name


def _group_label(namespace: str, owner: Optional[dict]) -> str:
    if not owner:
        return ""
    ns = owner.get("namespace") or namespace
    return f"{ns}/{owner.get('kind')}/{owner.get('name')}"


def build_workload_groups(
    buckets: Dict[str, List[dict]],
    cfg: dict,
    ownership: Optional[dict] = None,
) -> Dict[str, List[str]]:
    """Map group key -> sorted entity_keys, grouped by verified owner.

    Pods with a ``direct`` / ``event_fallback`` owner share that owner's
    group key (namespace/kind/name of the resolved workload). Everything
    else -- unknown-ownership pods, non-pod entities -- maps to itself, so
    no two entities are ever grouped without verified evidence.
    """
    _ = cfg
    groups: Dict[str, List[str]] = defaultdict(list)
    for ek, evs in buckets.items():
        if not evs:
            continue
        sample = evs[0]
        display = sample.get("display_name") or ek
        pod_name = display.split("/", 1)[-1] if "/" in display else ""
        involved = sample.get("involvedObject")
        namespace = sample.get("namespace") or (
            involved.get("namespace", "") if isinstance(involved, dict) else ""
        )
        label = ""
        if pod_name and ownership is not None:
            parsed = parse_entity_key(ek)
            entry = resolve_pod(
                ownership,
                str(namespace or ""),
                str(pod_name),
                parsed.uid if parsed else "",
            )
            confidence = (entry or {}).get("ownership_confidence")
            if confidence in (OWNERSHIP_DIRECT, OWNERSHIP_EVENT_FALLBACK):
                label = _group_label(str(namespace or ""), entry.get("owner"))
        groups[label or ek].append(ek)

    return {k: sorted(v) for k, v in sorted(groups.items())}
