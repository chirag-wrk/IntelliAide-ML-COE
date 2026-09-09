"""Shared test fixtures for intelliaide tests."""
import json
import tempfile
from pathlib import Path

import pytest

from intelliaide.config import IntelliAideConfig
from intelliaide.session import AnalysisSession


@pytest.fixture
def tmp_workspace(tmp_path):
    """Temporary workspace directory for test sessions."""
    return tmp_path / "workspace"


@pytest.fixture
def sample_config(tmp_path):
    """Sample IntelliAideConfig from a minimal config file."""
    config_data = {
        "use_llm_file_selection": True,
        "file_selection_only": False,
        "exit_after_analysis": False,
        "quiet": True,
        "always_include_kubelet_files": False,
        "must_gather_docs_dir": "DataSource",
        "must_gather_base_dir": "",
        "claude": {
            "api_key": "test-key-not-real",
            "api_url": "https://api.anthropic.com",
            "model_id": "claude-sonnet-4@20250514",
            "max_tokens": 16384,
            "verify_ssl": True,
            "endpoint_pattern": "",
            "custom_gateway": False,
            "price_per_1m_input_tokens": 3.0,
            "price_per_1m_output_tokens": 15.0,
        },
        "agent": {
            "max_iterations": 25,
            "max_deepening_rounds": 3,
        },
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))
    return IntelliAideConfig.from_file(config_file)


@pytest.fixture
def session(tmp_workspace):
    """AnalysisSession in a temp workspace."""
    return AnalysisSession(workspace=tmp_workspace)
