# IntelliAide

AI-powered Root Cause Analysis for OpenShift must-gather data.

## Installation

```bash
pip install intelliaide
```

With optional extras:

```bash
pip install intelliaide[export]   # PDF/Word/DAG export
pip install intelliaide[api]      # FastAPI server
pip install intelliaide[all]      # Everything
```

## Quick Start

```python
import intelliaide

session = intelliaide.AnalysisSession(workspace="/tmp/analysis-001")
config = intelliaide.IntelliAideConfig.from_file("config.json")

# Full pipeline
result = intelliaide.run(session, user_query="Pod CrashLoopBackOff in namespace X",
                         must_gather_root="/path/to/must-gather", config=config)

# Or call stages independently
files = intelliaide.select_files(session, query="...", must_gather_root="...", config=config)
analysis = intelliaide.ml_compression(session, files=["file1.yaml"], config=config)
events = intelliaide.chain_of_events(yaml_payload=analysis, log_entries=[])
rca = intelliaide.perform_rca(session, analysis=analysis, config=config, query="...")
```

## Architecture

All pipeline stages are independently callable:

| Function | Description |
|----------|-------------|
| `intelliaide.select_files()` | LLM-driven file selection from must-gather |
| `intelliaide.ml_compression()` | ML compression & classification of YAML/log/JSON files |
| `intelliaide.chain_of_events()` | Time-ordered chronology from analysis |
| `intelliaide.build_coe_chronology()` | COE chronology from must-gather Event YAML (JSON) |
| `intelliaide.perform_rca()` | LLM-powered root cause analysis |
| `intelliaide.generate_causal_dag()` | Causal DAG extraction from RCA |
| `intelliaide.run()` | Full pipeline (composes all above) |
| `intelliaide.check_llm_availability()` | LLM health check |
| `intelliaide.validate_token_budget()` | Token budget pre-flight |
