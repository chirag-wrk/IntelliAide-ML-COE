"""Verified Pod ownership for grouping and supersession decisions.

Resolution tiers (the refined ownership process):

``direct``
    The Pod's ``ownerReferences`` establish Pod → ReplicaSet → Deployment
    (or Pod → DaemonSet / StatefulSet / Job) through UIDs recorded in the
    fetched resource snapshots (``core/pods.yaml``, ``apps/replicasets.yaml``).

``event_fallback``
    Pod YAML is missing.  The ReplicaSet's ``SuccessfulCreate`` event from
    ``core/events.yaml`` names the pod; the Deployment UID is then resolved
    through ``apps/replicasets.yaml``.  The fallback requires an exact
    Pod-name match within the same cluster and namespace, consistent
    timestamps, and unambiguous ownership -- the creation event contains
    the Pod name but does not establish the Pod's own UID.

``unknown``
    Neither source provides reliable evidence.  Callers must retain any
    failure classification: grouping falls back to one group per pod and
    supersession does not fire.

The index is plain-dict shaped so it round-trips through ``cfg`` and JSON
reports without custom serialisation::

    {
      "pods": {"(namespace, name)": {pod snapshot + owner + confidence}},
      "workloads": {"(kind, namespace, name)": {workload snapshot}},
      "report": {counts per confidence},
    }
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

OWNERSHIP_DIRECT = "direct"
OWNERSHIP_EVENT_FALLBACK = "event_fallback"
OWNERSHIP_UNKNOWN = "unknown"

POD_KIND = "Pod"

# Workload kinds that can own pods and carry replica semantics.
_REPLICA_WORKLOAD_KINDS = frozenset(
    {"Deployment", "ReplicaSet", "StatefulSet", "DaemonSet", "Job"}
)
# Controllers that emit "SuccessfulCreate" naming a created pod.
_POD_CREATING_OWNER_KINDS = frozenset(
    {"ReplicaSet", "DaemonSet", "StatefulSet", "Job"}
)
_POD_CREATING_REASONS = frozenset({"SuccessfulCreate"})
_CREATED_POD_RE = re.compile(
    r"[Cc]reated pod:?\s*[\"']?(?P<pod>\S+?)[\"']?(?:\s|$|\.)"
)

# SuccessfulCreate and the pod's own first event must be within this many
# seconds for the event fallback to count as "consistent timestamps".
_FALLBACK_TIMESTAMP_TOLERANCE_SECONDS = 3600

_POD_TERMINAL_PHASES = frozenset({"Succeeded", "Failed"})


def _meta(doc: dict) -> dict:
    meta = doc.get("metadata")
    return meta if isinstance(meta, dict) else {}


def _status(doc: dict) -> dict:
    status = doc.get("status")
    return status if isinstance(status, dict) else {}


def _spec(doc: dict) -> dict:
    spec = doc.get("spec")
    return spec if isinstance(spec, dict) else {}


def _int_or_none(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _ts(value: Any) -> Optional[datetime]:
    """Parse an RFC 3339-ish timestamp to a naive UTC datetime, or None."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(
            tzinfo=None
        )
    except (TypeError, ValueError):
        return None


def _ref(owner_ref: dict) -> Optional[dict]:
    """Normalise one ownerReference into {kind, name, uid, namespace}."""
    if not isinstance(owner_ref, dict):
        return None
    kind = str(owner_ref.get("kind") or "")
    name = str(owner_ref.get("name") or "")
    if not kind or not name:
        return None
    return {
        "kind": kind,
        "name": name,
        "uid": str(owner_ref.get("uid") or ""),
        "namespace": str(owner_ref.get("namespace") or ""),
    }


def _controller_ref(owner_refs: Any) -> Optional[dict]:
    """Pick the controlling ownerReference (controller=True, else first)."""
    if not isinstance(owner_refs, list):
        return None
    refs = [r for r in owner_refs if isinstance(r, dict)]
    for ref in refs:
        if ref.get("controller"):
            picked = _ref(ref)
            if picked:
                return picked
    for ref in refs:
        picked = _ref(ref)
        if picked:
            return picked
    return None


# Owner kinds that live in a namespace and therefore inherit the namespace
# of the resource that references them. ownerReferences never carry a
# namespace of their own: without inheritance the resolved owner keeps an
# empty namespace, the workload lookup -- keyed by (kind, namespace, name)
# -- misses, and a verified replacement pod can never clear a failure.
_NAMESPACED_OWNER_KINDS = _REPLICA_WORKLOAD_KINDS | {"CronJob"}


def _scoped_owner(ref: Optional[dict], namespace: str) -> Optional[dict]:
    """Return *ref* with *namespace* inherited for namespaced owner kinds.

    Replica workload kinds and CronJob are namespaced, so an owner
    reference recorded by a namespaced resource belongs to the same
    namespace as that resource. Cluster-scoped owners (Node for static
    pods, ...) keep their own scope: their namespace stays empty.
    """
    if not ref:
        return None
    if ref.get("kind") not in _NAMESPACED_OWNER_KINDS:
        return ref
    return {**ref, "namespace": ref.get("namespace") or namespace}


def owner_group_key(owner: dict) -> Tuple[str, str, str, str]:
    """Stable grouping key for a resolved owner.

    UID wins when present (two pods of one Deployment share its UID);
    namespace/kind/name disambiguate when the UID is unknown.
    """
    return (
        str(owner.get("namespace") or ""),
        str(owner.get("kind") or ""),
        str(owner.get("uid") or ""),
        str(owner.get("name") or ""),
    )


def _pod_entry(doc: dict, entry: dict) -> Optional[dict]:
    meta = _meta(doc)
    name = str(meta.get("name") or "")
    if not name:
        return None
    status = _status(doc)
    ready: Optional[bool] = None
    for condition in status.get("conditions") or []:
        if isinstance(condition, dict) and condition.get("type") == "Ready":
            ready = str(condition.get("status") or "") == "True"
            break
    deletion = meta.get("deletionTimestamp")
    namespace = (
        str(meta.get("namespace") or "") or str(entry.get("_namespace") or "")
    )
    return {
        "namespace": namespace,
        "name": name,
        "uid": str(meta.get("uid") or ""),
        "phase": str(status.get("phase") or ""),
        "deletion_timestamp": str(deletion) if deletion else "",
        "ready": ready,
        "node_name": str(_spec(doc).get("nodeName") or ""),
        "owner_references": [
            r for r in (meta.get("ownerReferences") or []) if isinstance(r, dict)
        ],
        "owner": None,
        "ownership_confidence": OWNERSHIP_UNKNOWN,
        "ownership_evidence": "",
    }


def _workload_entry(kind: str, doc: dict, entry: dict) -> Optional[dict]:
    meta = _meta(doc)
    name = str(meta.get("name") or "")
    if not name:
        return None
    spec = _spec(doc)
    status = _status(doc)
    namespace = (
        str(meta.get("namespace") or "") or str(entry.get("_namespace") or "")
    )
    workload: Dict[str, Any] = {
        "kind": kind,
        "namespace": namespace,
        "name": name,
        "uid": str(meta.get("uid") or ""),
        "owner": _scoped_owner(
            _controller_ref(meta.get("ownerReferences")), namespace
        ),
        "spec_replicas": _int_or_none(spec.get("replicas")),
    }
    if kind in ("Deployment", "ReplicaSet", "StatefulSet"):
        workload["replicas"] = _int_or_none(status.get("replicas"))
        workload["available_replicas"] = _int_or_none(
            status.get("availableReplicas")
        )
        workload["ready_replicas"] = _int_or_none(status.get("readyReplicas"))
    elif kind == "DaemonSet":
        workload["desired_scheduled"] = _int_or_none(
            status.get("desiredNumberScheduled")
        )
        workload["number_ready"] = _int_or_none(status.get("numberReady"))
        workload["number_available"] = _int_or_none(
            status.get("numberAvailable")
        )
    elif kind == "Job":
        workload["succeeded"] = _int_or_none(status.get("succeeded"))
        workload["failed"] = _int_or_none(status.get("failed"))
        completion = status.get("completionTime")
        workload["completion_time"] = str(completion) if completion else ""
        # Completion evidence for workload_fully_available: the requested
        # completions and the terminal conditions. A bare success count
        # proves nothing -- one of three completions is an incomplete Job.
        workload["completions"] = _int_or_none(spec.get("completions"))
        workload["conditions"] = [
            {"type": str(c.get("type") or ""), "status": str(c.get("status") or "")}
            for c in (status.get("conditions") or [])
            if isinstance(c, dict)
        ]
    # CronJob creates Jobs, not pods; kept for ownership chains only.
    return workload


def _resolve_direct_ownership(pods: dict, workloads: dict) -> None:
    """Fill owner/confidence for every pod covered by a resource snapshot."""
    for pod in pods.values():
        controller = _scoped_owner(
            _controller_ref(pod.get("owner_references")), pod["namespace"]
        )
        if controller is None:
            continue
        ns = pod["namespace"]
        ckind = controller["kind"]

        if ckind == "ReplicaSet":
            rs = workloads.get(("ReplicaSet", ns, controller["name"]))
            if (
                rs
                and controller["uid"]
                and rs["uid"]
                and rs["uid"] != controller["uid"]
            ):
                # ownerReference UID disagrees with the fetched ReplicaSet:
                # do not trust the name match.
                continue
            if rs:
                deployment = rs.get("owner")
                if deployment and deployment.get("kind") == "Deployment":
                    pod["owner"] = deployment
                    pod["ownership_confidence"] = OWNERSHIP_DIRECT
                    pod["ownership_evidence"] = (
                        f"ownerReferences uid={controller['uid'] or '<empty>'} "
                        f"-> ReplicaSet {controller['name']} -> "
                        f"Deployment {deployment['name']}"
                    )
                    continue
            pod["owner"] = controller
            pod["ownership_confidence"] = OWNERSHIP_DIRECT
            pod["ownership_evidence"] = (
                f"ownerReferences uid={controller['uid'] or '<empty>'} "
                f"-> ReplicaSet {controller['name']}"
            )
            continue

        if ckind in _REPLICA_WORKLOAD_KINDS:
            workload = workloads.get((ckind, ns, controller["name"]))
            if (
                workload
                and controller["uid"]
                and workload["uid"]
                and workload["uid"] != controller["uid"]
            ):
                continue
            pod["owner"] = controller
            pod["ownership_confidence"] = OWNERSHIP_DIRECT
            pod["ownership_evidence"] = (
                f"ownerReferences uid={controller['uid'] or '<empty>'} "
                f"-> {ckind} {controller['name']}"
            )
            continue

        # Non-workload owners (Node for static pods, ConfigMap, ...) are
        # still direct ownership evidence; replica checks never apply.
        pod["owner"] = controller
        pod["ownership_confidence"] = OWNERSHIP_DIRECT
        pod["ownership_evidence"] = (
            f"ownerReferences uid={controller['uid'] or '<empty>'} "
            f"-> {ckind} {controller['name']}"
        )


def _creation_event_candidates(
    events: List[dict],
) -> Dict[Tuple[str, str], List[dict]]:
    """Map (namespace, pod name) -> SuccessfulCreate candidates."""
    candidates: Dict[Tuple[str, str], List[dict]] = defaultdict(list)
    for event in events:
        if not isinstance(event, dict):
            continue
        if str(event.get("reason") or "") not in _POD_CREATING_REASONS:
            continue
        io = event.get("involvedObject") or {}
        if not isinstance(io, dict):
            continue
        owner_kind = str(io.get("kind") or "")
        if owner_kind not in _POD_CREATING_OWNER_KINDS:
            continue
        owner_name = str(io.get("name") or "")
        namespace = str(io.get("namespace") or "") or str(
            event.get("namespace") or ""
        )
        if not owner_name or not namespace:
            continue
        match = _CREATED_POD_RE.search(str(event.get("message") or ""))
        if not match:
            continue
        candidates[(namespace, match.group("pod"))].append(
            {
                "owner_kind": owner_kind,
                "owner_name": owner_name,
                "owner_uid": str(io.get("uid") or ""),
                "timestamp": _ts(
                    event.get("lastTimestamp") or event.get("firstTimestamp")
                ),
                "collection_id": str(event.get("_collection_id") or ""),
            }
        )
    return candidates


def _pod_first_event_ts(
    events: List[dict], namespace: str, pod_name: str
) -> Optional[datetime]:
    earliest: Optional[datetime] = None
    for event in events:
        if not isinstance(event, dict):
            continue
        io = event.get("involvedObject") or {}
        if not isinstance(io, dict) or str(io.get("kind") or "") != POD_KIND:
            continue
        if str(io.get("name") or "") != pod_name:
            continue
        ev_ns = str(io.get("namespace") or "") or str(
            event.get("namespace") or ""
        )
        if namespace and ev_ns and ev_ns != namespace:
            continue
        ts = _ts(event.get("firstTimestamp") or event.get("lastTimestamp"))
        if ts and (earliest is None or ts < earliest):
            earliest = ts
    return earliest


def _resolve_event_fallback(
    pods: dict,
    workloads: dict,
    events: List[dict],
    doc_collection_ids: frozenset,
) -> int:
    """Resolve ownership for pods whose YAML is missing.

    Requirements (all must hold): exact Pod-name match in the same
    namespace and cluster, consistent timestamps between the creation
    event and the pod's own first event, and unambiguous ownership (all
    matching creation events point at one workload).
    """
    resolved = 0
    candidates = _creation_event_candidates(events)

    for (namespace, pod_name), matches in candidates.items():
        if (namespace, pod_name) in pods:
            entry = pods[(namespace, pod_name)]
            if entry.get("ownership_confidence") != OWNERSHIP_UNKNOWN:
                continue  # direct ownership already established
        else:
            entry = {
                "namespace": namespace,
                "name": pod_name,
                "uid": "",
                "phase": "",
                "deletion_timestamp": "",
                "ready": None,
                "node_name": "",
                "owner_references": [],
                "owner": None,
                "ownership_confidence": OWNERSHIP_UNKNOWN,
                "ownership_evidence": "",
            }
            pods[(namespace, pod_name)] = entry

        # Same cluster: the creation event and the resource snapshots must
        # come from the same collection when both carry an id.
        if doc_collection_ids:
            compatible = [
                m
                for m in matches
                if not m["collection_id"]
                or m["collection_id"] in doc_collection_ids
            ]
            if not compatible:
                continue
            matches = compatible

        # Consistent timestamps and unambiguous identity: only candidates
        # inside the tolerance window count, every surviving candidate
        # must point at one owner identity, and the earliest is selected.
        # Checking "any candidate is consistent" and then taking
        # ``stamped[0]`` made the resolved owner depend on event order: a
        # stale out-of-window event could win purely by being first.
        pod_first = _pod_first_event_ts(events, namespace, pod_name)
        if pod_first is None:
            continue
        valid = [
            m
            for m in matches
            if m["timestamp"] is not None
            and abs((m["timestamp"] - pod_first).total_seconds())
            <= _FALLBACK_TIMESTAMP_TOLERANCE_SECONDS
        ]
        if not valid:
            continue
        identities = {
            (m["owner_kind"], m["owner_name"], m["owner_uid"]) for m in valid
        }
        if len(identities) != 1:
            entry["ownership_evidence"] = (
                f"ambiguous SuccessfulCreate matches: {sorted(identities)}"
            )
            continue
        match = min(valid, key=lambda m: m["timestamp"])
        owner_kind, owner_name = match["owner_kind"], match["owner_name"]
        if owner_kind == "ReplicaSet":
            rs = workloads.get(("ReplicaSet", namespace, owner_name))
            if rs is None or (
                match["owner_uid"]
                and rs["uid"]
                and rs["uid"] != match["owner_uid"]
            ):
                continue
            deployment = rs.get("owner") if rs else None
            if deployment and deployment.get("kind") == "Deployment":
                owner = dict(deployment)
                evidence = (
                    f"SuccessfulCreate by ReplicaSet {owner_name} "
                    f"(timestamp consistent within "
                    f"{_FALLBACK_TIMESTAMP_TOLERANCE_SECONDS}s) -> "
                    f"Deployment {owner['name']} "
                    f"uid={owner.get('uid') or '<empty>'}"
                )
            else:
                owner = {
                    "kind": "ReplicaSet",
                    "name": owner_name,
                    "uid": match["owner_uid"],
                    "namespace": namespace,
                }
                evidence = (
                    f"SuccessfulCreate by ReplicaSet {owner_name}; "
                    f"Deployment not resolvable through apps/replicasets.yaml"
                )
        else:
            workload = workloads.get((owner_kind, namespace, owner_name))
            if workload is None or (
                match["owner_uid"]
                and workload["uid"]
                and workload["uid"] != match["owner_uid"]
            ):
                continue
            owner = {
                "kind": owner_kind,
                "name": owner_name,
                "uid": match["owner_uid"],
                "namespace": namespace,
            }
            evidence = (
                f"SuccessfulCreate by {owner_kind} {owner_name} "
                f"(timestamp consistent within "
                f"{_FALLBACK_TIMESTAMP_TOLERANCE_SECONDS}s)"
            )

        entry["owner"] = owner
        entry["ownership_confidence"] = OWNERSHIP_EVENT_FALLBACK
        entry["ownership_evidence"] = evidence
        resolved += 1
    return resolved


def build_ownership_index(
    documents: List[Dict[str, Any]],
    events: Optional[List[Dict[str, Any]]] = None,
    cfg: Optional[dict] = None,
) -> dict:
    """Build the verified ownership index from fetched documents + events.

    Args:
        documents: Resource documents from Step 0 (pods, workloads and
            cluster-scoped kinds alike; unrelated kinds are ignored).
        events: Normalised events from Step 1 (used by the SuccessfulCreate
            fallback when Pod YAML is missing).
        cfg: Pipeline config (reserved).

    Returns:
        The index dict described in the module docstring.
    """
    _ = cfg
    events = list(events or [])
    pods: Dict[Tuple[str, str], dict] = {}
    workloads: Dict[Tuple[str, str, str], dict] = {}
    collection_ids = set()

    for entry in documents:
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("resource_kind") or "")
        doc = entry.get("doc")
        if not isinstance(doc, dict):
            continue
        if entry.get("_collection_id"):
            collection_ids.add(str(entry["_collection_id"]))
        if kind == POD_KIND:
            pod = _pod_entry(doc, entry)
            if pod:
                pods[(pod["namespace"], pod["name"])] = pod
        elif kind in _REPLICA_WORKLOAD_KINDS or kind == "CronJob":
            workload = _workload_entry(kind, doc, entry)
            if workload:
                key = (kind, workload["namespace"], workload["name"])
                workloads[key] = workload

    _resolve_direct_ownership(pods, workloads)
    fallback_resolved = _resolve_event_fallback(
        pods, workloads, events, frozenset(collection_ids)
    )

    direct = sum(
        1
        for p in pods.values()
        if p.get("ownership_confidence") == OWNERSHIP_DIRECT
    )
    fallback = sum(
        1
        for p in pods.values()
        if p.get("ownership_confidence") == OWNERSHIP_EVENT_FALLBACK
    )
    report = {
        "pods_indexed": len(pods),
        "workloads_indexed": len(workloads),
        "ownership_direct": direct,
        "ownership_event_fallback": fallback_resolved,
        "ownership_unknown": len(pods) - direct - fallback,
    }
    return {
        "pods": dict(pods),
        "workloads": workloads,
        "report": report,
    }


def resolve_pod(
    index: Optional[dict],
    namespace: str,
    pod_name: str,
    uid: str = "",
) -> Optional[dict]:
    """Look up one pod entry; unique match required when namespace is empty.

    *uid* is the Pod UID from the chronology entity key, when it carries
    one. A snapshot entry with a *different* UID is a different pod object
    reusing the name -- a historical chain must never borrow that entry's
    owner, readiness or termination evidence, so None is returned. An
    empty *uid* (``#novuid`` keys) or an entry without a UID keeps the
    previous fallback behaviour.
    """
    if not isinstance(index, dict) or not pod_name:
        return None
    pods = index.get("pods") or {}
    if namespace:
        entry = pods.get((namespace, pod_name))
    else:
        matches = [p for (_ns, name), p in pods.items() if name == pod_name]
        entry = matches[0] if len(matches) == 1 else None
    if entry is None:
        return None
    if uid and entry.get("uid") and uid != entry["uid"]:
        return None
    return entry


def lookup_workload(
    index: Optional[dict], kind: str, namespace: str, name: str
) -> Optional[dict]:
    if not isinstance(index, dict):
        return None
    return (index.get("workloads") or {}).get((kind, namespace, name))


def workload_fully_available(workload: Optional[dict]) -> Optional[bool]:
    """True/False when replica availability is verifiable, else None.

    None means "cannot be verified" -- callers must treat that as *not*
    superseded, never as available.
    """
    if not isinstance(workload, dict):
        return None
    kind = workload.get("kind")
    spec_replicas = workload.get("spec_replicas")

    if kind == "Deployment":
        available = workload.get("available_replicas")
        if spec_replicas is None or available is None:
            return None
        return available >= spec_replicas
    if kind == "StatefulSet":
        ready = workload.get("ready_replicas")
        if spec_replicas is None or ready is None:
            return None
        return ready >= spec_replicas
    if kind == "ReplicaSet":
        ready = workload.get("ready_replicas")
        replicas = workload.get("replicas")
        if ready is None or replicas is None:
            return None
        return ready >= replicas and (
            spec_replicas is None or ready >= spec_replicas
        )
    if kind == "DaemonSet":
        desired = workload.get("desired_scheduled")
        ready = workload.get("number_ready")
        if desired is None or ready is None:
            return None
        return ready >= desired
    if kind == "Job":
        # Completion needs evidence: the Job's own terminal condition or
        # completionTime. A positive success count alone proves nothing
        # (one of three completions is an incomplete Job), and a
        # work-queue Job without spec.completions stays unverified (None),
        # which callers must treat as *not* superseded.
        flags = {
            c.get("type")
            for c in workload.get("conditions") or []
            if isinstance(c, dict) and str(c.get("status")) == "True"
        }
        if "Failed" in flags:
            return False
        if "Complete" in flags or workload.get("completion_time"):
            return True
        target = workload.get("completions")
        done = workload.get("succeeded")
        if target is not None and (done or 0) < target:
            return False
        return None
    return None


def pod_terminated(pod_entry: Optional[dict], chain_terminal: bool) -> bool:
    """True when the pod is demonstrably deleted or terminated.

    ``chain_terminal`` is supplied by the caller (a lifecycle-terminal step
    such as Killing in the pod's own chain). Snapshot evidence --
    deletionTimestamp or a terminal phase -- also qualifies.
    """
    if isinstance(pod_entry, dict):
        if pod_entry.get("deletion_timestamp"):
            return True
        if pod_entry.get("phase") in _POD_TERMINAL_PHASES:
            return True
    return bool(chain_terminal)




