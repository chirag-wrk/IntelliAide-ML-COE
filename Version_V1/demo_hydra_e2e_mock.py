#!/usr/bin/env python3
"""
IntelliAide Hydra E2E Demo — MOCK VERSION (no API key needed).

Like demo_hydra_e2e.py but mocks the Hydra download and uses local Prashanth dump
for testing the full pipeline without needing a real Red Hat Hydra API key.

Usage:
    cd Version_V1
    pip install -e .

    # Set environment (Vertex AI or Anthropic)
    export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
    # OR
    export ANTHROPIC_API_KEY="sk-ant-..."

    # Run with mock case number
    python demo_hydra_e2e_mock.py <CASE_NUMBER>

    # Example
    python demo_hydra_e2e_mock.py 01234567

Results stored in: ./Results/<TIMESTAMP>/<CASE_NUMBER>/
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

import intelliaide


def create_results_dir(case_number: str) -> Path:
    """Create timestamped results directory."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_base = Path("./Results") / timestamp / case_number
    results_base.mkdir(parents=True, exist_ok=True)
    return results_base


def save_json(data: dict, path: Path, name: str) -> None:
    """Save dict as JSON with pretty formatting."""
    output_file = path / f"{name}.json"
    with open(output_file, "w") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"    ✓ Saved: {output_file}")


def save_text(data: str, path: Path, name: str) -> None:
    """Save text to file."""
    output_file = path / f"{name}.txt"
    with open(output_file, "w") as f:
        f.write(data)
    print(f"    ✓ Saved: {output_file}")


def get_prashanth_dump() -> Path:
    """Get Prashanth dump path, skip if not found."""
    dump_base = Path(__file__).resolve().parent / "must-gather-Prashanth-Testcase-failure"
    nested = list(dump_base.glob("quay-io-okd-scos-*"))
    if not nested:
        print(f"    ⚠️  Prashanth dump not found at {dump_base}")
        print("       Using small test fixture instead\n")
        return Path(__file__).resolve().parent / "tests/fixtures/must_gather/small"
    return nested[0]


def format_summary(name: str, value) -> str:
    """Format a summary stat."""
    if isinstance(value, (int, float)):
        return f"{name}: {value}"
    elif isinstance(value, (list, dict)):
        return f"{name}: {len(value)} items"
    return f"{name}: {value}"


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python demo_hydra_e2e_mock.py <CASE_NUMBER>")
        print("Example: python demo_hydra_e2e_mock.py 01234567")
        sys.exit(1)

    case_number = sys.argv[1]
    results_dir = create_results_dir(case_number)

    print("=" * 80)
    print("IntelliAide Hydra E2E Pipeline Demo (MOCK - No API Key Needed)")
    print("=" * 80)
    print(f"Case Number     : {case_number}")
    print(f"Results Dir     : {results_dir}")
    print(f"Mode            : MOCK (using local Prashanth dump)")
    print(f"Timestamp       : {datetime.now().isoformat()}\n")

    # ========================================================================
    # STEP 1: Mock Hydra Download
    # ========================================================================
    print("[STEP 1] Mocking Hydra download (using local Prashanth dump)...")
    mg_path = get_prashanth_dump()
    print(f"    ✅ Mock downloaded from: {mg_path}\n")

    # Save hydra info
    hydra_info = {
        "case_number": case_number,
        "mode": "MOCK",
        "local_path": str(mg_path),
        "timestamp": datetime.now().isoformat(),
    }
    save_json(hydra_info, results_dir, "hydra_download_mock")

    # ========================================================================
    # STEP 2: Initialize session and config
    # ========================================================================
    print("[STEP 2] Initializing session and configuration...")
    session = intelliaide.AnalysisSession(workspace=results_dir / "workspace")

    # Try to load config from env or use defaults
    try:
        config = intelliaide.IntelliAideConfig.from_file()
    except:
        config = intelliaide.IntelliAideConfig.from_dict({"quiet": False})

    print(f"    ✓ Session workspace: {session.workspace}")
    print(f"    ✓ Model: {config.model_id}\n")

    # ========================================================================
    # STEP 3: File Selection (with real LLM)
    # ========================================================================
    print("[STEP 3] Selecting relevant files (with LLM)...")
    print("    Query: 'Pod failures, node issues, operator degradation'")

    try:
        file_selection = intelliaide.select_files(
            session=session,
            query="Pod failures, CrashLoopBackOff, node issues, operator degradation, networking problems",
            must_gather_root=str(mg_path),
            config=config,
        )

        selected_files = file_selection.get("files", [])
        input_tokens = file_selection.get("input_tokens", 0)
        output_tokens = file_selection.get("output_tokens", 0)

        print(f"    ✅ Selected {len(selected_files)} files")
        print(f"    {format_summary('LLM tokens', f'{input_tokens} in, {output_tokens} out')}\n")

        # Save file selection
        save_json({
            "query": "Pod failures and infrastructure issues",
            "selected_files": selected_files,
            "count": len(selected_files),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "timestamp": datetime.now().isoformat(),
        }, results_dir, "01_file_selection")

    except Exception as e:
        print(f"    ⚠️  File selection failed: {e}")
        print("    Proceeding with default file selection...\n")
        selected_files = []

    # ========================================================================
    # STEP 4: Data Analysis (ML classification)
    # ========================================================================
    print("[STEP 4] Analyzing data (ML classification)...")

    try:
        analysis = intelliaide.analyze_data(
            session=session,
            files=selected_files if selected_files else [],
            must_gather_path=str(mg_path),
            config=config,
        )

        analyzed_count = len(analysis.get("analyzed_files", []))
        yaml_errors = analysis.get("ml_classification_result", {}).get("files", {})
        log_entries = analysis.get("log_processing_result", {}).get("per_file", [])

        print(f"    ✅ Analysis complete")
        print(f"    {format_summary('Files analyzed', analyzed_count)}")
        print(f"    {format_summary('YAML errors detected', len(yaml_errors))}")
        print(f"    {format_summary('Log files processed', len(log_entries))}\n")

        # Save analysis summary
        save_json({
            "analyzed_files": analysis.get("analyzed_files", [])[:20],  # Truncate for readability
            "analysis_timestamp": datetime.now().isoformat(),
            "ml_classification_summary": {
                "yaml_files_with_errors": len(yaml_errors),
                "log_files_processed": len(log_entries),
            },
        }, results_dir, "02_analysis_summary")

        # Save full analysis
        save_json(analysis, results_dir, "02_analysis_full")

    except Exception as e:
        print(f"    ❌ Analysis failed: {e}\n")
        analysis = {}

    # ========================================================================
    # STEP 5: Chain of Events (Timeline/DAG)
    # ========================================================================
    print("[STEP 5] Building chronology (timeline/DAG)...")

    try:
        events = intelliaide.chain_of_events(
            yaml_payload=analysis.get("data", {}),
            log_entries=analysis.get("log_entries", []),
        )

        print(f"    ✅ Chronology built")
        print(f"    {format_summary('Events in timeline', len(events))}\n")

        # Save chronology
        save_json({
            "total_events": len(events),
            "events": events,
            "timestamp": datetime.now().isoformat(),
        }, results_dir, "03_chronology")

        # Print sample events
        if events:
            print("    --- Timeline Sample (first 5 events) ---")
            for e in events[:5]:
                ts = e.get("timestamp", "?")
                src = e.get("source", "?")
                desc = e.get("description", "")[:60]
                print(f"      {ts} [{Path(src).name}] {desc}")
            print()

    except Exception as e:
        print(f"    ❌ Chronology failed: {e}\n")
        events = []

    # ========================================================================
    # STEP 6: Root Cause Analysis (RCA with LLM)
    # ========================================================================
    print("[STEP 6] Performing RCA (root cause analysis with LLM)...")
    print("    Query: 'Identify root causes of pod failures and issues'\n")

    try:
        rca = intelliaide.perform_rca(
            session=session,
            analysis=analysis,
            config=config,
            query="Analyze all detected issues and provide root cause analysis for pod failures, operator degradation, and infrastructure problems",
        )

        if isinstance(rca, dict):
            input_tokens = rca.get("input_tokens", 0)
            output_tokens = rca.get("output_tokens", 0)
            cost = rca.get("cost_usd", 0)

            print(f"    ✅ RCA complete")
            print(f"    {format_summary('LLM tokens', f'{input_tokens} in, {output_tokens} out')}")
            if cost > 0:
                print(f"    {format_summary('Cost', f'${cost:.4f}')}\n")
            else:
                print()

            # Save RCA
            save_json(rca, results_dir, "04_rca_analysis")

            # Print RCA summary
            if "rca_summary" in rca:
                summary = rca["rca_summary"]
                if isinstance(summary, str):
                    print("    --- RCA Summary ---")
                    print(summary[:500] + ("..." if len(summary) > 500 else ""))
            elif "root_cause" in rca:
                root_cause = rca["root_cause"]
                if isinstance(root_cause, str):
                    print("    --- Root Cause ---")
                    print(root_cause[:500] + ("..." if len(root_cause) > 500 else ""))
        else:
            print(f"    ✅ RCA complete (response: {type(rca).__name__})\n")
            save_text(str(rca), results_dir, "04_rca_analysis")

    except Exception as e:
        print(f"    ❌ RCA failed: {e}\n")
        rca = {}

    # ========================================================================
    # STEP 7: Final Summary
    # ========================================================================
    print("\n" + "=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)
    print(f"\nResults Location: {results_dir}")
    print("\nGenerated Files:")
    for file in sorted(results_dir.glob("*.json")) + sorted(results_dir.glob("*.txt")):
        size = file.stat().st_size
        size_mb = size / (1024 * 1024)
        print(f"  ✓ {file.name:40s} ({size_mb:.2f} MB)" if size_mb > 0.01 else f"  ✓ {file.name}")

    print(f"\nSession workspace: {session.workspace}")
    print(f"Session results  : {session.results_dir}")

    print("\nNext Steps:")
    print("  1. Review results in: " + str(results_dir))
    print("  2. Check 02_analysis_full.json for detailed ML classifications")
    print("  3. Check 03_chronology.json for timeline of events")
    print("  4. Check 04_rca_analysis.json for root cause findings")
    print("\nDone.")


if __name__ == "__main__":
    main()
