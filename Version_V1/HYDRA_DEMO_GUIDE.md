# Hydra E2E Demo Guide

## Overview

Two demo scripts for testing IntelliAide with Hydra API integration:

1. **`demo_hydra_e2e.py`** - Uses real Red Hat Hydra API
2. **`demo_hydra_e2e_mock.py`** - Mocks Hydra, uses local Prashanth dump (recommended for testing)

Both run the **complete end-to-end pipeline**:
```
Case Number (input)
    ↓
[STEP 1] Hydra Download → must-gather files
    ↓
[STEP 2] Initialize Session & Config
    ↓
[STEP 3] File Selection (LLM) → select relevant files
    ↓
[STEP 4] Data Analysis (ML) → classify YAML/logs, detect errors
    ↓
[STEP 5] Chain of Events (DAG) → build timeline of events
    ↓
[STEP 6] RCA Analysis (LLM) → identify root causes
    ↓
Results → Timestamped folder with all outputs
```

---

## Quick Start

### Option A: Mock Demo (No API Key Needed) ✅ RECOMMENDED

```bash
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1

# Install library
pip install -e .

# Set LLM provider (Vertex AI)
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"

# Run demo with any case number
python demo_hydra_e2e_mock.py RH-01234567
```

**Results stored in:** `./Results/<TIMESTAMP>/RH-01234567/`

### Option B: Real Hydra API (Requires API Key)

```bash
# Get API key from Red Hat
export HYDRA_API_KEY="your-red-hat-api-key"
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"

# Run demo with real case number
python demo_hydra_e2e.py 01234567
```

---

## Environment Setup

### Using Vertex AI (Google Cloud)

```bash
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
gcloud auth application-default login
```

### Using Anthropic Claude

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

---

## Output Structure

Each run creates a timestamped results folder:

```
Results/
└── 20260916_193358/
    └── RH-01234567/
        ├── hydra_download_mock.json     # Download info
        ├── 01_file_selection.json       # Selected files + LLM tokens
        ├── 02_analysis_summary.json     # ML analysis summary
        ├── 02_analysis_full.json        # Complete analysis (large)
        ├── 03_chronology.json           # Timeline of events
        ├── 04_rca_analysis.json         # Root cause analysis
        └── workspace/                   # Session workspace
            └── [intermediate files]
```

---

## Key Files

### 01_file_selection.json
LLM-selected files relevant to the query
```json
{
  "query": "Pod failures and infrastructure issues",
  "selected_files": ["namespaces/openshift-etcd/core/pods/etcd-master-0.yaml", ...],
  "count": 25,
  "input_tokens": 2048,
  "output_tokens": 256
}
```

### 02_analysis_summary.json
Count of analyzed files and errors detected
```json
{
  "analyzed_files": 25,
  "ml_classification_summary": {
    "yaml_files_with_errors": 12,
    "log_files_processed": 8
  }
}
```

### 03_chronology.json
Timeline of events extracted from logs and YAML
```json
{
  "total_events": 158,
  "events": [
    {"timestamp": "2026-01-12T13:45:48Z", "source": "clusteroperators.yaml", "description": "..."},
    {"timestamp": "2026-01-12T14:09:53Z", "source": "podnetworkconnectivitychecks.yaml", "description": "..."}
  ]
}
```

### 04_rca_analysis.json
Root cause analysis from LLM
```json
{
  "input_tokens": 12533,
  "output_tokens": 4096,
  "cost_usd": 0.06,
  "rca_summary": "The key cause for the user's problem is: API endpoint unreachability due to network connectivity failures...",
  "primary_causes": [...],
  "secondary_factors": [...]
}
```

---

## Customization

### Change Query

Edit the query in step 3:

```python
file_selection = intelliaide.select_files(
    session=session,
    query="Your custom query here",  # <- Change this
    must_gather_root=str(mg_path),
    config=config,
)
```

### Change RCA Query

Edit the RCA query in step 6:

```python
rca = intelliaide.perform_rca(
    session=session,
    analysis=analysis,
    config=config,
    query="Your RCA question here",  # <- Change this
)
```

### Use Different Must-Gather

For real Hydra API demo, just pass a real case number.

For mock demo, edit the `get_prashanth_dump()` function to point to your dump.

---

## Troubleshooting

### "Prashanth dump not found"
The demo falls back to the small test fixture. To use Prashanth dump:
- Download from Red Hat support or copy to: `./must-gather-Prashanth-Testcase-failure/`

### "Hydra API key is required"
Use `demo_hydra_e2e_mock.py` instead, which doesn't need the API key.

### LLM Errors
- Check `GCP_PROJECT_ID` or `ANTHROPIC_API_KEY` is set
- Verify credentials: `gcloud auth list` or `gcloud auth application-default print-access-token`

### Results Folder Not Created
The script will auto-create: `./Results/<TIMESTAMP>/<CASE_NUMBER>/`
Check write permissions in current directory.

---

## Expected Runtime

- **Mock demo** (with Prashanth dump): 5-10 minutes
  - File selection: ~10s
  - Analysis: ~50s
  - Chronology: ~1s
  - RCA: ~30-50s
  
- **Real Hydra demo**: Add 1-2 minutes for download

---

## Next Steps

1. Run the demo and check results
2. Review the generated JSON files
3. Integrate into your workflow
4. Customize queries as needed

For more details on IntelliAide API, see [INTELLIAIDE_API.md](INTELLIAIDE_API.md)

