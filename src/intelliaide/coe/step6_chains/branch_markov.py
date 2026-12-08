"""
Step 6 -- Branch A: Markov Transitions

Build a reason-to-reason transition probability table from all entity
sequences, then reconstruct the most likely chain per entity.

Algorithm:
  1. For each entity, sort merged clusters by first_seen → reason sequence.
  2. Dedupe consecutive duplicate reasons.
  3. Count all (reason_i → reason_j) bigram transitions across entities.
  4. Normalise counts into conditional probabilities P(next | current).
  5. For each entity, predict_next_reason() greedy-walks from the first
     observed reason, picking the highest-probability unvisited next reason.
  6. Score chain typicality = geometric mean of transition probabilities
     along the entity's actual observed sequence.

Input:  List[dict] -- merged clusters from step5
Output: Dict[str, List[dict]] -- entity_key → ordered chain steps
"""

import math
from collections import defaultdict
from typing import Any, Dict, List, Tuple

from intelliaide.coe.step6_chains import (
    build_entity_chain,
    dedupe_consecutive,
    sort_by_timestamp,
)


def build_markov_transitions(
    entity_seqs: Dict[str, List[Tuple[str, str, str]]],
    smoothing: float = 0.01,
) -> Dict[str, Dict[str, float]]:
    """Count reason→reason bigrams across entities, normalise to probabilities.

    Returns: {reason_from: {reason_to: probability}}
    """
    counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for seq in entity_seqs.values():
        reasons = [s[0] for s in seq]
        for i in range(len(reasons) - 1):
            counts[reasons[i]][reasons[i + 1]] += 1

    # Collect vocabulary
    all_reasons = set(counts.keys())
    for targets in counts.values():
        all_reasons.update(targets.keys())

    vocab_size = len(all_reasons) if all_reasons else 1
    probs: Dict[str, Dict[str, float]] = {}

    for src, targets in counts.items():
        total = sum(targets.values()) + smoothing * vocab_size
        probs[src] = {}
        for reason in all_reasons:
            probs[src][reason] = (targets.get(reason, 0) + smoothing) / total

    return probs


def predict_next_reason(
    current_reason: str,
    probs: Dict[str, Dict[str, float]],
    visited: set | None = None,
) -> str | None:
    """Predict the single most-probable next reason given the current one.

    Skips reasons already in *visited*.
    Returns None when no candidate remains.
    """
    visited = visited or set()
    nexts = probs.get(current_reason, {})
    if not nexts:
        return None

    candidates = sorted(
        ((r, p) for r, p in nexts.items() if r not in visited),
        key=lambda x: x[1],
        reverse=True,
    )
    return candidates[0][0] if candidates else None


def _greedy_chain(
    start_reason: str,
    probs: Dict[str, Dict[str, float]],
    max_len: int = 50,
) -> List[str]:
    """Greedy walk from start_reason using predict_next_reason()."""
    chain = [start_reason]
    visited = {start_reason}
    current = start_reason

    for _ in range(max_len):
        nxt = predict_next_reason(current, probs, visited)
        if nxt is None:
            break
        chain.append(nxt)
        visited.add(nxt)
        current = nxt

    return chain


def _score_sequence(reasons: List[str], probs: Dict[str, Dict[str, float]]) -> float:
    """Geometric mean of transition probabilities along a reason sequence."""
    if len(reasons) < 2:
        return 1.0

    log_sum = 0.0
    n = 0
    for i in range(len(reasons) - 1):
        p = probs.get(reasons[i], {}).get(reasons[i + 1], 1e-10)
        log_sum += math.log(max(p, 1e-10))
        n += 1

    return math.exp(log_sum / n) if n > 0 else 0.0


def run(merged: List[Dict[str, Any]], cfg: dict) -> Dict[str, Any]:
    """Build Markov-based chains per entity.

    Returns: {entity_key: {chain: [...], typicality_score, greedy_canonical}}
    """
    cfg_markov = cfg.get("step6_chains", {}).get("markov", {})
    smoothing = cfg_markov.get("smoothing", 0.01)

    # Shared helpers: sort → dedupe → build chain tuples
    sorted_groups = sort_by_timestamp(merged)
    entity_seqs: Dict[str, List[Tuple[str, str, str]]] = {}
    # Index deduped rows by cluster_key (see dedupe_consecutive in __init__.py).
    deduped_lookup: Dict[str, Dict[str, Any]] = {}
    for ek, recs in sorted_groups.items():
        deduped = dedupe_consecutive(recs)
        entity_seqs[ek] = build_entity_chain(deduped)
        for rec in deduped:
            deduped_lookup[rec["cluster_key"]] = rec

    probs = build_markov_transitions(entity_seqs, smoothing)

    chains: Dict[str, Any] = {}
    for ek, seq in entity_seqs.items():
        if not seq:
            continue

        actual_reasons = [s[0] for s in seq]
        typicality = _score_sequence(actual_reasons, probs)

        chain_steps = []
        for reason, first_seen, ckey in seq:
            rec = deduped_lookup.get(ckey, {})
            step = {
                "reason": reason,
                "first_seen": first_seen,
                "last_seen": rec.get("last_seen", ""),
                "total_count": rec.get("total_count", 0),
                "sample_message": rec.get("sample_message", ""),
                "cluster_key": ckey,
            }
            # Carried only for cluster-state rows, so pod chains keep their
            # existing shape.
            if rec.get("synthetic"):
                step["synthetic"] = True
                step["confidence"] = rec.get("confidence", "")
            chain_steps.append(step)

        chains[ek] = {
            "chain": chain_steps,
            "typicality_score": round(typicality, 6),
            "greedy_canonical": _greedy_chain(actual_reasons[0], probs),
        }

    return chains
