#!/usr/bin/env python3
"""
Example: Using IntelliAide with Hydra API for Case Number Downloads

This example demonstrates two workflows:
1. Analyzing a local must-gather dump
2. Downloading and analyzing from Red Hat support case number

Requirements:
- For case number workflow: HYDRA_API_KEY environment variable or config
- For LLM features: Valid LLM API configuration
"""

import os
import intelliaide

# ==============================================================================
# WORKFLOW 1: Local Must-Gather Dump
# ==============================================================================

def workflow_local_dump():
    """Analyze a local must-gather dump."""
    print("\n" + "="*70)
    print("WORKFLOW 1: Analyzing Local Must-Gather Dump")
    print("="*70 + "\n")

    # Create session
    session = intelliaide.AnalysisSession(workspace="/tmp/intelliaide-local")

    # Create config (optional - uses defaults if not provided)
    config = intelliaide.IntelliAideConfig.from_dict({
        "claude": {
            "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
            "model_id": "claude-sonnet-4@20250514"
        }
    })

    # Step 1: Select files (with LLM)
    print("Step 1: Selecting files from must-gather...")
    file_selection = intelliaide.select_files(
        session=session,
        query="Pod CrashLoopBackOff error",
        must_gather_root="/path/to/must-gather",
        config=config
    )

    print(f"  Selected {len(file_selection.get('files', []))} files")

    # Step 2: Analyze data (ML classification - no LLM needed)
    print("\nStep 2: Analyzing data with ML...")
    analysis = intelliaide.analyze_data(
        session=session,
        files=file_selection.get("files", []),
        must_gather_path="/path/to/must-gather",  # ← Local path
        config=config
    )

    print(f"  Analysis complete: {len(analysis)} results")

    # Step 3: Generate RCA (with LLM)
    print("\nStep 3: Generating root cause analysis...")
    rca = intelliaide.perform_rca(
        session=session,
        analysis=analysis,
        query="Why are pods crashing?",
        config=config
    )

    print(f"  RCA generated: {type(rca)}")
    print("\n✅ Local workflow complete!")


# ==============================================================================
# WORKFLOW 2: Download from Red Hat Case Number
# ==============================================================================

def workflow_case_number():
    """Download must-gather from Red Hat case and analyze."""
    print("\n" + "="*70)
    print("WORKFLOW 2: Analyzing Must-Gather from Case Number")
    print("="*70 + "\n")

    # Check for Hydra API key
    hydra_api_key = os.getenv("HYDRA_API_KEY")
    if not hydra_api_key:
        print("⚠️  HYDRA_API_KEY environment variable not set")
        print("   Set it with: export HYDRA_API_KEY='your-api-key'")
        return

    # Create session
    session = intelliaide.AnalysisSession(workspace="/tmp/intelliaide-case")

    # Create config with Hydra API key
    config = intelliaide.IntelliAideConfig.from_dict({
        "hydra_api_key": hydra_api_key,
        "claude": {
            "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
            "model_id": "claude-sonnet-4@20250514"
        }
    })

    case_number = "01234567"  # Example case number

    # Step 1: Select files (downloads automatically if needed)
    print(f"Step 1: Selecting files from case {case_number}...")
    file_selection = intelliaide.select_files(
        session=session,
        query="Pod ImagePullBackOff error",
        case_number=case_number,  # ← Downloads from Hydra API
        config=config
    )

    print(f"  Selected {len(file_selection.get('files', []))} files")

    # Step 2: Analyze data
    print("\nStep 2: Analyzing data...")
    analysis = intelliaide.analyze_data(
        session=session,
        files=file_selection.get("files", []),
        case_number=case_number,  # ← Downloads from Hydra API
        config=config
    )

    print(f"  Analysis complete: {len(analysis)} results")

    # Step 3: Generate RCA
    print("\nStep 3: Generating root cause analysis...")
    rca = intelliaide.perform_rca(
        session=session,
        analysis=analysis,
        query="Why are images not pulling?",
        config=config
    )

    print(f"  RCA generated: {type(rca)}")
    print("\n✅ Case number workflow complete!")


# ==============================================================================
# WORKFLOW 3: Standalone Must-Gather Download
# ==============================================================================

def workflow_standalone_download():
    """Download must-gather independently without analysis."""
    print("\n" + "="*70)
    print("WORKFLOW 3: Standalone Must-Gather Download")
    print("="*70 + "\n")

    hydra_api_key = os.getenv("HYDRA_API_KEY")
    if not hydra_api_key:
        print("⚠️  HYDRA_API_KEY environment variable not set")
        return

    case_number = "01234567"

    # Download must-gather to specific location
    print(f"Downloading must-gather for case {case_number}...")

    must_gather_path = intelliaide.download_must_gather_from_case(
        case_number=case_number,
        hydra_api_key=hydra_api_key,
        output_dir="/tmp/must-gather-downloads"
    )

    print(f"✅ Must-gather downloaded to: {must_gather_path}")
    print(f"   You can now analyze it with analyze_data(must_gather_path='{must_gather_path}')")


# ==============================================================================
# USAGE COMPARISON
# ==============================================================================

def usage_comparison():
    """Show side-by-side comparison of both workflows."""
    print("\n" + "="*70)
    print("USAGE COMPARISON")
    print("="*70 + "\n")

    print("Option 1: Local must-gather dump")
    print("-" * 70)
    print("""
    result = intelliaide.analyze_data(
        session=session,
        files=["pods.yaml", "events.yaml"],
        must_gather_path="/path/to/local/dump",  # ← Local path
        config=config
    )
    """)

    print("\nOption 2: Download from Red Hat case number")
    print("-" * 70)
    print("""
    # Set Hydra API key in config or environment
    config = intelliaide.IntelliAideConfig.from_dict({
        "hydra_api_key": "your-api-key",
        "claude": {"api_key": "..."}
    })

    result = intelliaide.analyze_data(
        session=session,
        files=["pods.yaml", "events.yaml"],
        case_number="01234567",  # ← Downloads automatically
        config=config
    )
    """)

    print("\nOption 3: Standalone download")
    print("-" * 70)
    print("""
    path = intelliaide.download_must_gather_from_case(
        case_number="01234567",
        hydra_api_key="your-api-key"
    )

    # Then analyze separately
    result = intelliaide.analyze_data(
        session=session,
        files=["pods.yaml"],
        must_gather_path=path,
        config=config
    )
    """)


# ==============================================================================
# MAIN
# ==============================================================================

def main():
    """Run all examples."""
    print("\n" + "="*70)
    print("INTELLIAIDE HYDRA API INTEGRATION EXAMPLES")
    print("="*70)

    # Show usage comparison
    usage_comparison()

    # Note: Uncomment workflows to run them
    # workflow_local_dump()
    # workflow_case_number()
    # workflow_standalone_download()

    print("\n" + "="*70)
    print("To run workflows, uncomment them in main() and provide:")
    print("  - Local dump path for workflow 1")
    print("  - HYDRA_API_KEY for workflows 2 & 3")
    print("  - ANTHROPIC_API_KEY for LLM features")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
