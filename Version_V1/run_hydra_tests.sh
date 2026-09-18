#!/bin/bash
# Run Hydra API Integration Tests with OAuth2
#
# Tests use placeholders for case numbers.
# When you want to test with a real case number, set:
#   export HYDRA_CASE_NUMBER="01234567"

set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "================================================================================"
echo "Hydra API Integration Tests (OAuth2 Edition)"
echo "================================================================================"
echo ""
echo "📋 Test Suite:"
echo "  ✓ Unit tests (OAuth2 initialization, no API key required)"
echo "  ✓ Download tests (OAuth2 token fetch, mocked)"
echo "  ✓ Config integration tests"
echo "  ✓ Public API exports"
echo "  ✓ Usage examples"
echo ""

# Check environment
if [ -z "$HYDRA_CASE_NUMBER" ]; then
    echo "⚠️  NOTE: Tests use placeholder 'XXXXXXXX' for case number"
    echo "   To test with a real case number, set:"
    echo "     export HYDRA_CASE_NUMBER='01234567'"
    echo ""
    CASE_NUMBER="XXXXXXXX"
else
    echo "✅ Using real case number from HYDRA_CASE_NUMBER: $HYDRA_CASE_NUMBER"
    echo ""
    CASE_NUMBER="$HYDRA_CASE_NUMBER"
fi

# Export for tests
export HYDRA_CASE_NUMBER="${HYDRA_CASE_NUMBER:-XXXXXXXX}"

# Run tests
echo "🧪 Running tests..."
echo "================================================================================"

pytest tests/integration/test_hydra_api_integration.py \
    -v \
    --tb=short \
    -s

EXIT_CODE=$?

echo ""
echo "================================================================================"
if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ All tests passed!"
else
    echo "❌ Some tests failed"
fi
echo "================================================================================"
echo ""
echo "📚 Documentation:"
echo "  - OAUTH2_AUTHENTICATION.md - OAuth2 architecture"
echo "  - ARCHITECTURAL_FIX_SUMMARY.md - What changed"
echo "  - TODAY_SUMMARY.md - Today's work"
echo ""
echo "🚀 To run with real case number:"
echo "  export HYDRA_CASE_NUMBER='01234567'"
echo "  ./run_hydra_tests.sh"
echo ""

exit $EXIT_CODE
