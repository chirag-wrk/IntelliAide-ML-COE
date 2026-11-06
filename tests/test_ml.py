"""Tests for ML modules (no LLM needed)."""
from intelliaide.ml import classify_critical_fields, analyze_logs


class TestMLImports:
    """ML pipeline functions are importable."""

    def test_classify_critical_fields_import(self):
        assert callable(classify_critical_fields)

    def test_analyze_logs_import(self):
        assert callable(analyze_logs)
