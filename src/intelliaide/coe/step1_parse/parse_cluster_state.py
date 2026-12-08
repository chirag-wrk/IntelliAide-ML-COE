"""
Step 1 -- Parse and Normalize Cluster State

Sibling of ``parse_normalize`` (which handles namespaced Event YAML).  This
module converts the *cluster-scoped status resources* fetched by Step 0
into the same normalised Event dict shape, so one pipeline serves both
inputs from Step 2 onward.

Why a conversion is needed: the four cluster-scoped files hold **status**
resources, not Events.  ``parse_normalize._is_event_object()`` rejects
them (verified: all four yield zero events).  Each timestamped state
transition is therefore re-expressed as a synthetic Event.

Sources and what each contributes:

  core/nodes/<node>.yaml
      status.conditions[Ready]            node restart / recovery marker
      status.conditions[*Pressure]        resource pressure
      spec.unschedulable                  cordon state

  config.openshift.io/clusterversions.yaml
      status.history[]                    version spans (start + end)
      status.conditions[Failing]          upgrade failure
      status.conditions[Upgradeable]      upgrade blocked

  config.openshift.io/clusteroperators.yaml
      status.conditions[Degraded]         operator fault
      status.conditions[Available]        operator down
      status.conditions[Progressing]      rollout in flight

  machineconfiguration.openshift.io/machineconfigpools/<pool>.yaml
      status.conditions[Updated]          rollout finished
      status.conditions[Updating]         rollout in flight
      status.conditions[Degraded]         rollout fault

Confidence labelling
--------------------
These files are a point-in-time snapshot, not a history.  Only
``clusterversions.yaml`` carries real history (``status.history[]``).
Everything else exposes a single ``lastTransitionTime`` per condition, so
a node restart inferred from ``Ready`` is the *latest* transition and may
post-date earlier restarts that left no trace.  Such events are tagged
``_synthetic_confidence = "approximate"``; directly observed transitions
are tagged ``"explicit"``.  Step 8 renders the two differently so a
derived marker is never mistaken for an observed one.

Version anchoring
-----------------
Upgrade reasons embed the version (``ClusterUpgradeStarted_4.19.18``).
Step 4's hybrid branch masks digit runs before template mining, which
would otherwise collapse every version into one template and merge
distinct upgrades.  ``cluster_key`` is ``entity|reason|type|template``, so
anchoring the version in the reason keeps the spans separate.

Input:  List[dict] -- raw resource documents from Step 0
Output: (events, uid_index, report)
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from intelliaide.coe.step0_cluster_state.loaders import resource_identity

# Node conditions whose "True" state indicates a resource problem.
# NetworkUnavailable is included but frequently absent -- it is only
# published by network plugins that implement it, so emission is
# conditional on the condition actually being present.
_NODE_PRESSURE_CONDITIONS = (
    "MemoryPressure",
    "DiskPressure",
    "PIDPressure",
    "NetworkUnavailable",
)

CONFIDENCE_EXPLICIT = "explicit"
CONFIDENCE_APPROXIMATE = "approximate"


def _conditions(status: dict) -> List[dict]:
    """Return the conditions list from a status block, or []."""
    conditions = status.get("conditions")
    if isinstance(conditions, list):
        return [c for c in conditions if isinstance(c, dict)]
    return []


def _rfc3339(value: Any) -> str:
    """Normalise a YAML timestamp to the RFC 3339 form step 2 parses.

    PyYAML resolves an *unquoted* ``2025-01-01T10:00:00Z`` to a
    ``datetime``, whose ``str()`` is ``"2025-01-01 10:00:00+00:00"`` —
    a format ``step2_features.timestamps.parse_ts_utc_naive`` rejects,
    leaving ``first_seen`` / ``last_seen`` empty downstream. Quoted
    timestamps arrive as ``str`` and already match.

    Both are emitted here as ``%Y-%m-%dT%H:%M:%SZ`` (UTC), so the parser
    accepts the value regardless of how the YAML was written.
    """
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        moment = value
        if moment.tzinfo is not None:
            moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
        if moment.microsecond:
            return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%dT00:00:00Z")
    return str(value)


def _condition_fields(condition: dict) -> Tuple[str, str, str, str, str]:
    """Return (type, status, lastTransitionTime, message, reason)."""
    return (
        str(condition.get("type") or ""),
        str(condition.get("status") or ""),
        _rfc3339(condition.get("lastTransitionTime")),
        str(condition.get("message") or ""),
        str(condition.get("reason") or ""),
    )


def _truncate(text: str, limit: int = 240) -> str:
    """Collapse whitespace and cap length for readable chain messages."""
    collapsed = " ".join(str(text).split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[:limit] + "..."


def _build_event(
    *,
    kind: str,
    name: str,
    uid: str,
    reason: str,
    event_type: str,
    message: str,
    timestamp: str,
    confidence: str,
    source_file: str,
    collection_id: str,
) -> dict:
    """Assemble one synthetic Event in core/v1 shape.

    The output satisfies ``parse_normalize._is_event_object()`` and carries
    the same provenance keys that ``run_with_report()`` stamps, so Step 2
    enrichment, dedup, and entity-key disambiguation behave identically for
    synthetic and collected events.

    ``involvedObject.namespace`` is always empty: these objects are
    cluster-scoped and have no namespace of their own.
    """
    return {
        "kind": "Event",
        "apiVersion": "v1",
        "reason": reason,
        "type": event_type,
        "message": message,
        "involvedObject": {
            "kind": kind,
            "name": name,
            "uid": uid,
            "namespace": "",
            "apiVersion": "",
        },
        "firstTimestamp": timestamp,
        "lastTimestamp": timestamp,
        "count": 1,
        "source": {"component": "cluster-state", "host": ""},
        "metadata": {
            "name": f"cluster-state-{reason}-{name}",
            "namespace": "",
            # Deterministic id: lets per_collection_event_uid dedup drop
            # repeats if the same archive is ingested twice.
            "uid": f"cluster-state:{kind}:{name}:{reason}:{timestamp}",
            "creationTimestamp": timestamp,
        },
        "_synthetic": True,
        "_synthetic_confidence": confidence,
        "_source_file": source_file,
        "_ingest_file": source_file,
        "_collection_id": collection_id,
    }


def _normalise_node(doc: dict, ident: dict, emit) -> None:
    """Emit events for one node's condition and scheduling state.

    Ready transitions are ``approximate``: the file records only the most
    recent transition, so an inferred restart is a lower bound on restart
    history rather than a complete record.

    Pressure conditions are emitted only when present and True.  Several
    of them (notably NetworkUnavailable) are published by some network
    plugins and omitted by others, so absence means "not reported", never
    "healthy" -- claiming the latter would be an unsupported inference.
    """
    status = doc.get("status") or {}
    name = ident["name"]
    ready_transition = ""

    for condition in _conditions(status):
        ctype, cstatus, transition, message, creason = _condition_fields(condition)
        if not transition:
            continue

        if ctype == "Ready":
            ready_transition = transition
            ready = cstatus == "True"
            emit(
                reason="NodeReadyTransition" if ready else "NodeNotReadyTransition",
                event_type="Normal" if ready else "Warning",
                message=_truncate(
                    f"Node {name} Ready={cstatus} ({creason or 'unknown'}): {message}"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_APPROXIMATE,
            )
        elif ctype in _NODE_PRESSURE_CONDITIONS and cstatus == "True":
            emit(
                reason=f"Node{ctype}",
                event_type="Warning",
                message=_truncate(f"Node {name} {ctype}=True: {message}"),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )

    spec = doc.get("spec") or {}
    if spec.get("unschedulable"):
        # The cordon flag carries no timestamp of its own; fall back to the
        # Ready transition, then object creation. Hence approximate.
        timestamp = ready_transition or _rfc3339(ident.get("creationTimestamp"))
        if timestamp:
            emit(
                reason="NodeCordoned",
                event_type="Warning",
                message=f"Node {name} is marked unschedulable",
                timestamp=timestamp,
                confidence=CONFIDENCE_APPROXIMATE,
            )


def _normalise_cluster_version(doc: dict, ident: dict, emit) -> None:
    """Emit upgrade spans and version-level health conditions.

    ``status.history[]`` is the one genuine history among these files:
    each entry yields a start and an end event so an upgrade renders as a
    span rather than a point.

    Reasons embed the version to survive Step 4's digit masking -- see the
    module docstring.
    """
    status = doc.get("status") or {}

    history = status.get("history")
    if isinstance(history, list):
        for entry in history:
            if not isinstance(entry, dict):
                continue
            version = str(entry.get("version") or "unknown")
            state = str(entry.get("state") or "")
            started = _rfc3339(entry.get("startedTime"))
            completed = _rfc3339(entry.get("completionTime"))

            if started:
                emit(
                    reason=f"ClusterUpgradeStarted_{version}",
                    event_type="Normal",
                    message=f"Cluster upgrade to {version} started",
                    timestamp=started,
                    confidence=CONFIDENCE_EXPLICIT,
                )
            if completed:
                done = state == "Completed"
                emit(
                    reason=(
                        f"ClusterUpgradeCompleted_{version}"
                        if done
                        else f"ClusterUpgradePartial_{version}"
                    ),
                    event_type="Normal" if done else "Warning",
                    message=(
                        f"Cluster upgrade to {version} finished with state "
                        f"{state or 'unknown'}"
                    ),
                    timestamp=completed,
                    confidence=CONFIDENCE_EXPLICIT,
                )

    for condition in _conditions(status):
        ctype, cstatus, transition, message, creason = _condition_fields(condition)
        if not transition:
            continue
        if ctype == "Failing" and cstatus == "True":
            emit(
                reason="ClusterVersionFailing",
                event_type="Warning",
                message=_truncate(
                    f"Cluster version failing ({creason or 'unknown'}): {message}"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )
        elif ctype == "Upgradeable" and cstatus == "False":
            emit(
                reason="ClusterNotUpgradeable",
                event_type="Warning",
                # Surface the condition's own reason (AdminAckRequired,
                # UpdateInProgress, ...) rather than assuming one.
                message=_truncate(
                    f"Cluster not upgradeable ({creason or 'unknown'}): {message}"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )


def _normalise_cluster_operator(doc: dict, ident: dict, emit) -> None:
    """Emit operator health transitions.

    Only off-nominal states are emitted (Degraded=True, Available=False,
    Progressing=True).  Emitting steady-state healthy operators would add
    one inert entity per operator to every run.

    TODO(deferred): operator-to-node correlation. A degraded operator is
    often downstream of a node restart or pool rollout, but modelling that
    edge needs archives that actually contain a degraded operator. When
    such data is available, add a typed edge in
    ``step3_entity/relationships.py`` (e.g. OperatorAffectedByNode) rather
    than inferring causality here.
    """
    status = doc.get("status") or {}
    name = ident["name"]

    for condition in _conditions(status):
        ctype, cstatus, transition, message, _creason = _condition_fields(condition)
        if not transition:
            continue

        if ctype == "Degraded" and cstatus == "True":
            reason, event_type = "ClusterOperatorDegraded", "Warning"
        elif ctype == "Available" and cstatus == "False":
            reason, event_type = "ClusterOperatorUnavailable", "Warning"
        elif ctype == "Progressing" and cstatus == "True":
            reason, event_type = "ClusterOperatorProgressing", "Normal"
        else:
            continue

        emit(
            reason=reason,
            event_type=event_type,
            message=_truncate(f"Operator {name} {ctype}={cstatus}: {message}"),
            timestamp=transition,
            confidence=CONFIDENCE_EXPLICIT,
        )


def _normalise_machine_config_pool(doc: dict, ident: dict, emit) -> None:
    """Emit pool rollout state, with machine counts for context."""
    status = doc.get("status") or {}
    name = ident["name"]

    machine_count = status.get("machineCount")
    updated_count = status.get("updatedMachineCount")
    ready_count = status.get("readyMachineCount")
    degraded_count = status.get("degradedMachineCount")
    configuration = status.get("configuration")
    config_name = ""
    if isinstance(configuration, dict):
        config_name = str(configuration.get("name") or "")

    degraded_condition_seen = False
    rollout_transition = ""
    for condition in _conditions(status):
        ctype, cstatus, transition, message, _creason = _condition_fields(condition)
        if not transition or cstatus != "True":
            continue

        if ctype in ("Updated", "Updating") and transition > rollout_transition:
            rollout_transition = transition

        if ctype == "Updated":
            emit(
                reason="MachineConfigPoolUpdated",
                event_type="Normal",
                message=_truncate(
                    f"Pool {name} updated: {updated_count}/{machine_count} "
                    f"machines on {config_name or 'current config'} "
                    f"({ready_count} ready)"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )
        elif ctype == "Updating":
            emit(
                reason="MachineConfigPoolUpdating",
                event_type="Normal",
                message=_truncate(
                    f"Pool {name} updating: {updated_count}/{machine_count} "
                    f"machines updated, {ready_count} ready. {message}"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )
        elif ctype == "Degraded":
            degraded_condition_seen = True
            emit(
                reason="MachineConfigPoolDegraded",
                event_type="Warning",
                message=_truncate(
                    f"Pool {name} degraded: {degraded_count} machine(s). {message}"
                ),
                timestamp=transition,
                confidence=CONFIDENCE_EXPLICIT,
            )

    # The counters are the authoritative "active operation" signal: a
    # snapshot can hold degraded machines while the Degraded condition is
    # absent or carries no transition time. Emit on the count alone then,
    # with the best timestamp available (rollout transition, else object
    # creation) and approximate confidence, since the timing is inferred.
    if degraded_count and not degraded_condition_seen:
        timestamp = rollout_transition or _rfc3339(ident.get("creationTimestamp"))
        if timestamp:
            emit(
                reason="MachineConfigPoolDegraded",
                event_type="Warning",
                message=_truncate(
                    f"Pool {name} degraded: {degraded_count} machine(s) "
                    f"degraded with no Degraded condition reported"
                ),
                timestamp=timestamp,
                confidence=CONFIDENCE_APPROXIMATE,
            )


_NORMALISERS = {
    "Node": _normalise_node,
    "ClusterVersion": _normalise_cluster_version,
    "ClusterOperator": _normalise_cluster_operator,
    "MachineConfigPool": _normalise_machine_config_pool,
}


def build_uid_index(documents: List[Dict[str, Any]]) -> Dict[Tuple[str, str], str]:
    """Map ``(kind, name) -> uid`` from every fetched resource document.

    Cluster-scoped events in the collected namespaces carry unreliable
    object UIDs: kubelet-emitted node events set ``involvedObject.uid`` to
    the node *name*, and version-operator events leave it empty. Both make
    Step 2 split one object across several entity keys.

    These files are the authoritative source for the real UID, so the
    index is built over all documents (not only those producing events)
    and handed to Step 2 to repair those references.
    """
    index: Dict[Tuple[str, str], str] = {}
    for entry in documents:
        kind = entry.get("resource_kind", "")
        ident = resource_identity(entry.get("doc") or {})
        name, uid = ident["name"], ident["uid"]
        if kind and name and uid:
            index[(kind, name)] = uid
    return index


def _make_emitter(events: List[dict], kind: str, ident: dict, entry: dict):
    """Build the ``emit`` callback handed to a resource normaliser.

    Captures per-document context so normalisers only supply the
    semantics (reason, type, message, timestamp, confidence).
    """
    source_file = entry.get("_source_file", "")
    collection_id = entry.get("_collection_id", "")

    def emit(
        *,
        reason: str,
        event_type: str,
        message: str,
        timestamp: str,
        confidence: str,
    ) -> None:
        # A condition with no transition time cannot be placed on a
        # timeline; dropping it beats inventing an ordering.
        if not timestamp:
            return
        events.append(
            _build_event(
                kind=kind,
                name=ident["name"],
                uid=ident["uid"],
                reason=reason,
                event_type=event_type,
                message=message,
                timestamp=timestamp,
                confidence=confidence,
                source_file=source_file,
                collection_id=collection_id,
            )
        )

    return emit


def run(
    documents: List[Dict[str, Any]],
    cfg: Optional[dict] = None,
) -> Tuple[List[dict], Dict[Tuple[str, str], str], Dict[str, Any]]:
    """Normalise fetched cluster-state documents into Event dicts.

    Args:
        documents: Raw resource documents from Step 0.
        cfg: Full pipeline config (reserved; no options consumed yet).

    Returns:
        (events, uid_index, report)
    """
    _ = cfg  # no tunables yet; signature kept aligned with other steps
    events: List[dict] = []
    skipped_kinds: Dict[str, int] = {}

    uid_index = build_uid_index(documents)

    for entry in documents:
        kind = entry.get("resource_kind", "")
        doc = entry.get("doc")
        if not isinstance(doc, dict):
            continue

        normaliser = _NORMALISERS.get(kind)
        if normaliser is None:
            skipped_kinds[kind] = skipped_kinds.get(kind, 0) + 1
            continue

        ident = resource_identity(doc)
        if not ident["name"]:
            continue

        normaliser(doc, ident, _make_emitter(events, kind, ident, entry))

    events.sort(key=lambda ev: ev.get("firstTimestamp", ""))

    by_kind: Dict[str, int] = {}
    by_confidence: Dict[str, int] = {}
    for event in events:
        event_kind = event["involvedObject"]["kind"]
        by_kind[event_kind] = by_kind.get(event_kind, 0) + 1
        conf = event["_synthetic_confidence"]
        by_confidence[conf] = by_confidence.get(conf, 0) + 1

    report = {
        "documents_in": len(documents),
        "events_out": len(events),
        "events_by_kind": dict(sorted(by_kind.items())),
        "events_by_confidence": dict(sorted(by_confidence.items())),
        "uid_index_size": len(uid_index),
        "skipped_kinds": dict(sorted(skipped_kinds.items())),
    }
    return events, uid_index, report
