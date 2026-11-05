"""
Step 2 -- Feature Engineering

For each event dict from Step 1, add:
  - entity_key:    stable object identity (namespace/kind/name#uid=...)
  - display_name:  Kind/name for UI
  - object_ref:    normalized involvedObject struct
  - text / masked_text / log_count / duration_sec / timestamps metadata
"""

import re
from collections import defaultdict
from typing import List, Dict, Any

from intelliaide.coe.step2_features.timestamps import enrich_timestamp_fields, parse_ts_utc_naive
from intelliaide.coe.step2_features.masking import mask_with_registry

# Masking patterns (fallback if masking module missing - use inline)
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_IP_RE = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"
)
_NUMERIC_ID_RE = re.compile(
    r"\b[0-9a-fA-F]{6,}\b"
)


def _build_object_ref(event: dict) -> dict:
    io = event.get("involvedObject") or {}
    if not isinstance(io, dict):
        io = {}
    ns = (
        event.get("namespace")
        or io.get("namespace")
        or ""
    )
    return {
        "namespace": ns,
        "apiVersion": io.get("apiVersion", ""),
        "kind": io.get("kind", "") or "Unknown",
        "name": io.get("name", "") or "unknown",
        "uid": io.get("uid", "") or "",
    }


def _build_display_name(object_ref: dict) -> str:
    return f"{object_ref['kind']}/{object_ref['name']}"


def _base_entity_key(object_ref: dict) -> str:
    ns = object_ref.get("namespace") or "default"
    kind = object_ref.get("kind") or "Unknown"
    name = object_ref.get("name") or "unknown"
    uid = object_ref.get("uid") or ""
    if uid:
        return f"{ns}/{kind}/{name}#uid={uid}"
    return f"{ns}/{kind}/{name}#novuid"


def _apply_cluster_prefix(entity_key: str, cfg: dict) -> str:
    cluster_id = cfg.get("pipeline", {}).get("cluster_id", "")
    if cluster_id:
        return f"{cluster_id}|{entity_key}"
    return entity_key


def _build_text(event: dict) -> str:
    reason = event.get("reason", "") or ""
    message = event.get("message", "") or ""
    return f"{reason} {message}".strip()


def _mask_text(text: str, cfg_features: dict) -> str:
    try:
        masked, _registry = mask_with_registry(text, cfg_features)
        return masked
    except Exception:
        masked = text
        if cfg_features.get("mask_uuids", True):
            masked = _UUID_RE.sub("<UUID>", masked)
        if cfg_features.get("mask_ips", True):
            masked = _IP_RE.sub("<IP>", masked)
        if cfg_features.get("mask_numeric_ids", True):
            masked = _NUMERIC_ID_RE.sub("<ID>", masked)
        return masked


def _compute_duration(event: dict) -> float:
    first = parse_ts_utc_naive(str(event.get("firstTimestamp", "")))
    last = parse_ts_utc_naive(str(event.get("lastTimestamp", "")))
    if first and last:
        delta = (last - first).total_seconds()
        return max(0.0, delta)
    return 0.0


def _disambiguate_novuid_keys(enriched: List[Dict[str, Any]]) -> None:
    """Append #ev= suffix when same novuid key collides within one collection."""
    groups: Dict[tuple, List[Dict[str, Any]]] = defaultdict(list)
    for ev in enriched:
        if "#novuid" not in ev.get("entity_key", ""):
            continue
        key = (
            ev.get("_collection_id", ""),
            ev.get("entity_key", ""),
        )
        groups[key].append(ev)

    for (_coll, base_key), evs in groups.items():
        event_uids = {e.get("event_uid") or "" for e in evs}
        event_uids.discard("")
        if len(evs) <= 1 or len(event_uids) <= 1:
            continue
        for ev in evs:
            euid = (ev.get("event_uid") or "").strip()
            if euid:
                ev["entity_key"] = f"{base_key}#ev={euid[:8]}"


def run(events: List[Dict[str, Any]], cfg: dict) -> List[Dict[str, Any]]:
    """Enrich events with derived features."""
    cfg_features = cfg.get("step2_features", {})

    enriched = []
    for ev in events:
        ev = dict(ev)
        object_ref = _build_object_ref(ev)
        ev["object_ref"] = object_ref
        ev["display_name"] = _build_display_name(object_ref)
        ev["entity_key"] = _apply_cluster_prefix(_base_entity_key(object_ref), cfg)
        enrich_timestamp_fields(ev)
        ev["text"] = _build_text(ev)
        try:
            masked, registry = mask_with_registry(ev["text"], cfg_features)
            ev["masked_text"] = masked
            ev["mask_registry"] = registry
        except Exception:
            ev["masked_text"] = _mask_text(ev["text"], cfg_features)
        ev["log_count"] = int(ev.get("count", 1))
        ev["duration_sec"] = _compute_duration(ev)
        ev["source_component"] = (
            ev.get("source", {}).get("component", "")
            if isinstance(ev.get("source"), dict) else ""
        )
        ev["action"] = ev.get("action", "")
        enriched.append(ev)

    _disambiguate_novuid_keys(enriched)
    return enriched
