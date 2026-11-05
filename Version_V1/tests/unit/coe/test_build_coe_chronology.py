"""Tests for intelliaide.build_coe_chronology."""

import json
from pathlib import Path

import pytest

import intelliaide
from intelliaide.session import AnalysisSession


@pytest.fixture
def fixtures_coe_dir():
    return Path(__file__).resolve().parents[2] / "fixtures" / "coe"


@pytest.fixture
def session(tmp_path):
    return AnalysisSession(workspace=tmp_path / "ws")


def test_build_coe_chronology_sample_events(session, fixtures_coe_dir):
    sample = fixtures_coe_dir / "sample_events.yaml"
    result = intelliaide.build_coe_chronology(
        session,
        str(sample),
        output_dir=str(session.results_dir / "coe-test"),
    )

    assert "output_path" in result
    assert result["output_path"].endswith("chronology_chains.json")
    assert Path(result["output_path"]).is_file()
    assert result["summary"]["entity_count"] >= 1
    assert "requires_attention" in result["data"]
    assert "metadata" in result["data"]

    with open(result["output_path"], encoding="utf-8") as f:
        on_disk = json.load(f)
    assert on_disk == result["data"]


def test_build_coe_chronology_minimal_mg(session, tmp_path):
    sample = Path(__file__).resolve().parents[2] / "fixtures" / "coe" / "sample_events.yaml"
    mg = tmp_path / "mg"
    events = mg / "namespaces" / "ns" / "core" / "events.yaml"
    events.parent.mkdir(parents=True)
    events.write_text(sample.read_text(encoding="utf-8"), encoding="utf-8")

    result = intelliaide.build_coe_chronology(session, str(mg))
    assert Path(result["output_path"]).exists()
    assert result["summary"]["entity_count"] >= 1
