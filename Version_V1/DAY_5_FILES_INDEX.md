# Day 5 - Real E2E Tests - Files Index

## 🎯 Start Here

1. **Quick Start:** Read [`RUN_REAL_TESTS.txt`](RUN_REAL_TESTS.txt) (3 min)
2. **All Commands:** See [`COMMANDS.txt`](COMMANDS.txt) (5 min)
3. **Run Tests:** Execute [`./run_real_e2e_tests.sh all`](run_real_e2e_tests.sh)

---

## 📁 Test Files (3 files)

### 1. `tests/integration/test_real_e2e_full_pipeline.py` (394 lines)

**4 Full Pipeline E2E Tests**

Tests the complete IntelliAide pipeline with real Vertex AI LLM:

- **Test 1: Pod Issues** - Pod CrashLoopBackOff errors
- **Test 2: Network Issues** - Network connectivity failures
- **Test 3: Storage Issues** - PersistentVolume mount failures
- **Test 4: Operator Issues** - Cluster operator degradation

Each test runs: `select_files` → `analyze_data` → `chain_of_events` → `perform_rca`

**Real Components:**
- Real Vertex AI LLM (Claude 3.5 Sonnet)
- Real Prashanth dump (3,099 YAML files)
- Real ML classification (Drain3)
- Real chronology building
- Real RCA generation

**Usage:**
```bash
# Run all 4
pytest tests/integration/test_real_e2e_full_pipeline.py -v -m real_llm

# Run single test
pytest tests/integration/test_real_e2e_full_pipeline.py::TestRealE2EFullPipeline::test_complete_pipeline_pod_issues_real_llm -v
```

---

### 2. `tests/integration/test_hydra_real_workflow.py` (153 lines)

**2 Hydra API E2E Tests**

Tests case_number workflow with real Vertex AI LLM:

- **Test 5: Case Number Workflow** - Download + analyze using case number
- **Test 6: Consistency Check** - Local path vs case number comparison

**Real Components:**
- Real Vertex AI LLM
- Mocked Hydra API (returns Prashanth path)
- Real analysis and RCA

**Usage:**
```bash
# Run both
pytest tests/integration/test_hydra_real_workflow.py -v -m real_llm

# Run single test
pytest tests/integration/test_hydra_real_workflow.py::TestHydraRealWorkflow::test_case_number_workflow_real_llm -v
```

---

### 3. `tests/integration/test_real_world_scenarios.py` (185 lines)

**2 Real-World Scenario Tests**

Tests realistic usage patterns with performance tracking:

- **Test 7: Large File Set** - Analyze 50+ files with real LLM
- **Test 8: Multiple Issues** - Comprehensive problem detection

**Real Components:**
- Real Vertex AI LLM
- Real Prashanth dump
- Real ML classification
- Performance and cost tracking

**Usage:**
```bash
# Run both
pytest tests/integration/test_real_world_scenarios.py -v -m real_llm

# Run single test
pytest tests/integration/test_real_world_scenarios.py::TestRealWorldScenarios::test_analyze_50_selected_files_real -v
```

---

## 🛠️ Supporting Files (5 files)

### 1. `run_real_e2e_tests.sh` (Executable)

**Convenient test runner script**

Commands:
- `./run_real_e2e_tests.sh all` - Run all 8 tests
- `./run_real_e2e_tests.sh pipeline` - Run 4 pipeline tests
- `./run_real_e2e_tests.sh hydra` - Run 2 hydra tests
- `./run_real_e2e_tests.sh scenarios` - Run 2 scenario tests
- `./run_real_e2e_tests.sh coverage` - Run with coverage report
- `./run_real_e2e_tests.sh help` - Show help

---

### 2. `COMMANDS.txt`

**Complete command reference**

- Setup commands
- Running all tests (2 methods)
- Running individual tests (8 examples)
- Running by test group
- Running with coverage
- Verbose output options
- Parallel/serial execution
- Debugging commands
- Troubleshooting commands

**Use this:** When you need a specific pytest command

---

### 3. `RUN_REAL_TESTS.txt`

**Quick reference for running tests**

- Setup
- Run all 8 tests (2 methods)
- Run individual groups (3 commands)
- Run single tests
- With coverage
- Cost estimation
- Files created summary

**Use this:** For quick copy-paste commands

---

### 4. `REAL_E2E_TESTS_GUIDE.md`

**Comprehensive testing guide**

Sections:
1. Prerequisites
2. Test files overview
3. What each test does
4. Running tests (6 different methods)
5. Expected behavior and output
6. Token usage and costs
7. Troubleshooting guide
8. Interpreting results

**Use this:** For detailed understanding of how to run tests

---

### 5. `DAY_5_IMPLEMENTATION_SUMMARY.md`

**Detailed implementation summary**

Sections:
1. What was implemented
2. Supporting files created
3. Key implementation details
4. What gets tested (real components)
5. Running the tests
6. Expected performance
7. Coverage impact
8. Test status markers
9. Key features
10. Next steps

**Use this:** For complete understanding of what was built

---

## 🔧 Modified Core Files (2 files)

### 1. `src/intelliaide/api_select_files.py`

**Updated to support Vertex AI config**

Changes:
- Added `case_number` parameter (for future use)
- Detect Vertex AI config in config dictionary
- Pass `config_path` to `MustGatherFileSelector` when using Vertex AI
- Maintain backward compatibility with other LLM providers

Key method:
```python
def select_files(..., case_number: Optional[str] = None) -> Dict[str, Any]:
    # NEW: Detect if this is Vertex AI config
    is_vertex_ai = "vertex_ai" in config.raw
    
    if is_vertex_ai:
        # For Vertex AI, pass config file path for gcloud auth
        selector = MustGatherFileSelector(config_path=config_path)
    else:
        # For other providers, use traditional approach
        selector = MustGatherFileSelector(api_key=..., api_url=..., ...)
```

---

### 2. `pyproject.toml`

**Added pytest configuration**

Added markers:
```ini
[tool.pytest.ini_options]
markers = [
    "real_llm: tests that call real LLM APIs",
    "slow: slow tests that take > 30 seconds",
    "expensive: tests that cost money",
]
```

Allows:
- `pytest -m real_llm` - Run only real LLM tests
- `pytest -m slow` - Run only slow tests
- `pytest -m expensive` - Run only expensive tests

---

## 📊 Quick Statistics

| Metric | Value |
|--------|-------|
| Test Files | 3 |
| Tests Created | 8 |
| Test Lines | 732 |
| Supporting Files | 5 |
| Modified Files | 2 |
| Total Implementation | 800+ lines |
| **Execution Time** | 90-150 seconds |
| **Token Usage** | 90-120K tokens |
| **Cost** | ~$1.50 |

---

## 🚀 Execution Quick Start

```bash
# 1. Setup (one-time)
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1

# 2. Run all 8 tests
./run_real_e2e_tests.sh all

# 3. View coverage (optional)
./run_real_e2e_tests.sh coverage
xdg-open htmlcov/index.html
```

---

## 📚 Reading Order

1. **First:** `RUN_REAL_TESTS.txt` (5 min) - Get commands
2. **Second:** `COMMANDS.txt` (10 min) - Understand options
3. **Third:** `REAL_E2E_TESTS_GUIDE.md` (20 min) - Deep dive
4. **Reference:** `DAY_5_IMPLEMENTATION_SUMMARY.md` - Details

---

## ✅ Checklist Before Running Tests

- [ ] `export GCP_PROJECT_ID="itpc-ca-b69e82dfde"`
- [ ] `gcloud auth list` shows authenticated account
- [ ] `ls /home/skini/Intelliaide/must-gather-Prashanth-Testcase-failure/` shows files
- [ ] `cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1`
- [ ] `pytest --version` shows pytest is installed
- [ ] `python -c "import intelliaide"` succeeds

---

## 🎯 Success Indicators

After running tests:

- ✅ Tests report "PASSED" (not FAILED or SKIPPED)
- ✅ Token counts > 0 (proves real LLM was called)
- ✅ Output shows "Selected X files"
- ✅ Output shows "Analyzed X files"
- ✅ Output shows "X events in timeline"
- ✅ Output shows "RCA generated"
- ✅ Total execution time: 90-150 seconds
- ✅ Estimated cost reported

---

**Ready to run!** 🎉

Pick any command from `COMMANDS.txt` or `RUN_REAL_TESTS.txt` and execute!
