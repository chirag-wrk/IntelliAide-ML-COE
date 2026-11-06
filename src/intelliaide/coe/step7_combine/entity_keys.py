"""Parse COE entity_key strings (legacy and namespace/kind/name forms)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ParsedEntityKey:
    """Structured view of an entity_key from step 2 feature engineering."""

    namespace: str
    kind: str
    name: str
    uid: str
    cluster_id: str
    raw: str


def parse_entity_key(entity_key: str) -> Optional[ParsedEntityKey]:
    """Parse entity keys from step 2 or legacy Pod/name-only keys."""
    if not entity_key or not isinstance(entity_key, str):
        return None

    raw = entity_key.strip()
    cluster_id = ""
    body = raw
    if "|" in raw:
        cluster_id, body = raw.split("|", 1)

    uid = ""
    if "#uid=" in body:
        base, _, uid = body.partition("#uid=")
    elif body.endswith("#novuid"):
        base = body[: -len("#novuid")]
    else:
        base = body

    parts = [p for p in base.split("/") if p != ""]
    if len(parts) == 2 and parts[0] == "Pod":
        return ParsedEntityKey(
            namespace="",
            kind="Pod",
            name=parts[1],
            uid=uid,
            cluster_id=cluster_id,
            raw=raw,
        )
    if len(parts) >= 3:
        ns, kind, name = parts[0], parts[1], "/".join(parts[2:])
        return ParsedEntityKey(
            namespace=ns,
            kind=kind,
            name=name,
            uid=uid,
            cluster_id=cluster_id,
            raw=raw,
        )
    return None


def is_pod_entity_key(entity_key: str) -> bool:
    parsed = parse_entity_key(entity_key)
    return parsed is not None and parsed.kind == "Pod"


def pod_name_from_entity_key(entity_key: str) -> Optional[str]:
    parsed = parse_entity_key(entity_key)
    if parsed is None or parsed.kind != "Pod":
        return None
    return parsed.name


def namespace_from_entity_key(
    entity_key: str, fallback_map: Optional[dict] = None
) -> str:
    parsed = parse_entity_key(entity_key)
    if parsed and parsed.namespace:
        return parsed.namespace
    if fallback_map and entity_key in fallback_map:
        return fallback_map[entity_key]
    return ""
