"""Group pod entity keys into workload continuity keys (separate chains per pod)."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, List


_DEFAULT_PATTERNS = [
    re.compile(r"-kf-\d+$"),
    re.compile(r"-\d+$"),
]


def workload_key_for_entity(entity_key: str, display_name: str, cfg: dict) -> str:
    """Derive workload group key from pod name patterns."""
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


def build_workload_groups(
    buckets: Dict[str, List[dict]], cfg: dict
) -> Dict[str, List[str]]:
    """Map workload_key -> sorted entity_keys (per-object chains unchanged)."""
    groups: Dict[str, List[str]] = defaultdict(list)
    for ek, evs in buckets.items():
        if not evs:
            continue
        sample = evs[0]
        display = sample.get("display_name") or ek
        wkey = workload_key_for_entity(ek, display, cfg)
        groups[wkey].append(ek)

    return {k: sorted(v) for k, v in sorted(groups.items())}
