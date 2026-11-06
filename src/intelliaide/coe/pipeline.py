"""Run the COE chronology pipeline (steps 1–8)."""

from __future__ import annotations

import json
from typing import Any, Dict, Tuple

import yaml

from intelliaide.coe.step1_parse.parse_normalize import run_with_report as step1_run_with_report
from intelliaide.coe.step2_features.feature_engineering import run as step2_run
from intelliaide.coe.step3_entity.entity_bucket import run as step3_run
from intelliaide.coe.step4_cluster import branch_c_hybrid
from intelliaide.coe.step5_merge.merge_clusters import run as step5_run
from intelliaide.coe.step6_chains import branch_markov
from intelliaide.coe.step7_combine.combine_outputs import (
    build_entity_namespace_map,
    run as step7_run,
)
from intelliaide.coe.step8 import report_exports as step8_run


def load_default_coe_config() -> dict:
    from intelliaide.paths import get_resource_dir

    config_path = get_resource_dir() / "coe" / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("step4_cluster", {})["method"] = "hybrid"
    cfg.setdefault("step6_chains", {})["method"] = "markov"
    return cfg


def run_coe_pipeline(cfg: dict) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Execute steps 1–8. Returns (step7 JSON payload, combined run summary)."""
    events, ingestion_report = step1_run_with_report(cfg)
    if not events:
        raise ValueError(
            "No Kubernetes events extracted from input. "
            "Ensure paths contain Event or EventList YAML."
        )

    features = step2_run(events, cfg)
    buckets = step3_run(features, cfg)

    clusters = branch_c_hybrid.run(buckets, cfg)
    merged = step5_run(clusters, cfg)
    chains = branch_markov.run(merged, cfg)

    cfg["entity_namespaces"] = build_entity_namespace_map(features)
    if ingestion_report:
        cfg["_ingestion_report"] = ingestion_report

    summary = step7_run(chains, cfg)

    out_path = summary["output_path"]
    with open(out_path, "r", encoding="utf-8") as f:
        file_payload = json.load(f)

    cfg.setdefault("_report_context", {})
    cfg["_report_context"].setdefault("json_source_path", out_path)

    export_summary = step8_run.run(file_payload, cfg)
    summary.update(export_summary)

    return file_payload, summary
