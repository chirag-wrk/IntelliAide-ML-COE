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
    POD_KIND,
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


def group_identity(
    cluster_id: str, owner: Optional[dict], entity_key: str, namespace: str = ""
) -> str:
    """Stable grouping identity shared by step 3 and step 7.

    ``namespace/kind/name`` is a *display* label: two Jobs named
    ``demo/batch`` from different runs share it while being different
    owners, so using it as the identity merged distinct workloads (and
    exported one group key for two cards). The identity therefore
    carries the owner UID -- and the cluster prefix, so identical names
    in two clusters stay apart.

    An owner without a UID cannot be told apart from a namesake, so the
    entity key is used instead: one group per entity, never a merge on
    unverifiable evidence.
    """
    if not owner or not owner.get("uid"):
        return entity_key
    label = _group_label(namespace, owner)
    identity = f"{label}#uid={owner.get('uid')}"
    return f"{cluster_id}|{identity}" if cluster_id else identity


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
        parsed = parse_entity_key(ek)
        # Only Pods resolve through the pod index. Without this guard a
        # Job named like a Pod ("demo/Job/old" vs "demo/Pod/old") was
        # looked up as that Pod and joined to its owner's group.
        if parsed is None or parsed.kind != POD_KIND:
            groups[ek].append(ek)
            continue
        pod_name = parsed.name
        involved = sample.get("involvedObject")
        namespace = (
            parsed.namespace
            or sample.get("namespace")
            or (involved.get("namespace", "") if isinstance(involved, dict) else "")
        )
        identity = ""
        if pod_name and ownership is not None:
            entry = resolve_pod(
                ownership,
                str(namespace or ""),
                str(pod_name),
                parsed.uid,
                parsed.cluster_id,
            )
            confidence = (entry or {}).get("ownership_confidence")
            if confidence in (OWNERSHIP_DIRECT, OWNERSHIP_EVENT_FALLBACK):
                identity = group_identity(
                    parsed.cluster_id,
                    entry.get("owner"),
                    ek,
                    str(namespace or ""),
                )
        groups[identity or ek].append(ek)

    return {k: sorted(v) for k, v in sorted(groups.items())}
