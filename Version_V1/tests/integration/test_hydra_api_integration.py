"""Integration tests for Hydra API client and case number workflow.

Tests the new workflow:
- analyze_data(case_number="12345678") downloads from Hydra API
- analyze_data(must_gather_path="/path") uses local dump
"""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest
import intelliaide
from intelliaide.hydra_client import HydraClient, HydraAPIError


class TestHydraClientUnit:
    """Unit tests for HydraClient."""

    def test_hydra_client_requires_api_key(self):
        """Test that HydraClient requires API key."""
        # Clear env var if set
        old_key = os.environ.pop("HYDRA_API_KEY", None)

        try:
            with pytest.raises(ValueError, match="Hydra API key is required"):
                HydraClient()
        finally:
            if old_key:
                os.environ["HYDRA_API_KEY"] = old_key

    def test_hydra_client_accepts_api_key(self):
        """Test HydraClient initialization with API key."""
        client = HydraClient(api_key="test-key-123")
        assert client.api_key == "test-key-123"
        assert client.api_url == "https://api.access.redhat.com/hydra"

    def test_hydra_client_accepts_env_var_api_key(self):
        """Test HydraClient uses HYDRA_API_KEY env var."""
        old_key = os.environ.get("HYDRA_API_KEY")

        try:
            os.environ["HYDRA_API_KEY"] = "env-test-key"
            client = HydraClient()
            assert client.api_key == "env-test-key"
        finally:
            if old_key:
                os.environ["HYDRA_API_KEY"] = old_key
            else:
                os.environ.pop("HYDRA_API_KEY", None)

    def test_hydra_client_custom_api_url(self):
        """Test HydraClient with custom API URL."""
        client = HydraClient(
            api_key="test-key",
            api_url="https://custom.hydra.api/v1"
        )
        assert client.api_url == "https://custom.hydra.api/v1"


class TestHydraClientDownload:
    """Test HydraClient download workflow (mocked)."""

    @patch('intelliaide.hydra_client.requests.get')
    def test_download_must_gather_success(self, mock_get, tmp_path):
        """Test successful must-gather download."""
        # Mock attachments API response
        attachments_response = Mock()
        attachments_response.status_code = 200
        attachments_response.json.return_value = [
            {
                "id": "attach-123",
                "filename": "must-gather-12345678.tar.gz",
                "download_url": "https://api.redhat.com/download/attach-123"
            }
        ]

        # Mock download response
        download_response = Mock()
        download_response.status_code = 200
        download_response.headers = {'content-length': '1024'}
        download_response.iter_content = lambda chunk_size: [b"test" * 256]

        # Setup mock to return different responses
        mock_get.side_effect = [attachments_response, download_response]

        client = HydraClient(api_key="test-key")

        with patch('intelliaide.hydra_client.tarfile.open') as mock_tarfile:
            mock_tar = MagicMock()
            mock_tarfile.return_value.__enter__.return_value = mock_tar

            result = client.download_must_gather("12345678", output_dir=str(tmp_path))

            assert str(tmp_path) in result
            mock_tar.extractall.assert_called_once()

    @patch('intelliaide.hydra_client.requests.get')
    def test_download_must_gather_no_attachments(self, mock_get):
        """Test error when case has no attachments."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = []
        mock_get.return_value = mock_response

        client = HydraClient(api_key="test-key")

        with pytest.raises(HydraAPIError, match="No attachments found"):
            client.download_must_gather("12345678")

    @patch('intelliaide.hydra_client.requests.get')
    def test_download_must_gather_no_must_gather_attachment(self, mock_get):
        """Test error when attachments don't include must-gather."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                "id": "attach-1",
                "filename": "screenshot.png",
                "download_url": "https://api.redhat.com/download/1"
            },
            {
                "id": "attach-2",
                "filename": "logs.txt",
                "download_url": "https://api.redhat.com/download/2"
            }
        ]
        mock_get.return_value = mock_response

        client = HydraClient(api_key="test-key")

        with pytest.raises(HydraAPIError, match="No must-gather attachment found"):
            client.download_must_gather("12345678")

    @patch('intelliaide.hydra_client.requests.get')
    def test_download_must_gather_api_error(self, mock_get):
        """Test error handling when API call fails."""
        mock_get.side_effect = Exception("Network error")

        client = HydraClient(api_key="test-key")

        with pytest.raises(HydraAPIError, match="Failed to get attachments"):
            client.download_must_gather("12345678")


class TestAnalyzeDataCaseNumberWorkflow:
    """Test analyze_data() with case_number parameter."""

    def test_analyze_data_requires_must_gather_path_or_case_number(self, session, sample_config):
        """Test that analyze_data requires either must_gather_path or case_number."""
        # This should work - uses legacy must_gather_base_dir if provided
        result = intelliaide.analyze_data(
            session=session,
            files=["test.yaml"],
            must_gather_base_dir="/tmp/test",
            config=sample_config
        )

        # Result may be empty but shouldn't error on missing path/case
        assert result is not None

    def test_analyze_data_rejects_both_path_and_case(self, session, sample_config):
        """Test that analyze_data rejects both must_gather_path and case_number."""
        with pytest.raises(ValueError, match="Cannot specify both"):
            intelliaide.analyze_data(
                session=session,
                files=["test.yaml"],
                must_gather_path="/tmp/dump",
                case_number="12345678",
                config=sample_config
            )

    def test_analyze_data_with_must_gather_path(self, session, small_must_gather, sample_config):
        """Test analyze_data with must_gather_path parameter."""
        mg_path = Path(small_must_gather)
        yaml_files = list(mg_path.glob("namespaces/*/core/pods/*.yaml"))[:2]
        file_paths = [str(f.relative_to(mg_path)) for f in yaml_files]

        result = intelliaide.analyze_data(
            session=session,
            files=file_paths,
            must_gather_path=small_must_gather,
            config=sample_config
        )

        assert result is not None
        assert isinstance(result, dict)
        print(f"✅ analyze_data with must_gather_path: {len(result)} results")

    @patch('intelliaide.api_analyze_data.HydraClient')
    def test_analyze_data_with_case_number(self, mock_hydra_client, session, small_must_gather, sample_config):
        """Test analyze_data with case_number parameter."""
        # Mock HydraClient to return path to small_must_gather
        mock_client_instance = Mock()
        mock_client_instance.download_must_gather.return_value = small_must_gather
        mock_hydra_client.return_value = mock_client_instance

        # Create config with hydra_api_key
        config = intelliaide.IntelliAideConfig.from_dict({
            "hydra_api_key": "test-key-123",
            "claude": {"api_key": "test"}
        })

        mg_path = Path(small_must_gather)
        yaml_files = list(mg_path.glob("namespaces/*/core/pods/*.yaml"))[:2]
        file_paths = [str(f.relative_to(mg_path)) for f in yaml_files]

        result = intelliaide.analyze_data(
            session=session,
            files=file_paths,
            case_number="12345678",
            config=config
        )

        # Verify HydraClient was called
        mock_hydra_client.assert_called_once()
        mock_client_instance.download_must_gather.assert_called_once_with("12345678")

        assert result is not None
        assert isinstance(result, dict)
        print(f"✅ analyze_data with case_number: {len(result)} results")

    def test_analyze_data_case_number_requires_api_key(self, session, sample_config):
        """Test that case_number workflow requires hydra_api_key."""
        # Config without hydra_api_key
        config = intelliaide.IntelliAideConfig.from_dict({
            "claude": {"api_key": "test"}
        })

        with pytest.raises(ValueError, match="Hydra API key is required"):
            intelliaide.analyze_data(
                session=session,
                files=["test.yaml"],
                case_number="12345678",
                config=config
            )


class TestHydraAPIConfigIntegration:
    """Test Hydra API configuration integration."""

    def test_config_has_hydra_api_key_property(self):
        """Test that IntelliAideConfig has hydra_api_key property."""
        config = intelliaide.IntelliAideConfig.from_dict({
            "hydra_api_key": "my-test-key"
        })

        assert hasattr(config, "hydra_api_key")
        assert config.hydra_api_key == "my-test-key"

    def test_config_has_hydra_api_url_property(self):
        """Test that IntelliAideConfig has hydra_api_url property."""
        config = intelliaide.IntelliAideConfig.from_dict({
            "hydra_api_url": "https://custom.api.com/hydra"
        })

        assert hasattr(config, "hydra_api_url")
        assert config.hydra_api_url == "https://custom.api.com/hydra"

    def test_config_hydra_defaults(self):
        """Test Hydra API config defaults."""
        config = intelliaide.IntelliAideConfig.from_dict({})

        assert config.hydra_api_key == ""
        assert config.hydra_api_url == "https://api.access.redhat.com/hydra"


class TestHydraAPIExports:
    """Test that Hydra API components are exported from intelliaide."""

    def test_hydra_client_exported(self):
        """Test HydraClient is exported."""
        assert hasattr(intelliaide, "HydraClient")
        assert intelliaide.HydraClient is HydraClient

    def test_hydra_error_exported(self):
        """Test HydraAPIError is exported."""
        assert hasattr(intelliaide, "HydraAPIError")
        assert intelliaide.HydraAPIError is HydraAPIError

    def test_download_function_exported(self):
        """Test download_must_gather_from_case is exported."""
        assert hasattr(intelliaide, "download_must_gather_from_case")

    def test_download_function_callable(self):
        """Test download_must_gather_from_case is callable."""
        # Should fail with missing API key, but proves it's callable
        with pytest.raises(ValueError, match="Hydra API key is required"):
            intelliaide.download_must_gather_from_case("12345678")


class TestHydraAPIUsageExamples:
    """Test realistic usage examples from documentation."""

    @patch('intelliaide.hydra_client.HydraClient.download_must_gather')
    def test_standalone_download_usage(self, mock_download, tmp_path):
        """Test standalone download function usage."""
        mock_download.return_value = str(tmp_path / "must-gather")

        # Usage example from docs
        path = intelliaide.download_must_gather_from_case(
            case_number="01234567",
            hydra_api_key="my-api-key"
        )

        assert path is not None
        print(f"✅ Standalone download: {path}")

    @patch('intelliaide.api_analyze_data.HydraClient')
    def test_integrated_workflow_usage(self, mock_hydra, session, small_must_gather):
        """Test integrated workflow with case number."""
        mock_client = Mock()
        mock_client.download_must_gather.return_value = small_must_gather
        mock_hydra.return_value = mock_client

        # Usage example: Case number workflow
        config = intelliaide.IntelliAideConfig.from_dict({
            "hydra_api_key": "my-api-key",
            "claude": {"api_key": "test"}
        })

        result = intelliaide.analyze_data(
            session=session,
            files=["namespaces/default/core/pods/pod-1.yaml"],
            case_number="01234567",
            config=config
        )

        assert result is not None
        print(f"✅ Integrated workflow: {len(result)} results")
