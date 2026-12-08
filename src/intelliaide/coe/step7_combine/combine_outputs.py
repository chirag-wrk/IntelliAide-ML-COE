"""
Step 7 -- Combine Outputs

Assemble per-entity chains with timestamps into final output.
Clean internal fields, extract event_type from cluster_key,
categorise entities into severity tiers, and write JSON or CSV.

Severity tiers (based on K8s event type=Warning + reason):
  requires_attention — hard failures: FailedScheduling, Failed, BackOff,
                       FailedMount, FailedAttachVolume, FailedCreatePodSandBox,
                       FailedPreStopHook, FailedCreate, ErrorAddingResource,
                       ErrorUpdatingResource, Preempted, ErrImagePull,
                       ImagePullBackOff, FailedToRetrieveImagePullSecret,
                       ExceededQuota, ProvisioningFailed, FailedGetScale,
                       FailedComputeMetrics, StaticPodInstallerFailed
  investigate        — non-fatal warnings: Unhealthy, ProbeError, NodeNotReady,
                       NetworkNotReady, TaintManagerEviction, Rebooted,
                       ConnectivityOutageDetected, KubeAPIReadyz, etc.
  normal             — zero Warning-type events, OR chain ends with a positive
                       Normal step (happy ending) suppressing warnings

Kubernetes reports some hard failures with event type Normal: the kubelet
uses reason BackOff for both image-pull back-off (type Normal, message
"Back-off pulling image ...") and container-restart back-off (type
Warning, message "Back-off restarting failed container ...").
Classification therefore counts a step toward actionable warnings when
its event type is Warning OR its reason is a hard-failure reason, and
every exported step whose reason is a hard-failure reason carries
``hard_failure: True`` so consumers can render or count it as a failure
while ``event_type`` stays exactly as Kubernetes reported it.

Input:  Dict from step6 (entity_key → chain data), cfg
Output: dict with output path + summary stats
"""

import csv
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from intelliaide.coe.step7_combine.entity_keys import (
    is_pod_entity_key,
    namespace_from_entity_key,
    pod_name_from_entity_key,
)

# ── Severity classification ─────────────────────────────────────────────

DEFAULT_HARD_FAILURE_REASONS = (
    "Failed",
    "FailedScheduling",
    "BackOff",
    "FailedMount",
    "FailedAttachVolume",
    "FailedCreatePodSandBox",
    "FailedPreStopHook",
    "FailedCreate",
    "ErrorAddingResource",
    "ErrorUpdatingResource",
    "Preempted",
)

DEFAULT_LIFECYCLE_TERMINAL_REASONS = (
    "Killing",
    "TerminationStart",
    "Killed",
)

DEFAULT_WARNINGS_IGNORE_AFTER_TERMINAL = (
    "Unhealthy",
    "ProbeError",
)

DEFAULT_HAPPY_ENDING_POSITIVE_REASONS = (
    "Started",
    "Pulled",
    "Created",
    "Scheduled",
    "ConnectivityRestored",
    "Uncordon",
    "NodeDone",
    "NodeReady",
    "CertificateUpdated",
    "CSRApproval",
    "TerminationGracefulTerminationFinished",
    "FeatureGatesInitialized",
    "CreatedSCCRanges",
    "ConfigDriftMonitorStarted",
)

DEFAULT_SUPERSEDE_TERMINAL_REASONS = (
    "FailedScheduling",
    "FailedMount",
    "BackOff",
    "StaticPodInstallerFailed",
)

# Deployment pod: workload-replicasethash-podsuffix (e.g. apiserver-7666b9ddd7-s5q4d)
_DEPLOYMENT_POD_RE = re.compile(
    r"^(?P<workload>.+?)-(?P<revision>[a-f0-9]{8,10})-(?P<pod_id>[a-z0-9]{5})$"
)
# Installer pod: installer-<rev>[-retry-<n>]-<node>
_INSTALLER_POD_RE = re.compile(
    r"^installer-(?P<rev>\d+)(?:-retry-(?P<retry>\d+))?-(?P<node>.+)$"
)
_NS_FROM_ASSIGNED_RE = re.compile(r"assigned ([^/]+)/")
_NS_FROM_CLAIM_RE = re.compile(r'claim "([^/]+)/')

HARD_FAILURE_REASONS = frozenset(DEFAULT_HARD_FAILURE_REASONS)

# Internal pipeline keys that should not appear in final output
_ENTITY_INTERNAL_KEYS = frozenset(
    {
        "typicality_score",
        "greedy_canonical",
        "alignment",
        "coverage_score",
        "canonical_chain",
    }
)

_STEP_INTERNAL_KEYS = frozenset(
    {
        "cluster_key",
    }
)

# Cluster-state upgrade reasons embed the version so template mining keeps
# distinct upgrades apart (e.g. ClusterUpgradeCompleted_4.19.18). Severity
# rules are configured on the unversioned stem, so strip the suffix before
# matching. Only a version-looking tail is removed, leaving ordinary
# underscored reasons untouched.
_VERSIONED_REASON_RE = re.compile(r"^(?P<stem>[A-Za-z]+)_(?P<version>\d[\w.+-]*)$")


def _reason_variants(reason: str) -> Tuple[str, ...]:
    """Return the reason plus its unversioned stem, when one exists."""
    if not reason:
        return ()
    match = _VERSIONED_REASON_RE.match(reason)
    if match:
        return (reason, match.group("stem"))
    return (reason,)


def _reason_in(reason: str, rule_set) -> bool:
    """True when a reason (or its unversioned stem) is in a rule set."""
    return any(variant in rule_set for variant in _reason_variants(reason))


def _extract_event_type(cluster_key: str) -> str:
    """Extract K8s event type (Warning/Normal) from a cluster_key.

    cluster_key format: ``entity|reason|type|template``
    Merged keys use ``+`` separator: ``key1+key2``

    Returns 'Warning' if any sub-key contains Warning, else 'Normal'.
    """
    for sub_key in cluster_key.split("+"):
        segments = sub_key.split("|")
        if len(segments) >= 3 and segments[2] == "Warning":
            return "Warning"
    return "Normal"


def _clean_step(step: dict, hard_failure: frozenset) -> dict:
    """Clean a single chain step: strip cluster_key, add event_type.

    ``event_type`` keeps the Kubernetes-reported type verbatim (only the
    internal cluster_key encoding is decoded).  Steps whose reason is a
    hard-failure reason additionally carry ``hard_failure: True`` so
    consumers can show them as failures even when the type is Normal
    (e.g. image-pull BackOff); the key is omitted otherwise.
    """
    cluster_key = step.get("cluster_key", "")
    cleaned = {k: v for k, v in step.items() if k not in _STEP_INTERNAL_KEYS}
    if cluster_key:
        cleaned["event_type"] = _extract_event_type(cluster_key)
    elif "event_type" not in cleaned:
        cleaned["event_type"] = "Normal"
    if _reason_in(cleaned.get("reason", ""), hard_failure):
        cleaned["hard_failure"] = True
    return cleaned


def _clean_entity(data: dict, hard_failure: frozenset) -> dict:
    """Clean entity-level output: strip internal metrics, clean chain steps."""
    if not isinstance(data, dict) or "chain" not in data:
        return data

    cleaned = {
        k: v for k, v in data.items() if k not in _ENTITY_INTERNAL_KEYS and k != "chain"
    }
    cleaned["chain"] = [_clean_step(s, hard_failure) for s in data["chain"]]
    return cleaned


# Warnings that describe a *specific* condition still being true in the
# snapshot. A generic positive step does not clear these: a node can be
# Ready while memory pressure persists. Each entry maps a warning reason
# to the only reasons that count as its recovery.
#
# Without this, a Node with MemoryPressure=True at 09:00 and Ready=True at
# 10:00 was classified "normal", because the later Ready transition looked
# like a happy ending for the pressure warning.
DEFAULT_CONDITION_RECOVERY_REASONS = {
    "NodeMemoryPressure": ("NodeHasSufficientMemory",),
    "NodeDiskPressure": ("NodeHasNoDiskPressure",),
    "NodePIDPressure": ("NodeHasSufficientPID",),
    "NodeNetworkUnavailable": ("NodeNetworkAvailable", "ConnectivityRestored"),
    "NodeCordoned": ("Uncordon",),
    "ClusterOperatorDegraded": ("ClusterOperatorNotDegraded",),
    "ClusterOperatorUnavailable": ("ClusterOperatorAvailable",),
    "ClusterVersionFailing": ("ClusterVersionNotFailing",),
    "MachineConfigPoolDegraded": ("MachineConfigPoolUpdated",),
}


def _condition_recovery_rules(cfg7: dict) -> dict:
    """Build the warning -> recovery-reasons map (config overridable)."""
    configured = cfg7.get("condition_recovery_reasons")
    source = (
        configured if configured is not None else DEFAULT_CONDITION_RECOVERY_REASONS
    )
    return {
        warning: frozenset((recoveries,) if isinstance(recoveries, str) else recoveries)
        for warning, recoveries in dict(source).items()
    }


def _severity_rules(cfg7: dict) -> dict:
    """Load severity rule sets from config (with defaults)."""
    hard = cfg7.get("hard_failure_reasons")
    terminal = cfg7.get("lifecycle_terminal_reasons")
    ignore_after = cfg7.get("warnings_ignore_after_terminal")
    exclude = cfg7.get("investigate_exclude_reasons")
    happy = cfg7.get("happy_ending_positive_reasons")

    return {
        "hard_failure": frozenset(
            hard if hard is not None else DEFAULT_HARD_FAILURE_REASONS
        ),
        "lifecycle_terminal": frozenset(
            terminal if terminal is not None else DEFAULT_LIFECYCLE_TERMINAL_REASONS
        ),
        "ignore_after_terminal": frozenset(
            ignore_after
            if ignore_after is not None
            else DEFAULT_WARNINGS_IGNORE_AFTER_TERMINAL
        ),
        "investigate_exclude": frozenset(exclude or ()),
        "happy_ending_reasons": frozenset(
            happy if happy is not None else DEFAULT_HAPPY_ENDING_POSITIVE_REASONS
        ),
        "condition_recovery": _condition_recovery_rules(cfg7),
    }


def _recovery_reasons_for(reason: str, rules: dict) -> Optional[frozenset]:
    """Return the reasons that clear *reason*, or None if any positive does.

    A return of ``None`` means "not condition-scoped": the generic
    happy-ending set applies, which is the behaviour for ordinary Pod
    warnings such as BackOff.
    """
    recovery = rules.get("condition_recovery") or {}
    for variant in _reason_variants(reason):
        if variant in recovery:
            return recovery[variant]
    return None


def _step_event_type(step: dict) -> str:
    """Return Warning or Normal for a chain step."""
    event_type = step.get("event_type", "")
    if not event_type:
        event_type = _extract_event_type(step.get("cluster_key", ""))
    return event_type


def _counts_as_warning(step: dict, rules: dict) -> bool:
    """True when a chain step counts toward actionable warnings.

    Warning-type steps always count.  So do steps whose reason is a
    hard-failure reason, whatever the type: Kubernetes reports some hard
    failures with type Normal (the kubelet emits image-pull BackOff as
    Normal, container-restart BackOff as Warning), so the reason must be
    allowed to speak for itself.
    """
    if _step_event_type(step) == "Warning":
        return True
    return _reason_in(step.get("reason", ""), rules["hard_failure"])


def _warning_recovered_before_next(
    chain: List[dict],
    warn_index: int,
    rules: dict,
) -> bool:
    """True if a recovery step appears before the next Warning.

    For a condition-scoped warning (node pressure, operator degraded, …)
    only its matching counter-condition counts: the snapshot still
    reports the condition as true, so an unrelated positive step such as
    NodeReadyTransition must not clear it.
    """
    warn_reason = chain[warn_index].get("reason", "")
    specific = _recovery_reasons_for(warn_reason, rules)
    accepted = specific if specific is not None else rules["happy_ending_reasons"]

    for j in range(warn_index + 1, len(chain)):
        if _counts_as_warning(chain[j], rules):
            return False
        if _reason_in(chain[j].get("reason", ""), accepted):
            return True
    return False


def _collect_actionable_warnings(
    chain: List[dict],
    rules: dict,
    suppress_recovered_hard: bool = False,
) -> Tuple[List[str], List[str]]:
    """Return (actionable_warning_reasons, suppressed_warning_reasons).

    Walks the chain step-by-step.  A warning candidate — a Warning-type
    step or a hard-failure reason (any type) — is suppressed when:
      * its reason is in ``investigate_exclude``, or
      * the nearest preceding *non-suppressed* step is a lifecycle-terminal
        reason (e.g. Killing) and this warning is in
        ``ignore_after_terminal`` (teardown probe noise), or
      * a happy-ending Normal step appears before the next warning
        candidate (per-warning recovery).  Hard-failure recovery requires
        ``suppress_recovered_hard`` to be True.

    The "nearest non-suppressed" look-back handles consecutive warnings
    after a terminal step, e.g. Killing → ProbeError(W) → Unhealthy(W)
    suppresses both ProbeError and Unhealthy.
    """
    actionable: List[str] = []
    suppressed: List[str] = []
    suppressed_indices: set = set()

    for i, step in enumerate(chain):
        if not _counts_as_warning(step, rules):
            continue

        reason = step.get("reason", "")
        if _reason_in(reason, rules["investigate_exclude"]):
            suppressed.append(reason)
            suppressed_indices.add(i)
            continue

        prev_reason = ""
        for j in range(i - 1, -1, -1):
            if j not in suppressed_indices:
                prev_reason = chain[j].get("reason", "")
                break

        if _reason_in(prev_reason, rules["lifecycle_terminal"]) and _reason_in(
            reason, rules["ignore_after_terminal"]
        ):
            suppressed.append(reason)
            suppressed_indices.add(i)
            continue

        if _warning_recovered_before_next(chain, i, rules):
            is_hard = _reason_in(reason, rules["hard_failure"])
            if not is_hard or suppress_recovered_hard:
                suppressed.append(reason)
                suppressed_indices.add(i)
                continue

        actionable.append(reason)

    return actionable, suppressed


def _unrecovered_condition_warnings(chain: List[dict], rules: dict) -> List[str]:
    """Condition-scoped warnings in *chain* with no matching recovery after them.

    These describe state the snapshot still reports as true, so they block
    a whole-entity downgrade no matter how the chain ends.
    """
    unrecovered: List[str] = []
    for i, step in enumerate(chain):
        if _step_event_type(step) != "Warning":
            continue
        reason = step.get("reason", "")
        accepted = _recovery_reasons_for(reason, rules)
        if accepted is None:
            continue
        if not any(
            _reason_in(later.get("reason", ""), accepted) for later in chain[i + 1 :]
        ):
            unrecovered.append(reason)
    return unrecovered


def _has_happy_ending(chain: List[dict], rules: dict) -> bool:
    """Check if chain ends with a positive Normal outcome after warnings.

    Returns True if the chain's last step is a Normal-type event whose
    reason is in the happy_ending_positive_reasons set.

    A chain still holding an unrecovered condition-scoped warning never
    counts as a happy ending: a node that is Ready but still under memory
    pressure has not recovered, it is only partly healthy.
    """
    if not chain:
        return False
    if _unrecovered_condition_warnings(chain, rules):
        return False
    last_step = chain[-1]
    last_event_type = last_step.get("event_type", "")
    if not last_event_type:
        last_event_type = _extract_event_type(last_step.get("cluster_key", ""))
    if last_event_type == "Warning":
        return False
    return _reason_in(last_step.get("reason", ""), rules["happy_ending_reasons"])


def _classify_entity(data: dict, cfg7: dict) -> Tuple[str, List[str], List[str]]:
    """Classify an entity into a severity tier.

    Returns:
        (tier, actionable_warning_reasons, suppressed_warning_reasons)
        tier is one of 'requires_attention', 'investigate', 'normal'.
    """
    rules = _severity_rules(cfg7)
    chain = data.get("chain", [])
    suppress_recovered_hard = cfg7.get("suppress_recovered_hard_failures", False)
    warning_reasons, suppressed = _collect_actionable_warnings(
        chain, rules, suppress_recovered_hard
    )

    if not warning_reasons:
        return "normal", [], suppressed

    if any(_reason_in(r, rules["hard_failure"]) for r in warning_reasons):
        suppress_recovered = cfg7.get("suppress_recovered_hard_failures", False)
        if suppress_recovered and _has_happy_ending(chain, rules):
            return "normal", [], suppressed + warning_reasons
        return "requires_attention", warning_reasons, suppressed

    if _has_happy_ending(chain, rules):
        return "normal", [], suppressed + warning_reasons

    return "investigate", warning_reasons, suppressed


# ── Sibling / rollout supersession ────────────────────────────────────────


def _parse_timestamp(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _namespace_from_chain(chain: List[dict]) -> Optional[str]:
    for step in chain:
        msg = step.get("sample_message", "")
        m = _NS_FROM_ASSIGNED_RE.search(msg)
        if m:
            return m.group(1)
        m = _NS_FROM_CLAIM_RE.search(msg)
        if m:
            return m.group(1)
    return None


def build_entity_namespace_map(events: List[dict]) -> Dict[str, str]:
    """Build entity_key → namespace from parsed/enriched pipeline events."""
    ns_map: Dict[str, str] = {}
    for event in events:
        ek = event.get("entity_key")
        if not ek:
            continue
        ns = event.get("namespace")
        if not ns:
            obj = event.get("involvedObject") or {}
            ns = obj.get("namespace", "")
        if ns:
            ns_map[ek] = ns
    return ns_map


def _build_pod_namespace_map(
    buckets: Dict[str, Dict[str, Any]],
    entity_namespaces: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """Map Pod entity keys to namespace using events, chain messages, peers."""
    ns_map: Dict[str, str] = dict(entity_namespaces or {})
    revision_peers: Dict[Tuple[str, str], List[str]] = {}

    for tier_data in buckets.values():
        for ek, ent in tier_data.items():
            if not is_pod_entity_key(ek):
                continue
            pod = pod_name_from_entity_key(ek)
            if not pod:
                continue
            parsed = _DEPLOYMENT_POD_RE.match(pod)
            if parsed:
                key = (parsed.group("workload"), parsed.group("revision"))
                revision_peers.setdefault(key, []).append(ek)
            chain_ns = _namespace_from_chain(ent.get("chain", []))
            if chain_ns:
                ns_map[ek] = chain_ns

    for (_workload, _revision), peers in revision_peers.items():
        known = [ek for ek in peers if ek in ns_map]
        if not known:
            continue
        ns = ns_map[known[0]]
        for ek in peers:
            ns_map.setdefault(ek, ns)

    return ns_map


def _chain_reached_started(chain: List[dict]) -> bool:
    return any(step.get("reason") == "Started" for step in chain)


def _step_timestamp(step: dict) -> Optional[datetime]:
    return _parse_timestamp(step.get("last_seen") or step.get("first_seen", ""))


def _started_timestamp(chain: List[dict]) -> Optional[datetime]:
    for step in chain:
        if step.get("reason") == "Started":
            ts = _step_timestamp(step)
            if ts:
                return ts
    return None


def _last_terminal_warning_timestamp(
    chain: List[dict],
    terminal_reasons: frozenset,
) -> Optional[datetime]:
    """Latest timestamp of a terminal-reason step, whatever its event type.

    Terminal reasons (supersede_terminal_reasons) are failure reasons, and
    Kubernetes reports some of them with type Normal (image-pull BackOff),
    so eligibility is decided on the reason alone.
    """
    last_ts: Optional[datetime] = None
    for step in chain:
        if step.get("reason", "") not in terminal_reasons:
            continue
        ts = _step_timestamp(step)
        if ts and (last_ts is None or ts > last_ts):
            last_ts = ts
    return last_ts


def _chain_has_reason(chain: List[dict], reason: str) -> bool:
    return any(step.get("reason") == reason for step in chain)


def _parse_deployment_pod(pod_name: str) -> Optional[dict]:
    m = _DEPLOYMENT_POD_RE.match(pod_name)
    if not m:
        return None
    return {
        "workload": m.group("workload"),
        "revision": m.group("revision"),
        "pod_id": m.group("pod_id"),
    }


def _parse_installer_pod(pod_name: str) -> Optional[dict]:
    m = _INSTALLER_POD_RE.match(pod_name)
    if not m:
        return None
    return {
        "revision": int(m.group("rev")),
        "retry": int(m.group("retry") or 0),
        "node": m.group("node"),
    }


def _installer_sort_key(parsed: dict) -> Tuple[int, int]:
    return (parsed["revision"], parsed["retry"])


def _find_superseding_sibling(
    ek: str,
    ent: dict,
    peers: List[Tuple[str, dict]],
    terminal_reasons: frozenset,
    require_same_revision: bool,
) -> Optional[str]:
    """Return entity key of a healthy sibling that supersedes this pod."""
    chain = ent.get("chain", [])
    if _chain_reached_started(chain):
        return None

    warning_reasons = set(ent.get("warning_reasons") or [])
    if not warning_reasons & terminal_reasons:
        return None

    pod_name = pod_name_from_entity_key(ek)
    if not pod_name:
        return None
    parsed = _parse_deployment_pod(pod_name)
    if not parsed:
        return None

    failure_ts = _last_terminal_warning_timestamp(chain, terminal_reasons)
    candidates: List[Tuple[datetime, str]] = []

    for peer_ek, peer_ent in peers:
        if peer_ek == ek:
            continue
        if peer_ent.get("severity") != "normal":
            continue
        peer_chain = peer_ent.get("chain", [])
        if not _chain_reached_started(peer_chain):
            continue

        peer_parsed = _parse_deployment_pod(pod_name_from_entity_key(peer_ek) or "")
        if not peer_parsed:
            continue
        if peer_parsed["workload"] != parsed["workload"]:
            continue
        if require_same_revision and peer_parsed["revision"] != parsed["revision"]:
            continue

        started_ts = _started_timestamp(peer_chain)
        if not started_ts:
            continue
        if failure_ts and started_ts < failure_ts:
            continue
        candidates.append((started_ts, peer_ek))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _find_superseding_installer(
    ek: str,
    ent: dict,
    peers: List[Tuple[str, dict]],
) -> Optional[str]:
    """Return a later-revision installer on the same node that completed."""
    pod_name = pod_name_from_entity_key(ek)
    if not pod_name:
        return None
    parsed = _parse_installer_pod(pod_name)
    if not parsed:
        return None

    warning_reasons = set(ent.get("warning_reasons") or [])
    if "StaticPodInstallerFailed" not in warning_reasons:
        return None

    my_key = _installer_sort_key(parsed)
    candidates: List[Tuple[Tuple[int, int], str]] = []

    for peer_ek, peer_ent in peers:
        if peer_ek == ek:
            continue
        if peer_ent.get("severity") != "normal":
            continue
        peer_parsed = _parse_installer_pod(pod_name_from_entity_key(peer_ek) or "")
        if not peer_parsed:
            continue
        peer_key = _installer_sort_key(peer_parsed)
        if peer_key <= my_key:
            continue
        peer_chain = peer_ent.get("chain", [])
        if not _chain_has_reason(peer_chain, "StaticPodInstallerCompleted"):
            continue
        candidates.append((peer_key, peer_ek))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _apply_sibling_suppression(
    buckets: Dict[str, Dict[str, Any]],
    cfg7: dict,
    entity_namespaces: Optional[Dict[str, str]] = None,
) -> int:
    """Downgrade rollout/installer noise from requires_attention → normal.

    Returns the number of entities superseded.
    """
    terminal = cfg7.get("supersede_terminal_reasons")
    terminal_reasons = frozenset(
        terminal if terminal is not None else DEFAULT_SUPERSEDE_TERMINAL_REASONS
    )
    ns_map = _build_pod_namespace_map(buckets, entity_namespaces)

    deployment_groups: Dict[str, List[Tuple[str, dict]]] = {}
    installer_groups: Dict[str, List[Tuple[str, dict]]] = {}

    for tier_name, tier_data in buckets.items():
        for ek, ent in tier_data.items():
            if not is_pod_entity_key(ek):
                continue
            pod = pod_name_from_entity_key(ek)
            if not pod:
                continue
            ns = namespace_from_entity_key(ek, ns_map)
            dep = _parse_deployment_pod(pod)
            if dep and ns:
                group_key = f"{ns}/{dep['workload']}"
                deployment_groups.setdefault(group_key, []).append((ek, ent))
                continue
            inst = _parse_installer_pod(pod)
            if inst and ns:
                group_key = f"{ns}/{inst['node']}"
                installer_groups.setdefault(group_key, []).append((ek, ent))

    superseded_count = 0
    to_move: List[Tuple[str, str, dict]] = []

    for _group, peers in deployment_groups.items():
        for ek, ent in peers:
            if ent.get("severity") != "requires_attention":
                continue
            warning_reasons = set(ent.get("warning_reasons") or [])
            require_same_revision = "FailedMount" in warning_reasons
            superseder = _find_superseding_sibling(
                ek, ent, peers, terminal_reasons, require_same_revision
            )
            if not superseder:
                continue
            updated = dict(ent)
            updated["severity"] = "normal"
            updated["superseded_by"] = superseder
            prior = list(updated.get("suppressed_warning_reasons") or [])
            updated["suppressed_warning_reasons"] = sorted(set(prior) | warning_reasons)
            updated.pop("warning_reasons", None)
            to_move.append((ek, superseder, updated))

    for _group, peers in installer_groups.items():
        for ek, ent in peers:
            if ent.get("severity") != "requires_attention":
                continue
            superseder = _find_superseding_installer(ek, ent, peers)
            if not superseder:
                continue
            updated = dict(ent)
            updated["severity"] = "normal"
            updated["superseded_by"] = superseder
            prior = list(updated.get("suppressed_warning_reasons") or [])
            updated["suppressed_warning_reasons"] = sorted(
                set(prior) | set(ent.get("warning_reasons") or [])
            )
            updated.pop("warning_reasons", None)
            to_move.append((ek, superseder, updated))

    for ek, _superseder, updated in to_move:
        buckets["requires_attention"].pop(ek, None)
        buckets["normal"][ek] = updated
        superseded_count += 1

    return superseded_count


def categorise_chains(
    chains: dict,
    cfg: dict,
) -> dict:
    """Clean and categorise all entity chains into severity tiers.

    Config keys (under ``step7_combine``):
        include_investigate (bool): Include 'investigate' tier in output.
            Default True.
        include_normal (bool): Include 'normal' tier in output.
            Default False.
        suppress_recovered_hard_failures (bool): If True, hard-failure
            entities whose chain ends with a happy ending are downgraded
            from requires_attention → normal.  Default False.
        hard_failure_reasons (list): Reasons -> requires_attention.
        lifecycle_terminal_reasons (list): Prior step reasons (e.g. Killing).
        warnings_ignore_after_terminal (list): Warning reasons to drop when
            immediately after a lifecycle_terminal step (teardown probe noise).
        investigate_exclude_reasons (list): Warnings never used for tiering.
        happy_ending_positive_reasons (list): Normal-type ending reasons that
            downgrade an investigate/requires_attention entity to normal.
        suppress_superseded_siblings (bool): If True, downgrade requires_attention
            pods superseded by a healthy sibling (rollout/installer revision).
        supersede_terminal_reasons (list): Terminal warning reasons eligible for
            sibling supersession (default: FailedScheduling, FailedMount, BackOff,
            StaticPodInstallerFailed).

    Every exported chain step whose reason is in ``hard_failure_reasons``
    carries ``hard_failure: True``; ``event_type`` keeps the type reported
    by Kubernetes (some hard failures, e.g. image-pull BackOff, arrive as
    Normal).

    Returns:
        {
          "metadata": { ... },
          "requires_attention": { entity_key: {...}, ... },
          "investigate": { ... },       # if included
          "normal": { ... },            # if included
        }
    """
    cfg7 = cfg.get("step7_combine", {})
    entity_namespaces = cfg.get("entity_namespaces") or cfg7.get("entity_namespaces")
    include_investigate = cfg7.get("include_investigate", True)
    include_normal = cfg7.get("include_normal", False)
    suppress_recovered = cfg7.get("suppress_recovered_hard_failures", False)
    suppress_siblings = cfg7.get("suppress_superseded_siblings", False)
    severity_rules = _severity_rules(cfg7)

    buckets: Dict[str, Dict[str, Any]] = {
        "requires_attention": {},
        "investigate": {},
        "normal": {},
    }
    tier_warning_reasons: Dict[str, Dict[str, List[str]]] = {
        "requires_attention": {},
        "investigate": {},
        "normal": {},
    }

    for ek, data in chains.items():
        cleaned = _clean_entity(data, severity_rules["hard_failure"])
        tier, warning_reasons, suppressed = _classify_entity(cleaned, cfg7)
        cleaned["severity"] = tier
        if warning_reasons:
            cleaned["warning_reasons"] = sorted(set(warning_reasons))
        if suppressed:
            cleaned["suppressed_warning_reasons"] = sorted(set(suppressed))
        buckets[tier][ek] = cleaned
        tier_warning_reasons[tier][ek] = warning_reasons

    superseded_count = 0
    if suppress_siblings:
        superseded_count = _apply_sibling_suppression(buckets, cfg7, entity_namespaces)

    total_steps = 0
    for tier_data in buckets.values():
        for ent_data in tier_data.values():
            total_steps += len(ent_data.get("chain", []))

    metadata = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_entities": len(chains),
        "total_chain_steps": total_steps,
        "requires_attention_count": len(buckets["requires_attention"]),
        "investigate_count": len(buckets["investigate"]),
        "normal_count": len(buckets["normal"]),
        "superseded_siblings_count": superseded_count,
        "config": {
            "include_investigate": include_investigate,
            "include_normal": include_normal,
            "suppress_recovered_hard_failures": suppress_recovered,
            "suppress_superseded_siblings": suppress_siblings,
            "severity_rules": {
                "hard_failure_reasons": sorted(severity_rules["hard_failure"]),
                "lifecycle_terminal_reasons": sorted(
                    severity_rules["lifecycle_terminal"]
                ),
                "warnings_ignore_after_terminal": sorted(
                    severity_rules["ignore_after_terminal"]
                ),
                "investigate_exclude_reasons": sorted(
                    severity_rules["investigate_exclude"]
                ),
                "happy_ending_positive_reasons": sorted(
                    severity_rules["happy_ending_reasons"]
                ),
                "supersede_terminal_reasons": sorted(
                    frozenset(
                        cfg7.get("supersede_terminal_reasons")
                        or DEFAULT_SUPERSEDE_TERMINAL_REASONS
                    )
                ),
            },
        },
    }

    result: Dict[str, Any] = {"metadata": metadata}
    result["requires_attention"] = buckets["requires_attention"]
    if include_investigate:
        result["investigate"] = buckets["investigate"]
    if include_normal:
        result["normal"] = buckets["normal"]

    return result


# ── CSV flattening ───────────────────────────────────────────────────────


def _flatten_for_csv(categorised: dict) -> List[dict]:
    """Flatten categorised chain data into flat rows for CSV export."""
    rows = []
    for tier in ("requires_attention", "investigate", "normal"):
        tier_data = categorised.get(tier, {})
        for ek, data in tier_data.items():
            chain_steps = data.get("chain", [])
            for i, step in enumerate(chain_steps):
                rows.append(
                    {
                        "severity": tier,
                        "entity_key": ek,
                        "step_index": i,
                        "reason": step.get("reason", ""),
                        "event_type": step.get("event_type", ""),
                        "hard_failure": step.get("hard_failure", False),
                        "first_seen": step.get("first_seen", ""),
                        "last_seen": step.get("last_seen", ""),
                        "total_count": step.get("total_count", 0),
                        "sample_message": step.get("sample_message", ""),
                    }
                )
    return rows


# ── Public entry point ───────────────────────────────────────────────────


def run(chains: dict, cfg: dict) -> dict:
    """Clean, categorise, and write final output to disk.

    Args:
        chains: Entity-keyed chain data from step6.
        cfg: Full pipeline config.

    Returns:
        dict with output_path, format, entity_count, total_steps,
        and per-tier counts.
    """
    output_dir = cfg.get("pipeline", {}).get("output_dir", "output/")
    fmt = cfg.get("step7_combine", {}).get("format", "json")
    os.makedirs(output_dir, exist_ok=True)

    categorised = categorise_chains(chains, cfg)
    meta = categorised["metadata"]

    if fmt == "csv":
        out_path = os.path.join(output_dir, "chronology_chains.csv")
        rows = _flatten_for_csv(categorised)
        if rows:
            fieldnames = list(rows[0].keys())
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        else:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write("")
    else:
        out_path = os.path.join(output_dir, "chronology_chains.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(categorised, f, indent=2, default=str)

    return {
        "output_path": out_path,
        "format": fmt,
        "entity_count": meta["total_entities"],
        "total_steps": meta["total_chain_steps"],
        "requires_attention": meta["requires_attention_count"],
        "investigate": meta["investigate_count"],
        "normal": meta["normal_count"],
    }
