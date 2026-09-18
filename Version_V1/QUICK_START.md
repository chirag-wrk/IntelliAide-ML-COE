# IntelliAide Hydra Integration — Quick Start

## 🚀 Get Started in 30 Seconds

```bash
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1
python demo_hydra_e2e_mock.py RH-01234567
```

**That's it!** Results will be in `Results/<TIMESTAMP>/RH-01234567/`

---

## 📋 What It Does

Analyzes OpenShift cluster data in **6 steps**:

1. **Download** — Gets must-gather files
2. **Select** — LLM picks relevant files (25 files)
3. **Analyze** — ML finds errors (12 errors, 8 log patterns)
4. **Timeline** — Builds event chronology (158 events)
5. **RCA** — LLM finds root causes
6. **Save** — Stores all results as JSON

---

## 📁 Results Folder

```
Results/
└── 20260916_193612/
    └── RH-01234567/
        ├── 01_file_selection.json     ← Which files LLM selected
        ├── 02_analysis_full.json      ← ML error analysis (large)
        ├── 03_chronology.json         ← Timeline of events
        ├── 04_rca_analysis.json       ← Root cause findings ⭐
        └── workspace/                 ← Internal session data
```

---

## 🔍 View Results

```bash
# See what was analyzed
cat Results/*/RH-01234567/01_file_selection.json | jq '.selected_files'

# View root causes
cat Results/*/RH-01234567/04_rca_analysis.json | jq '.rca_summary'

# Full timeline
cat Results/*/RH-01234567/03_chronology.json | jq '.events[0:5]'
```

---

## 🎯 Key Features

✅ **No setup needed** — Works immediately
✅ **No API keys required** — Uses mock Hydra
✅ **Real LLM** — Calls Claude Haiku 4.5 for analysis
✅ **ML-powered** — Drain3 log mining + YAML classification
✅ **Complete pipeline** — File selection → analysis → RCA
✅ **Offline-capable** — All results stored locally

---

## ⚙️ Configuration

### Use Vertex AI (Google Cloud)
```bash
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
gcloud auth application-default login
python demo_hydra_e2e_mock.py RH-01234567
```

### Use Anthropic Claude
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
python demo_hydra_e2e_mock.py RH-01234567
```

### Use Real Hydra API
```bash
export HYDRA_API_KEY="your-api-key"
python demo_hydra_e2e.py 01234567  # Real case number
```

---

## 📊 Example Output

```
[STEP 3] Selecting relevant files (with LLM)...
    ✅ Selected 25 files
    LLM tokens: 2048 in, 256 out

[STEP 4] Analyzing data (ML classification)...
    ✅ Analysis complete
    Files analyzed: 21
    YAML errors detected: 12
    Log files processed: 8

[STEP 5] Building chronology (timeline/DAG)...
    ✅ Chronology built
    Events in timeline: 158

[STEP 6] Performing RCA (root cause analysis with LLM)...
    ✅ RCA complete
    LLM tokens: 12533 in, 4096 out
    Cost: $0.06
```

---

## 🛠️ Customize Queries

Edit the demo file to change what's being analyzed:

**File Selection Query (Step 3):**
```python
query="Your custom issue query here"
```

**RCA Query (Step 6):**
```python
query="Your RCA question here"
```

---

## 📚 Documentation

| File | Purpose |
|------|---------|
| `HYDRA_INTEGRATION_SUMMARY.md` | Complete technical details |
| `HYDRA_DEMO_GUIDE.md` | Full usage guide |
| `QUICK_START.md` | This file (quick reference) |
| `demo_hydra_e2e.py` | Real Hydra API (production) |
| `demo_hydra_e2e_mock.py` | Mock demo (testing) |

---

## ⏱️ Expected Runtime

- **Mock demo:** 5-10 minutes
  - File selection: 10s
  - Analysis: 30s
  - RCA: 30-50s
  
- **Real Hydra:** Add 1-2 min for download

---

## 🆘 Troubleshooting

**"Prashanth dump not found"**
→ Demo automatically falls back to small test fixture. That's fine!

**"LLM error"**
→ Check environment variable:
```bash
echo $GCP_PROJECT_ID
echo $ANTHROPIC_API_KEY
```

**"Results folder not created"**
→ Check write permissions in current directory

---

## 🚀 Next Steps

1. Run the demo
2. Review generated JSON files
3. Customize queries for your needs
4. Integrate into your workflow

---

## 📖 Full Docs

See `HYDRA_DEMO_GUIDE.md` for:
- Architecture overview
- All output file formats
- Customization options
- Integration patterns

