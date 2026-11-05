#!/usr/bin/env python3
"""
IntelliAide ML Demo — no LLM required.

Runs Phase 2 (ml_compression) and Phase 3 (chain_of_events) on the
bundled small must-gather fixture (ImagePullBackOff scenario).

Usage:
    cd Version_V1
    pip install -e .
    python demo.py
"""

from pathlib import Path

import intelliaide

# Bundled test fixture (48 files, pod ImagePullBackOff scenario)
MG = Path(__file__).resolve().parent / "tests/fixtures/must_gather/small"
WORKSPACE = Path("/tmp/intelliaide-ml-demo")


def pick_files(mg: Path, max_pods: int = 5, max_logs: int = 3, max_events: int = 5) -> list[str]:
    pod_files = list(mg.glob("namespaces/test-namespace/core/pods/*.yaml"))[:max_pods]
    log_files = list(mg.glob("namespaces/test-namespace/logs/*.log"))[:max_logs]
    event_files = list(mg.glob("namespaces/test-namespace/core/events/*.yaml"))[:max_events]
    return [str(f.relative_to(mg)) for f in pod_files + log_files + event_files]


def build_log_entries(mg: Path, log_paths: list[str]) -> list[dict]:
    """Build log entry dicts for chain_of_events from analyzed log files."""
    entries = []
    for rel in log_paths:
        path = mg / rel
        if path.is_file():
            entries.append({"file": rel, "content": path.read_text(encoding="utf-8")})
    return entries


def print_yaml_ml_summary(analysis: dict) -> None:
    """Print YAML classification highlights from ML output."""
    ml = analysis.get("ml_classification_result", {})
    files = ml.get("files", {})
    if not files:
        print("      No YAML errors in ML output (check output_flags / classifications)")
        return

    error_pods = []
    for file_name, file_data in files.items():
        for obj in file_data.get("objects", []):
            if obj.get("classification") == "Error":
                cf = obj.get("critical_fields", {})
                status = cf.get("status", {})
                conditions = status.get("conditions", [{}])
                reason = conditions[0].get("reason", "?") if conditions else "?"
                name = cf.get("metadata", {}).get("name", file_name)
                error_pods.append((name, reason))

    print(f"      YAML files with Error classification: {len(files)}")
    for name, reason in error_pods[:5]:
        print(f"        • {name}: {reason}")


def print_log_ml_summary(analysis: dict) -> None:
    """Print Drain3 log classification highlights."""
    log_result = analysis.get("log_processing_result", {})
    per_file = log_result.get("per_file", [])
    if not per_file:
        print("      No log classification output")
        return

    print(f"      Log files processed (Drain3): {len(per_file)}")
    for entry in per_file[:3]:
        if not isinstance(entry, dict):
            continue
        rel_path = entry.get("file", "?")
        saved = entry.get("saved") or {}
        level_names = ", ".join(saved.keys()) if saved else "processed"
        print(f"        • {Path(rel_path).name}: {level_names}")


def main() -> None:
    if not MG.exists():
        raise SystemExit(f"Fixture not found: {MG}")

    print("=" * 60)
    print("IntelliAide ML Demo (Drain3 + YAML classification)")
    print("=" * 60)
    print(f"Must-gather : {MG}")
    print(f"Workspace   : {WORKSPACE}\n")

    session = intelliaide.AnalysisSession(workspace=WORKSPACE)
    config = intelliaide.IntelliAideConfig.from_dict({"quiet": True})

    files = pick_files(MG)
    log_paths = [f for f in files if f.endswith(".log")]

    print(f"[1/2] Analyzing {len(files)} files (ML only, no LLM)...")
    for f in files:
        print(f"      • {f}")

    analysis = intelliaide.ml_compression(
        session=session,
        files=files,
        must_gather_path=str(MG),
        config=config,
    )

    print(f"\n      ✅ Analysis complete")
    print(f"      Analyzed: {len(analysis.get('analyzed_files', []))} files")
    print("\n      --- YAML ML (error pattern detection) ---")
    print_yaml_ml_summary(analysis)
    print("\n      --- Log ML (Drain3 template mining) ---")
    print_log_ml_summary(analysis)

    print("\n[2/2] Building chronology from classified data + log timestamps...")
    log_entries = build_log_entries(MG, log_paths)
    events = intelliaide.chain_of_events(
        yaml_payload=analysis.get("data", {}),
        log_entries=log_entries,
    )
    print(f"      ✅ {len(events)} events")

    if events:
        print("\n--- Timeline (first 8 events) ---")
        for e in events[:8]:
            ts = e.get("timestamp", "?")
            src = e.get("source", "?")
            snippet = e.get("snippet", e.get("description", ""))[:72]
            print(f"  {ts}  [{Path(src).name}]  {snippet}")

    print(f"\nSession workspace : {session.workspace}")
    print(f"Results directory : {session.results_dir}")
    print(f"ML aggregate JSON : Version_V1/errors_aggregate.json")
    print("Done.")


if __name__ == "__main__":
    main()
