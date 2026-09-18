#!/usr/bin/env python3
"""
IntelliAide Hydra E2E Demo — OAuth2 Edition (LIKE THE WEB APP)

This demo shows the proper way IntelliAide should work:
- Uses OAuth2 credentials (CLIENT_ID + CLIENT_SECRET) like the web app
- Users NEVER need to manage API keys
- Users just provide case numbers
- Library handles all authentication internally

This is EXACTLY how the web app worked:
  Web App: User enters case # → Server has credentials → Downloads
  Library: User enters case # → Library has credentials → Downloads

Usage:
    cd Version_V1
    export GCP_PROJECT_ID="itpc-ca-b69e82dfde"  # For Vertex AI
    python demo_hydra_oauth.py 01234567
"""

import sys
import json
from pathlib import Path
from datetime import datetime

import intelliaide


def create_results_dir(case_number: str) -> Path:
    """Create timestamped results directory."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_base = Path("./Results") / timestamp / case_number
    results_base.mkdir(parents=True, exist_ok=True)
    return results_base


def save_json(data: dict, path: Path, name: str) -> None:
    """Save dict as JSON."""
    output_file = path / f"{name}.json"
    with open(output_file, "w") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"    ✓ Saved: {output_file}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python demo_hydra_oauth.py <CASE_NUMBER>")
        print("Example: python demo_hydra_oauth.py 01234567")
        print("\nNote: No API key needed! Library uses built-in OAuth2 credentials.")
        sys.exit(1)

    case_number = sys.argv[1]
    results_dir = create_results_dir(case_number)

    print("=" * 80)
    print("IntelliAide Hydra E2E Pipeline — OAuth2 Edition")
    print("(Exactly like the web app: no API key needed!)")
    print("=" * 80)
    print(f"Case Number     : {case_number}")
    print(f"Results Dir     : {results_dir}\n")

    # ========================================================================
    # STEP 1: Download from Hydra (using OAuth2, NOT API key)
    # ========================================================================
    print("[STEP 1] Downloading from Hydra API (OAuth2 authentication)...")
    print("         No API key needed - library has built-in credentials\n")

    try:
        # This uses OAuth2 now, just like the web app!
        client = intelliaide.HydraClient()
        mg_path = client.download_must_gather(case_number)
        print(f"    ✅ Downloaded to: {mg_path}\n")

        # Save hydra info
        hydra_info = {
            "case_number": case_number,
            "downloaded_path": str(mg_path),
            "auth_method": "OAuth2 (built-in credentials)",
            "timestamp": datetime.now().isoformat(),
        }
        save_json(hydra_info, results_dir, "hydra_download")

    except Exception as e:
        print(f"    ❌ Download failed: {e}")
        print("    Note: Real Hydra API may be unavailable in test environment")
        print("    Use demo_hydra_e2e_mock.py for testing without network calls\n")
        return

    # ========================================================================
    # STEP 2: Initialize session and config
    # ========================================================================
    print("[STEP 2] Initializing session and configuration...")
    session = intelliaide.AnalysisSession(workspace=results_dir / "workspace")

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

    try:
        file_selection = intelliaide.select_files(
            session=session,
            query="Pod failures, CrashLoopBackOff, node issues, operator degradation",
            must_gather_root=mg_path,
            config=config,
        )

        selected_files = file_selection.get("files", [])
        print(f"    ✅ Selected {len(selected_files)} files\n")

        save_json({
            "query": "Pod failures and infrastructure issues",
            "selected_files": selected_files,
            "count": len(selected_files),
            "timestamp": datetime.now().isoformat(),
        }, results_dir, "01_file_selection")

    except Exception as e:
        print(f"    ⚠️  File selection failed: {e}\n")
        selected_files = []

    # ========================================================================
    # STEP 4: Data Analysis (ML)
    # ========================================================================
    print("[STEP 4] Analyzing data (ML classification)...")

    try:
        analysis = intelliaide.analyze_data(
            session=session,
            files=selected_files if selected_files else [],
            must_gather_path=mg_path,
            config=config,
        )

        analyzed_count = len(analysis.get("analyzed_files", []))
        print(f"    ✅ Analysis complete")
        print(f"       Files analyzed: {analyzed_count}\n")

        save_json(analysis, results_dir, "02_analysis_full")

    except Exception as e:
        print(f"    ❌ Analysis failed: {e}\n")
        analysis = {}

    # ========================================================================
    # STEP 5: Chain of Events (Timeline)
    # ========================================================================
    print("[STEP 5] Building chronology (timeline)...")

    try:
        events = intelliaide.chain_of_events(
            yaml_payload=analysis.get("data", {}),
            log_entries=analysis.get("log_entries", []),
        )

        print(f"    ✅ Chronology built: {len(events)} events\n")

        save_json({
            "total_events": len(events),
            "events": events,
        }, results_dir, "03_chronology")

    except Exception as e:
        print(f"    ❌ Chronology failed: {e}\n")
        events = []

    # ========================================================================
    # STEP 6: Root Cause Analysis (RCA with LLM)
    # ========================================================================
    print("[STEP 6] Performing RCA (root cause analysis with LLM)...")

    try:
        rca = intelliaide.perform_rca(
            session=session,
            analysis=analysis,
            config=config,
            query="Identify root causes of all detected issues",
        )

        if isinstance(rca, dict):
            print(f"    ✅ RCA complete\n")
            save_json(rca, results_dir, "04_rca_analysis")

            if "rca_summary" in rca:
                summary = str(rca["rca_summary"])[:300]
                print(f"    Summary: {summary}...\n")

    except Exception as e:
        print(f"    ❌ RCA failed: {e}\n")

    # ========================================================================
    # FINAL SUMMARY
    # ========================================================================
    print("=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)
    print(f"\nResults Location: {results_dir}")
    print("\nGenerated Files:")
    for file in sorted(results_dir.glob("*.json")):
        print(f"  ✓ {file.name}")

    print("\n✅ SUCCESS: This pipeline ran with NO API KEY needed!")
    print("   (Uses built-in OAuth2 credentials, just like the web app)")

    print("\nNext Steps:")
    print("  1. Review generated JSON files")
    print("  2. Customize queries in the script for your needs")
    print("  3. Integrate into your workflows")
    print("\nDone.")


if __name__ == "__main__":
    main()
