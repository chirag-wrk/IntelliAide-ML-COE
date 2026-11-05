# IntelliAide v1-library-scaffold - Implementation Status & Refined Test Plan

**Branch:** v1-library-scaffold  
**Date:** 2026-09-09  
**Status:** Library structure complete, basic tests implemented, ready for comprehensive testing

---

## Executive Summary

### What's Completed ✅

The **library conversion is structurally complete**:
- ✅ Package structure (`src/intelliaide/`)
- ✅ All 8 top-level APIs implemented
- ✅ Multi-LLM provider layer (Vertex, Anthropic, REST, Custom Gateway)
- ✅ Modular subpackages (orchestrator, selection, analysis, ml, llm, export)
- ✅ Configuration & session management
- ✅ Resource bundling (Config, DataSource)
- ✅ Basic unit tests (488 lines across 7 test files)
- ✅ Build system (pyproject.toml + Makefile + GitHub Actions)
- ✅ Multi-arch CI (x86_64 + aarch64 verification)

### What Needs Testing 🔴

- ❌ **Integration tests** - Module interactions not tested
- ❌ **E2E tests** - No full workflow tests with real must-gather
- ❌ **API endpoint tests** - FastAPI server not tested
- ❌ **Performance tests** - Compression ratio & cost optimization not verified
- ❌ **Multi-LLM tests** - Providers exist but not tested with real/mocked calls
- ❌ **Pen Drive use cases** - Independent module calling not verified

---

## Detailed Analysis

### 1. Package Structure (✅ Complete)

```
src/intelliaide/
├── __init__.py                      # 47 lines - exports all APIs
├── config.py                        # Config class
├── session.py                       # Session management
├── paths.py                         # Resource path resolution
├── api_*.py (8 files)              # Top-level API wrappers
├── orchestrator/                    # ReAct agent
│   ├── agent.py
│   ├── tools.py
│   └── prompts.py
├── selection/                       # File selector
│   └── file_selector.py
├── analysis/                        # Data analysis
│   ├── data_analyzer.py
│   └── yaml_rca.py
├── ml/                              # ML classification
│   ├── yaml_classification.py
│   ├── log_classification.py
│   └── benchmark.py
├── llm/                             # Multi-LLM support
│   ├── auth.py
│   ├── rca.py
│   └── providers/
├── export/                          # PDF/Word/DAG export
│   ├── doc_export.py
│   ├── causal_dag.py
│   └── utils.py
└── resources/                       # Bundled resources
    ├── config/
    └── datasource/
```

**Total:** ~18,648 lines of library code

---

### 2. Public API (✅ Complete)

All symbols exported in `intelliaide.__all__`:

| Function / class | File / module | Status |
|----------|------|--------|
| `AnalysisSession` | session.py | ✅ Implemented |
| `IntelliAideConfig` | config.py | ✅ Implemented |
| `select_files()` | api_select_files.py | ✅ Implemented |
| `ml_compression()` / `analyze_data()` | api_analyze_data.py | ✅ Implemented |
| `chain_of_events()` | api_chain_of_events.py | ✅ Implemented |
| `build_coe_chronology()` | api_build_coe_chronology.py | ✅ Implemented — writes **JSON + HTML** always |
| `export_coe_chronology_html()` | coe/html_report.py | ✅ Implemented — regenerate HTML from COE JSON |
| `perform_rca()` | api_perform_rca.py | ✅ Implemented |
| `generate_causal_dag()` | api_generate_causal_dag.py | ✅ Implemented |
| `run()` | api_run.py | ✅ Implemented |
| `continue_with_feedback()` | api_run.py | ✅ Implemented |
| `check_llm_availability()` | api_check_llm.py | ✅ Implemented |
| `validate_token_budget()` | api_validate_token_budget.py | ✅ Implemented |
| `HydraClient`, `HydraAPIError`, `download_must_gather_from_case()` | hydra_client.py | ✅ Implemented |

**How to call each symbol:** [Version_V1/INTELLIAIDE_TECHNICAL_DOCUMENTATION.md](Version_V1/INTELLIAIDE_TECHNICAL_DOCUMENTATION.md) §3–§4.

---

### 3. Configuration & Session (✅ Complete)

**IntelliAideConfig:**
- ✅ Load from file (`from_file()`)
- ✅ Load from dict (`from_dict()`)
- ✅ Load from defaults (`from_defaults()`)
- ✅ Multi-LLM properties (api_key, api_url, model_id, etc.)
- ✅ Behavior flags (quiet, use_llm_file_selection, etc.)

**AnalysisSession:**
- ✅ Workspace management
- ✅ Session ID generation
- ✅ Results directory
- ✅ Memory persistence (save/load)
- ✅ Cleanup

---

### 4. Multi-LLM Provider Layer (✅ Complete)

**Providers implemented:**
- ✅ `VertexProvider` - GCP Vertex AI with ADC
- ✅ `AnthropicProvider` - Anthropic direct API
- ✅ `RESTProvider` - Custom REST endpoint
- ✅ `CustomGatewayProvider` - Red Hat internal gateway

**Provider detection:**
- ✅ `detect_provider()` - Auto-detect based on config
- ✅ `register_provider()` - Register custom providers
- ✅ `get_provider()` - Retrieve registered provider

---

### 5. Existing Tests (⚠️ Basic Coverage)

**Test Files (488 lines total):**

| File | Lines | Coverage |
|------|-------|----------|
| `test_imports.py` | ~60 | All imports work |
| `test_config.py` | ~139 | Config loading & properties |
| `test_session.py` | ~97 | Session lifecycle |
| `test_llm_auth.py` | ~103 | Provider detection & registration |
| `test_ml.py` | ~13 | ML function imports only |
| `test_paths.py` | ~35 | Resource path resolution |
| `conftest.py` | ~54 | Shared fixtures |

**Test Coverage Analysis:**
- ✅ **Unit tests:** Config, Session, LLM auth basics
- ❌ **Integration tests:** None
- ❌ **E2E tests:** None
- ❌ **API tests:** None
- ❌ **Performance tests:** None

**Estimated Coverage:** ~15% (basic imports & config only)

---

### 6. Build System (✅ Complete)

**pyproject.toml:**
- ✅ Package metadata (name, version, description)
- ✅ Dependencies (requests, PyYAML, google-auth, drain3, odfpy)
- ✅ Optional dependencies ([export], [api], [k8s], [all])
- ✅ Build backend (hatchling)
- ✅ PEP 8 tooling (ruff, black, isort)

**Makefile:**
- ✅ `make install` - Install in editable mode
- ✅ `make lint` - Run ruff checks
- ✅ `make test` - Run pytest
- ✅ `make build` - Build wheel
- ✅ `make clean` - Clean build artifacts

**GitHub Actions CI:**
- ✅ Lint job (ruff check + format)
- ✅ Test job (Python 3.11 & 3.12)
- ✅ Build wheel job
- ✅ Verify aarch64 job (Docker + QEMU)

---

## What's Missing (Test Gaps)

### Critical Gaps 🔴

1. **No integration tests** - Modules are tested in isolation, not together
2. **No E2E tests** - Full workflow never tested end-to-end
3. **No real must-gather fixtures** - Tests use minimal/no fixtures
4. **No mocked LLM responses** - LLM calls not tested
5. **No API endpoint tests** - FastAPI server (api.py) not tested
6. **No performance validation** - 200x compression ratio not verified
7. **No Pen Drive use cases** - Independent API calls not validated

### Medium Gaps 🟡

8. **Limited ML tests** - Only import checks, no actual classification tests
9. **No orchestrator tests** - ReAct loop not tested
10. **No export tests** - PDF/Word/DAG generation not tested
11. **No error handling tests** - Edge cases not covered
12. **No multi-arch wheel testing** - CI exists but not executed locally

---

## Refined Test Plan

### Phase 1: Must-Gather Fixtures (1-2 days)

**Objective:** Create test fixtures for realistic testing

**Tasks:**
1. Create 3 sanitized must-gather bundles:
   - **Small:** 50 files (10 YAML, 20 logs, 20 events)
   - **Medium:** 500 files (representative subset)
   - **Large:** 2000+ files (anonymized real must-gather)

2. Create mock LLM response fixtures:
   - `rca_pod_crash.json`
   - `rca_node_notready.json`
   - `chronology_events.json`
   - `file_selection_response.json`

3. Store in `tests/fixtures/`:
   ```
   tests/fixtures/
   ├── must_gather/
   │   ├── small/
   │   ├── medium/
   │   └── large/
   └── llm_responses/
       ├── rca_*.json
       └── chronology_*.json
   ```

**Acceptance:** Fixtures available for all subsequent tests

---

### Phase 2: Integration Tests (3-4 days)

**Objective:** Test module interactions without full E2E

**Test Files to Create:**

#### `tests/integration/test_select_files_integration.py`
```python
class TestSelectFilesIntegration:
    def test_select_files_small_must_gather(self, session, config, small_mg):
        """Select files from small must-gather"""
        result = intelliaide.select_files(
            session=session,
            query="Pod failures",
            must_gather_root=small_mg,
            config=config
        )
        assert 'files' in result
        assert len(result['files']) > 0
        
    def test_select_files_respects_token_budget(self):
        """File selection stays within token budget"""
```

#### `tests/integration/test_analyze_data_integration.py`
```python
class TestAnalyzeDataIntegration:
    def test_analyze_yaml_files(self, session, config, yaml_files):
        """Analyze YAML files and extract anomalies"""
        result = intelliaide.analyze_data(
            session=session,
            files=yaml_files,
            config=config
        )
        assert 'yaml_anomalies' in result
        assert 'compression_ratio' in result
        
    def test_ml_runs_without_llm(self, session, yaml_files):
        """ML classifiers run independently (no LLM calls)"""
```

#### `tests/integration/test_chain_of_events_integration.py`
```python
class TestChainOfEventsIntegration:
    def test_build_chronology(self, session, analysis_payload):
        """Build event chronology from analysis"""
        result = intelliaide.chain_of_events(
            session=session,
            yaml_payload=analysis_payload['yaml'],
            log_entries=analysis_payload['logs']
        )
        assert 'chronology' in result
        assert len(result['events']) > 0
```

#### `tests/integration/test_perform_rca_integration.py`
```python
class TestPerformRCAIntegration:
    def test_rca_with_mocked_llm(self, session, config, analysis, mock_llm):
        """RCA generation with mocked LLM"""
        result = intelliaide.perform_rca(
            session=session,
            analysis=analysis,
            query="Why are pods failing?",
            config=config
        )
        assert 'root_cause' in result
        assert 'recommendations' in result
```

#### `tests/integration/test_multi_llm_providers.py`
```python
class TestMultiLLMProviders:
    def test_vertex_provider_endpoint(self):
        """Vertex provider resolves correct endpoint"""
        
    def test_anthropic_provider_endpoint(self):
        """Anthropic provider resolves correct endpoint"""
        
    def test_rest_provider_endpoint(self):
        """REST provider resolves custom endpoint"""
        
    def test_provider_failover(self):
        """Graceful handling when provider fails"""
```

**Total:** 5 integration test files, ~30-40 test cases

**Acceptance:** All integration tests pass, modules work together

---

### Phase 3: End-to-End Tests (3-4 days)

**Objective:** Test complete workflows with real must-gather data

**Test Files to Create:**

#### `tests/e2e/test_full_workflow.py`
```python
class TestFullWorkflow:
    def test_small_must_gather_workflow(self, session, config, small_mg, mock_llm):
        """Complete workflow with 50-file must-gather"""
        result = intelliaide.run(
            session=session,
            user_query="Pod CrashLoopBackOff in namespace test",
            must_gather_root=small_mg,
            config=config
        )
        
        assert result['status'] == 'completed'
        assert 'root_cause' in result
        assert 'recommendations' in result
        assert len(result['files_analyzed']) > 0
        assert result['compression_ratio'] > 100
        
    def test_medium_must_gather_workflow(self):
        """Complete workflow with 500-file must-gather"""
        
    def test_large_must_gather_workflow(self):
        """Complete workflow with 2000+ file must-gather"""
```

#### `tests/e2e/test_independent_stages.py`
```python
class TestIndependentStages:
    def test_call_each_stage_independently(self, session, config, medium_mg, mock_llm):
        """
        Pen Drive use case: call each stage separately
        """
        # Stage 1
        files = intelliaide.select_files(
            session, query="Node failures", 
            must_gather_root=medium_mg, config=config
        )
        assert len(files) > 0
        
        # Stage 2
        analysis = intelliaide.analyze_data(session, files=files, config=config)
        assert 'yaml_anomalies' in analysis
        
        # Stage 3
        events = intelliaide.chain_of_events(
            session, yaml_payload=analysis['yaml'], 
            log_entries=analysis['logs']
        )
        assert len(events) > 0
        
        # Stage 4
        rca = intelliaide.perform_rca(
            session, analysis=analysis, query="Node failures", config=config
        )
        assert 'root_cause' in rca
        
    def test_stages_in_different_order(self):
        """Stages can be called in non-standard order"""
```

#### `tests/e2e/test_pen_drive_scenarios.py`
```python
class TestPenDriveScenarios:
    def test_pip_install_import(self):
        """Verify pip install + import works"""
        # Assumes wheel is built
        import intelliaide
        assert intelliaide.__version__ == "0.1.0"
        
    def test_offline_config(self):
        """Pen Drive offline LLM config"""
        config = intelliaide.IntelliAideConfig.from_dict({
            'claude': {
                'api_url': 'http://localhost:8080',
                'api_key': 'offline-key'
            }
        })
        
    def test_custom_workspace(self):
        """Pen Drive custom workspace location"""
        session = intelliaide.AnalysisSession(
            workspace="/custom/pen-drive/workspace"
        )
```

**Total:** 3 E2E test files, ~15-20 test cases

**Acceptance:** Full workflows pass, Pen Drive use cases validated

---

### Phase 4: API Endpoint Tests (2-3 days)

**Objective:** Test FastAPI server endpoints

**Test Files to Create:**

#### `tests/api/test_api_endpoints.py`
```python
from fastapi.testclient import TestClient
from api import app  # Version_V1/api.py

client = TestClient(app)

class TestAPIEndpoints:
    def test_health_endpoint(self):
        """GET /api/health returns 200"""
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()['status'] == 'healthy'
        
    def test_analyze_endpoint(self, small_mg):
        """POST /api/analyze starts job"""
        response = client.post("/api/analyze", json={
            "user_query": "Pod failures",
            "must_gather_root_folder": small_mg
        })
        assert response.status_code == 200
        assert 'session_id' in response.json()
        
    def test_status_endpoint(self):
        """GET /api/status/{session_id}"""
        
    def test_results_endpoint(self):
        """GET /api/results/{session_id}"""
```

#### `tests/api/test_api_error_handling.py`
```python
class TestAPIErrorHandling:
    def test_missing_must_gather_path(self):
        """Returns 400 for missing path"""
        
    def test_invalid_session_id(self):
        """Returns 404 for invalid session"""
        
    def test_llm_timeout(self):
        """Graceful handling of LLM timeout"""
```

**Total:** 2 API test files, ~10-15 test cases

**Acceptance:** All API endpoints tested and working

---

### Phase 5: Performance Tests (2 days)

**Objective:** Validate optimization metrics

**Test Files to Create:**

#### `tests/performance/test_compression.py`
```python
class TestCompression:
    def test_compression_ratio_small(self, small_mg):
        """Small must-gather achieves > 100x compression"""
        
    def test_compression_ratio_large(self, large_mg):
        """Large must-gather achieves > 200x compression"""
        
    def test_token_budget_compliance(self):
        """Stays within LLM context window"""
```

#### `tests/performance/test_execution_time.py`
```python
class TestExecutionTime:
    def test_small_under_2min(self, small_mg, benchmark):
        """Small must-gather completes in < 2 min"""
        
    def test_medium_under_3min(self, medium_mg, benchmark):
        """Medium must-gather completes in < 3 min"""
```

**Total:** 2 performance test files, ~8-10 test cases

**Acceptance:** Performance targets met (200x compression, <5 min for large)

---

### Phase 6: Multi-Architecture Tests (1-2 days)

**Objective:** Verify x86_64 and aarch64 wheels

**Test Files to Create:**

#### `tests/arch/test_wheel_builds.py`
```python
class TestWheelBuilds:
    def test_x86_64_wheel_builds(self):
        """x86_64 wheel builds successfully"""
        
    def test_aarch64_wheel_builds(self):
        """aarch64 wheel builds successfully"""
        
    def test_wheel_installs(self):
        """Wheel installs via pip"""
        
    def test_all_imports_work(self):
        """All modules import after wheel install"""
```

**Total:** 1 arch test file, ~6-8 test cases

**Acceptance:** Both architectures build and install successfully

---

## Test Execution Plan

### Week 1: Fixtures + Integration Tests
- **Day 1-2:** Create must-gather fixtures and mock LLM responses
- **Day 3-4:** Write integration tests (select_files, analyze_data)
- **Day 5:** Write integration tests (chain_of_events, perform_rca, multi-LLM)

### Week 2: E2E + API Tests
- **Day 1-2:** Write E2E tests (full workflow, independent stages)
- **Day 3:** Write E2E tests (Pen Drive scenarios)
- **Day 4-5:** Write API endpoint tests

### Week 3: Performance + Multi-Arch + Documentation
- **Day 1:** Write performance tests
- **Day 2:** Write multi-arch tests
- **Day 3:** Run full test suite, fix failures
- **Day 4:** Measure coverage, fill gaps
- **Day 5:** Documentation + final validation

---

## Test Infrastructure Setup

### Install Test Dependencies

Create `requirements-test.txt`:
```txt
# Testing framework
pytest>=7.4.0
pytest-cov>=4.1.0
pytest-asyncio>=0.21.0
pytest-mock>=3.11.0
pytest-xdist>=3.3.0

# API testing
httpx>=0.24.0
fastapi[all]>=0.109.0

# Mocking
responses>=0.23.0
freezegun>=1.2.2

# Performance
pytest-benchmark>=4.0.0

# Coverage
coverage[toml]>=7.3.0
pytest-html>=3.2.0
```

Install:
```bash
pip install -r requirements-test.txt
```

### Update conftest.py

Add fixtures for must-gather and mock LLM:
```python
@pytest.fixture
def small_must_gather(tmp_path):
    """Small 50-file must-gather fixture"""
    # Create minimal structure
    
@pytest.fixture
def mock_llm_response():
    """Mock LLM API response"""
    
@pytest.fixture
def mock_llm(monkeypatch, mock_llm_response):
    """Patch LLM calls to return mock response"""
```

---

## Success Criteria

### Test Completion Checklist

- [ ] **Phase 1:** Must-gather fixtures created (small, medium, large)
- [ ] **Phase 2:** 5 integration test files, ~30-40 test cases passing
- [ ] **Phase 3:** 3 E2E test files, ~15-20 test cases passing
- [ ] **Phase 4:** 2 API test files, ~10-15 test cases passing
- [ ] **Phase 5:** 2 performance test files, metrics validated
- [ ] **Phase 6:** 1 arch test file, multi-arch verified

### Quality Gates

| Metric | Target | Current | Status |
|--------|--------|---------|--------|
| **Code Coverage** | ≥ 80% | ~15% | 🔴 |
| **Integration Tests** | All critical paths | 0 | 🔴 |
| **E2E Tests** | 3+ workflows | 0 | 🔴 |
| **API Coverage** | 100% endpoints | 0% | 🔴 |
| **Performance** | 200x compression | Not tested | 🔴 |
| **Multi-Arch** | x86_64 + aarch64 | CI only | 🟡 |
| **Pen Drive Use Cases** | All scenarios | Not tested | 🔴 |

### Final Deliverables

1. **Test Suite:**
   - ~80-100 test cases
   - 80%+ code coverage
   - All phases complete

2. **Documentation:**
   - Test execution guide
   - CI/CD setup guide
   - Known limitations

3. **Build Artifacts:**
   - x86_64 wheel
   - aarch64 wheel
   - Test coverage report

---

## Quick Start - Run Existing Tests

```bash
# Install in editable mode
make install

# Install test dependencies
pip install pytest pytest-cov

# Run existing tests
make test

# Run with coverage
pytest tests/ -v --cov=src/intelliaide --cov-report=html

# Open coverage report
open htmlcov/index.html
```

**Expected Result:** All 7 existing test files should pass (~20-25 test cases)

---

## Next Immediate Steps

1. **Run existing tests to establish baseline:**
   ```bash
   make install
   pip install pytest pytest-cov
   make test
   ```

2. **Create fixtures directory:**
   ```bash
   mkdir -p tests/fixtures/must_gather/{small,medium,large}
   mkdir -p tests/fixtures/llm_responses
   ```

3. **Start Phase 1: Create small must-gather fixture**
   - 10 pod YAML files
   - 20 log files
   - 20 event files

4. **Write first integration test:**
   - `tests/integration/test_select_files_integration.py`

---

## Estimated Effort

| Phase | Tasks | Estimated Time |
|-------|-------|----------------|
| Phase 1 | Fixtures | 1-2 days |
| Phase 2 | Integration tests | 3-4 days |
| Phase 3 | E2E tests | 3-4 days |
| Phase 4 | API tests | 2-3 days |
| Phase 5 | Performance tests | 2 days |
| Phase 6 | Multi-arch tests | 1-2 days |
| **Total** | | **12-17 days (2.5-3.5 weeks)** |

---

## Risk Assessment

### High Risk 🔴
1. **No must-gather fixtures** - Blocks all realistic testing
2. **No mocked LLM layer** - Tests will fail without real LLM access
3. **Large codebase (~18K lines)** - High test writing effort

### Medium Risk 🟡
4. **ML classification complexity** - drain3 behavior may be hard to test
5. **Multi-arch CI** - May need special runners
6. **Performance baselines unknown** - Don't know if 200x is achievable

### Mitigations ✅
- Start with small fixtures (Phase 1 priority)
- Mock LLM at HTTP layer (easier than code mocking)
- Focus on critical path tests first (80/20 rule)
- Use existing GitHub Actions for multi-arch (already set up)

---

## Summary

**✅ What's Done:**
- Library structure complete (~18K lines)
- All 9 APIs implemented
- Multi-LLM providers ready
- Basic tests (15% coverage)
- Build system + CI ready

**🔴 What's Needed:**
- Must-gather test fixtures
- Integration tests (module interactions)
- E2E tests (full workflows)
- API endpoint tests
- Performance validation
- 80%+ code coverage

**⏰ Timeline:**
- **3 weeks** to complete full test suite
- **Week 1:** Fixtures + Integration
- **Week 2:** E2E + API
- **Week 3:** Performance + Multi-Arch + Validation

**🎯 Next Step:**
Run `make test` to validate existing tests, then start Phase 1 (create fixtures).
