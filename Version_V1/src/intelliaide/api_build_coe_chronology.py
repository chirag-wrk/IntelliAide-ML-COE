"""
intelliaide.build_coe_chronology — offline COE chronology from must-gather events.

Runs the COE pipeline (hybrid clustering + Markov chains) on Kubernetes Event YAML,
writes chronology_chains.json, and returns the full payload plus summary.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from intelliaide.coe.input_resolver import resolve_coe_input
from intelliaide.coe.pipeline import load_default_coe_config, run_coe_pipeline
from intelliaide.session import AnalysisSession

CHRONOLOGY_JSON_NAME = "chronology_chains.json"


def build_coe_chronology(
    session: AnalysisSession,
    must_gather_path: str,
    *,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Build COE entity chains from a must-gather path (offline, no LLM).

    Parameters
    ----------
    session : AnalysisSession
        Session workspace; used for default output directory.
    must_gather_path : str
        Must-gather root, directory of event YAML files, single YAML path, or glob.
    output_dir : str, optional
        Directory for chronology_chains.json. Defaults to session.results_dir/coe.

    Returns
    -------
    dict
        output_path, output_dir, summary, and data (exact step 7 JSON file content).
    """
    out = Path(output_dir) if output_dir else session.results_dir / "coe"
    out.mkdir(parents=True, exist_ok=True)

    input_spec = resolve_coe_input(must_gather_path)

    cfg = load_default_coe_config()
    cfg.setdefault("pipeline", {})
    cfg["pipeline"]["input_file"] = input_spec
    cfg["pipeline"]["output_dir"] = str(out)
    cfg.setdefault("step7_combine", {})["format"] = "json"

    file_payload, summary = run_coe_pipeline(cfg)

    output_path = out / CHRONOLOGY_JSON_NAME
    if summary.get("output_path") != str(output_path):
        output_path = Path(summary["output_path"])

    return {
        "output_path": str(output_path),
        "output_dir": str(out),
        "summary": {
            "format": summary.get("format"),
            "entity_count": summary.get("entity_count"),
            "total_steps": summary.get("total_steps"),
            "requires_attention": summary.get("requires_attention"),
            "investigate": summary.get("investigate"),
            "normal": summary.get("normal"),
        },
        "data": file_payload,
    }
