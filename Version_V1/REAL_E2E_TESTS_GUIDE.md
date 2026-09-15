# Real E2E Tests Guide - Day 5 Implementation

**Status:** ✅ READY TO RUN  
**Tests Created:** 8 (4 + 2 + 2)  
**Test Files:** 3  
**Real Components:** Vertex AI + Prashanth dump + ML  

---

## **Quick Start**

### **Prerequisites**

1. **GCP Project ID**
   ```bash
   export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
   ```

2. **Google Cloud Authentication**
   ```bash
   gcloud auth application-default login
   ```

3. **Prashanth Dump Location**
   ```
   /home/skini/Intelliaide/must-gather-Prashanth-Testcase-failure
   ```

4. **Python Dependencies** (should already be installed)
   ```bash
   pip install requests google-cloud-aiplatform
   ```

---

## **Test Files Created**

### **1. test_real_e2e_full_pipeline.py** (4 tests)
- Test 1: Pod issues
- Test 2: Network issues
- Test 3: Storage issues
- Test 4: Operator degradation

**Command:**
```bash
pytest tests/integration/test_real_e2e_full_pipeline.py -v -m real_llm
```

### **2. test_hydra_real_workflow.py** (2 tests)
- Test 5: Case number workflow
- Test 6: Local vs case number consistency

**Command:**
```bash
pytest tests/integration/test_hydra_real_workflow.py -v -m real_llm
```

### **3. test_real_world_scenarios.py** (2 tests)
- Test 7: Large file set analysis
- Test 8: Detect multiple issues

**Command:**
```bash
pytest tests/integration/test_real_world_scenarios.py -v -m real_llm
```

---

## **Running Tests**

### **Option 1: Run All Real E2E Tests**
```bash
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1

export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
export PYTHONPATH=/home/skini/Intelliaide/v1-library-scaffold/Version_V1/src:$PYTHONPATH

pytest tests/integration/test_real_e2e_full_pipeline.py \
        tests/integration/test_hydra_real_workflow.py \
        tests/integration/test_real_world_scenarios.py \
        -v -m real_llm --tb=short
```

### **Option 2: Run Full Pipeline Tests Only**
```bash
pytest tests/integration/test_real_e2e_full_pipeline.py -v -m real_llm
```

### **Option 3: Run Hydra Workflow Tests Only**
```bash
pytest tests/integration/test_hydra_real_workflow.py -v -m real_llm
```

### **Option 4: Run Real-World Scenarios Only**
```bash
pytest tests/integration/test_real_world_scenarios.py -v -m real_llm
```

### **Option 5: Run Single Test**
```bash
# Run just the pod issues test
pytest tests/integration/test_real_e2e_full_pipeline.py::TestRealE2EFullPipeline::test_complete_pipeline_pod_issues_real_llm -v -m real_llm

# Run just the case number test
pytest tests/integration/test_hydra_real_workflow.py::TestHydraRealWorkflow::test_case_number_workflow_real_llm -v -m real_llm
```

### **Option 6: Run with Coverage Report**
```bash
pytest tests/integration/test_real_e2e_full_pipeline.py \
        tests/integration/test_hydra_real_workflow.py \
        tests/integration/test_real_world_scenarios.py \
        -v -m real_llm \
        --cov=src/intelliaide \
        --cov-report=html
```

---

## **What Each Test Does**

### **Test 1: Pod Issues (test_real_e2e_full_pipeline.py)**
```
Full Pipeline: select_files → analyze_data → chain_of_events → perform_rca

REAL components:
  ✅ Vertex AI LLM for file selection
  ✅ Prashanth must-gather dump (3,099 files)
  ✅ ML classification (Drain3) on real data
  ✅ Vertex AI LLM for RCA generation

Measures: Time, tokens used, file selection quality
```

### **Test 2: Network Issues (test_real_e2e_full_pipeline.py)**
```
Same pipeline, different problem category
Tests that diverse file selection patterns work with real LLM
```

### **Test 3: Storage Issues (test_real_e2e_full_pipeline.py)**
```
Same pipeline, storage problem category
Tests storage-specific file selection
```

### **Test 4: Operator Degradation (test_real_e2e_full_pipeline.py)**
```
Same pipeline, operator monitoring
Tests operator status file analysis
```

### **Test 5: Case Number Workflow (test_hydra_real_workflow.py)**
```
Workflow: select_files(case_number) → analyze_data(case_number) → perform_rca

Hydra API: MOCKED (returns Prashanth path)
LLM: REAL (Vertex AI)

Validates that case_number parameter works end-to-end
```

### **Test 6: Consistency Check (test_hydra_real_workflow.py)**
```
Compare two workflows:
  Workflow 1: must_gather_path="/path/to/dump"
  Workflow 2: case_number="01234567" (mocked to same path)

Should produce identical or very similar results
```

### **Test 7: Large File Set (test_real_world_scenarios.py)**
```
Comprehensive query asking about "all infrastructure issues"

REAL components:
  ✅ Real LLM selects 20-50+ files
  ✅ Real ML analyzes all selected files
  ✅ Real LLM generates comprehensive RCA

Measures: Performance, scaling, token usage, cost
```

### **Test 8: Multiple Issues (test_real_world_scenarios.py)**
```
Comprehensive problem detection

Query asks LLM to identify:
  - Pod failures
  - Network issues
  - Storage issues
  - Operator degradation
  - Compute node issues

Tests breadth of analysis capability
```

---

## **Expected Behavior**

### **Successful Test Output**

```
TEST 1: FULL PIPELINE - POD ISSUES
================================================================================
[REAL LLM] Vertex AI project: https://us-central1-aiplatform.googleapis.com/...
[REAL DUMP] Source: /home/skini/Intelliaide/must-gather-Prashanth-Testcase-failure/...
[QUERY] Pod CrashLoopBackOff errors in cluster

[STEP 1] Selecting files with REAL Vertex AI...
[RESULT] Selected 15 files in 3.2s
[TOKENS] Input: 2450, Output: 480

[STEP 2] Analyzing data with ML classification...
[RESULT] Analyzed 15 files in 1.8s

[STEP 3] Building chronology from analysis...
[RESULT] 42 events in timeline (0.3s)

[STEP 4] Generating RCA with REAL Vertex AI...
[RESULT] RCA generated in 4.1s

[SUMMARY] Complete pipeline in 9.4s
  - File selection: 3.2s
  - Analysis: 1.8s
  - Chronology: 0.3s
  - RCA: 4.1s
================================================================================
```

### **Token Usage**

Example from pod issues test:
- File selection: 2,450 input + 480 output
- RCA generation: 3,200 input + 650 output
- Total: ~7,000 tokens per test
- Cost: ~$0.10 per test

### **Typical Timing**

| Test | Time | Tokens |
|------|------|--------|
| Pod issues | 9-12s | 7-8K |
| Network issues | 10-13s | 7-8K |
| Storage issues | 9-11s | 7-8K |
| Operators | 10-14s | 8-10K |
| Case number | 15-20s | 15-20K |
| Consistency | 20-30s | 20-30K |
| Large files | 20-30s | 20-30K |
| Multiple issues | 15-20s | 15-20K |
| **TOTAL** | **90-150s** | **90-120K** |

**Total estimated cost:** $1.00-$2.00 for all 8 tests

---

## **Running Tests: Step-by-Step**

### **Step 1: Set Environment**
```bash
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1

export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
export PYTHONPATH=$(pwd)/src:$PYTHONPATH
```

### **Step 2: Verify Credentials**
```bash
gcloud auth list
# Should show: application-default login is authorized

gcloud config list --property=project
# Should show: itpc-ca-b69e82dfde
```

### **Step 3: Run Tests**
```bash
# Run all 8 tests
pytest tests/integration/test_real_e2e_full_pipeline.py \
        tests/integration/test_hydra_real_workflow.py \
        tests/integration/test_real_world_scenarios.py \
        -v -m real_llm
```

### **Step 4: Check Results**
```
Output will show:
  - ✅ or PASSED for successful tests
  - ❌ or FAILED with error details
  - Each test prints detailed logs with timings and token counts
```

---

## **Troubleshooting**

### **Problem: GCP_PROJECT_ID not set**
```bash
Error: GCP_PROJECT_ID required for real LLM tests
Solution: export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
```

### **Problem: gcloud authentication failed**
```bash
Error: Could not authenticate with gcloud
Solution:
  gcloud auth login
  gcloud config set project itpc-ca-b69e82dfde
```

### **Problem: Prashanth dump not found**
```bash
Error: Prashanth dump not found
Solution: Check path exists
  ls /home/skini/Intelliaide/must-gather-Prashanth-Testcase-failure/
```

### **Problem: Vertex AI API rate limited**
```bash
Error: Quota exceeded for quota metric 'GenerativeContentAPIs'
Solution: Wait 60 seconds and retry, or run tests serially with:
  pytest ... -n 0  # Disable parallelization
```

### **Problem: Out of memory**
```bash
Error: MemoryError
Solution: 
  - Close other applications
  - Run tests one at a time instead of all together
  - Use: pytest ... tests/integration/test_real_e2e_full_pipeline.py::...::test_name -v
```

---

## **Interpreting Results**

### **Good Signs**
- ✅ Tests complete without errors
- ✅ Token counts > 0 (proves real LLM was called)
- ✅ File selection returns diverse files
- ✅ Analysis completes in < 2 minutes
- ✅ RCA contains meaningful text (not placeholder)
- ✅ Chronology events detected
- ✅ Tests print detailed logs

### **Warning Signs**
- ⚠️ Token count = 0 (no LLM call happened)
- ⚠️ No files selected
- ⚠️ Test completes in < 1 second (too fast, likely mocked)
- ⚠️ RCA is empty or generic
- ⚠️ Analysis has no results

### **When Tests Skip**
```
SKIPPED: GCP_PROJECT_ID required for real LLM tests
```
This is normal - just set environment variable and retry.

---

## **Next Steps After Tests Pass**

1. **Review test output** - Check token usage and performance
2. **Measure coverage** - Run with `--cov` to see coverage improvement
3. **Analyze results** - Look at selected files and RCA quality
4. **Update report** - Document Day 5 completion
5. **Plan Day 6** - Continue with E2E independent stages

---

## **Quick Reference: All Commands**

```bash
# Setup
export GCP_PROJECT_ID="itpc-ca-b69e82dfde"
cd /home/skini/Intelliaide/v1-library-scaffold/Version_V1

# Run all 8 real E2E tests
pytest tests/integration/test_real_e2e_full_pipeline.py \
        tests/integration/test_hydra_real_workflow.py \
        tests/integration/test_real_world_scenarios.py \
        -v -m real_llm

# Run with coverage
pytest tests/integration/test_real_e2e_full_pipeline.py \
        tests/integration/test_hydra_real_workflow.py \
        tests/integration/test_real_world_scenarios.py \
        -v -m real_llm --cov=src/intelliaide --cov-report=html

# View coverage
xdg-open htmlcov/index.html

# Run single test
pytest tests/integration/test_real_e2e_full_pipeline.py::TestRealE2EFullPipeline::test_complete_pipeline_pod_issues_real_llm -v

# Run tests serially (if memory issues)
pytest tests/integration/test_real_e2e_full_pipeline.py -v -m real_llm -n 0
```

---

**Ready to run!** 🚀

Just execute the commands above and watch the tests validate IntelliAide with real LLM and real must-gather data.
