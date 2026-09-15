#!/bin/bash
# Run Real E2E Tests with Vertex AI and Prashanth Dump
# Usage: ./run_real_e2e_tests.sh [all|pipeline|hydra|scenarios|single]

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Setup
PROJECT_DIR="/home/skini/Intelliaide/v1-library-scaffold/Version_V1"
cd "$PROJECT_DIR"

if [ -f "$PROJECT_DIR/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "$PROJECT_DIR/.env"
    set +a
fi

export PYTHONPATH="$PROJECT_DIR/src:$PYTHONPATH"
# Vertex AI real-LLM tests (override model/region if needed):
export LLM_MODEL="${LLM_MODEL:-claude-haiku-4-5}"
export VERTEX_AI_REGION="${VERTEX_AI_REGION:-global}"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Real E2E Tests - Vertex AI + Prashanth${NC}"
echo -e "${BLUE}========================================${NC}"

# Check prerequisites
echo -e "\n${YELLOW}Checking prerequisites...${NC}"

export GCP_PROJECT_ID="${GCP_PROJECT_ID:-itpc-ca-b69e82dfde}"

if [ -z "$GCP_PROJECT_ID" ]; then
    echo -e "${RED}ERROR: GCP_PROJECT_ID not set${NC}"
    exit 1
fi

if [ -n "$GOOGLE_APPLICATION_CREDENTIALS" ] && [ ! -f "$GOOGLE_APPLICATION_CREDENTIALS" ]; then
    echo -e "${YELLOW}WARNING: GOOGLE_APPLICATION_CREDENTIALS points to missing file:${NC}"
    echo "  $GOOGLE_APPLICATION_CREDENTIALS"
    echo -e "${YELLOW}Unsetting it — will use gcloud application-default credentials instead.${NC}"
    echo "  (To use a service account, set GOOGLE_APPLICATION_CREDENTIALS to a real .json key file.)"
    unset GOOGLE_APPLICATION_CREDENTIALS
fi

if ! gcloud auth list 2>&1 | grep -q "ACTIVE"; then
    echo -e "${YELLOW}WARNING: gcloud not authenticated${NC}"
    echo "Run: gcloud auth application-default login"
elif ! gcloud auth application-default print-access-token >/dev/null 2>&1; then
    echo -e "${YELLOW}WARNING: application-default credentials missing or expired${NC}"
    echo "Run: gcloud auth application-default login"
fi

if [ ! -d "$PROJECT_DIR/must-gather-Prashanth-Testcase-failure" ]; then
    echo -e "${YELLOW}WARNING: Prashanth dump not found at expected location${NC}"
fi

echo -e "${GREEN}✓ Prerequisites checked${NC}"

# Parse command
COMMAND=${1:-all}

case $COMMAND in
    all)
        echo -e "\n${BLUE}Running ALL 8 Real E2E Tests...${NC}"
        pytest tests/integration/test_real_e2e_full_pipeline.py \
                tests/integration/test_hydra_real_workflow.py \
                tests/integration/test_real_world_scenarios.py \
                -v -m real_llm --tb=short
        ;;
    pipeline)
        echo -e "\n${BLUE}Running Full Pipeline Tests (4 tests)...${NC}"
        pytest tests/integration/test_real_e2e_full_pipeline.py \
                -v -m real_llm --tb=short
        ;;
    hydra)
        echo -e "\n${BLUE}Running Hydra Workflow Tests (2 tests)...${NC}"
        pytest tests/integration/test_hydra_real_workflow.py \
                -v -m real_llm --tb=short
        ;;
    scenarios)
        echo -e "\n${BLUE}Running Real-World Scenarios Tests (2 tests)...${NC}"
        pytest tests/integration/test_real_world_scenarios.py \
                -v -m real_llm --tb=short
        ;;
    single)
        echo -e "\n${BLUE}Running Single Test...${NC}"
        if [ -z "$2" ]; then
            echo "Usage: $0 single <test_name>"
            echo "Example: $0 single test_complete_pipeline_pod_issues_real_llm"
            exit 1
        fi
        pytest tests/integration/test_real_e2e_full_pipeline.py \
                -k "$2" -v -m real_llm --tb=short
        ;;
    coverage)
        echo -e "\n${BLUE}Running All Tests with Coverage Report...${NC}"
        pytest tests/integration/test_real_e2e_full_pipeline.py \
                tests/integration/test_hydra_real_workflow.py \
                tests/integration/test_real_world_scenarios.py \
                -v -m real_llm --tb=short \
                --cov=src/intelliaide --cov-report=html
        echo -e "\n${GREEN}Coverage report generated in htmlcov/index.html${NC}"
        ;;
    help)
        echo "Usage: $0 [all|pipeline|hydra|scenarios|single|coverage|help]"
        echo ""
        echo "Commands:"
        echo "  all       - Run all 8 real E2E tests"
        echo "  pipeline  - Run 4 full pipeline tests"
        echo "  hydra     - Run 2 Hydra workflow tests"
        echo "  scenarios - Run 2 real-world scenario tests"
        echo "  single    - Run a single test by name"
        echo "  coverage  - Run with coverage report"
        echo "  help      - Show this help message"
        echo ""
        echo "Examples:"
        echo "  $0 all"
        echo "  $0 pipeline"
        echo "  $0 single test_complete_pipeline_pod_issues_real_llm"
        ;;
    *)
        echo -e "${YELLOW}Unknown command: $COMMAND${NC}"
        echo "Use: $0 help"
        exit 1
        ;;
esac

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo -e "\n${GREEN}========================================${NC}"
    echo -e "${GREEN}✓ Tests completed successfully!${NC}"
    echo -e "${GREEN}========================================${NC}"
else
    echo -e "\n${YELLOW}========================================${NC}"
    echo -e "${YELLOW}⚠ Some tests failed or were skipped${NC}"
    echo -e "${YELLOW}========================================${NC}"
fi

exit $EXIT_CODE
