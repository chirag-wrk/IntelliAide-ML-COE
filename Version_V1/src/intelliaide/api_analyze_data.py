"""
intelliaide.analyze_data — independently callable data analysis.

Wraps DataAnalyzer.analyze_files() to run ML classification on
YAML, log, and JSON files from a must-gather bundle.
"""

from typing import Any, Dict, List, Optional

from intelliaide.analysis.data_analyzer import DataAnalyzer
from intelliaide.config import IntelliAideConfig
from intelliaide.session import AnalysisSession


def analyze_data(
    session: AnalysisSession,
    files: List[str],
    config: Optional[IntelliAideConfig] = None,
    *,
    file_types: Optional[List[str]] = None,
    must_gather_base_dir: Optional[str] = None,
    suggested_files_with_priority: Optional[List[Dict]] = None,
) -> Dict[str, Any]:
    """Analyze must-gather files using ML classification (Drain3).

    Parameters
    ----------
    session : AnalysisSession
        Active analysis session for result storage.
    files : list of str
        File paths to analyze.
    config : IntelliAideConfig, optional
        Runtime configuration. Uses defaults if not provided.
    file_types : list of str, optional
        File types to analyze: ``['yaml']``, ``['log']``, or both.
        Defaults to all types.
    must_gather_base_dir : str, optional
        Must-gather root directory for resolving relative file paths.
    suggested_files_with_priority : list of dict, optional
        Priority-annotated file list from select_files().

    Returns
    -------
    dict
        Analysis results keyed by file path.
    """
    if config is None:
        config = IntelliAideConfig.from_defaults()

    analyzer = DataAnalyzer(must_gather_base_dir=must_gather_base_dir)
    return analyzer.analyze_files(
        file_paths=files,
        file_types=file_types,
        suggested_files_with_priority=suggested_files_with_priority,
    )
