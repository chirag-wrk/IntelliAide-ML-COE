"""
intelliaide.analyze_data — independently callable data analysis.

Wraps DataAnalyzer.analyze_files() to run ML classification on
YAML, log, and JSON files from a must-gather bundle.

Supports two workflows:
1. Local must-gather: provide must_gather_path
2. Case download: provide case_number (downloads from Hydra API)
"""

from typing import Any, Dict, List, Optional

from intelliaide.analysis.data_analyzer import DataAnalyzer
from intelliaide.config import IntelliAideConfig
from intelliaide.session import AnalysisSession
from intelliaide.hydra_client import HydraClient


def analyze_data(
    session: AnalysisSession,
    files: List[str],
    config: Optional[IntelliAideConfig] = None,
    *,
    file_types: Optional[List[str]] = None,
    must_gather_base_dir: Optional[str] = None,
    suggested_files_with_priority: Optional[List[Dict]] = None,
    must_gather_path: Optional[str] = None,
    case_number: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze must-gather files using ML classification (Drain3).

    **Workflow 1: Local must-gather dump**
    >>> result = analyze_data(
    ...     session=session,
    ...     files=["pods.yaml", "events.yaml"],
    ...     must_gather_path="/path/to/dump"
    ... )

    **Workflow 2: Download from Red Hat case**
    >>> result = analyze_data(
    ...     session=session,
    ...     files=["pods.yaml", "events.yaml"],
    ...     case_number="01234567",
    ...     config=config  # Must have hydra_api_key set
    ... )

    Parameters
    ----------
    session : AnalysisSession
        Active analysis session for result storage.
    files : list of str
        File paths to analyze (relative to must-gather root).
    config : IntelliAideConfig, optional
        Runtime configuration. Uses defaults if not provided.
    file_types : list of str, optional
        File types to analyze: ``['yaml']``, ``['log']``, or both.
        Defaults to all types.
    must_gather_base_dir : str, optional
        Must-gather root directory (deprecated - use must_gather_path).
    suggested_files_with_priority : list of dict, optional
        Priority-annotated file list from select_files().
    must_gather_path : str, optional
        Path to local must-gather directory.
    case_number : str, optional
        Red Hat support case number (downloads must-gather from Hydra API).

    Returns
    -------
    dict
        Analysis results keyed by file path.

    Raises
    ------
    ValueError
        If both must_gather_path and case_number provided, or neither provided.
    """
    if config is None:
        config = IntelliAideConfig.from_defaults()

    # Determine must-gather root directory
    # Priority: must_gather_path > case_number > must_gather_base_dir (legacy)
    base_dir = must_gather_base_dir

    if must_gather_path and case_number:
        raise ValueError(
            "Cannot specify both must_gather_path and case_number. "
            "Use must_gather_path for local dumps or case_number to download from Hydra API."
        )

    if must_gather_path:
        # Workflow 1: User provided local path
        base_dir = must_gather_path
        print(f"[analyze_data] Using local must-gather: {must_gather_path}")

    elif case_number:
        # Workflow 2: Download from Hydra API
        print(f"[analyze_data] Downloading must-gather for case {case_number}...")

        if not config.hydra_api_key:
            raise ValueError(
                "Hydra API key is required to download must-gather dumps. "
                "Set it in config.hydra_api_key or HYDRA_API_KEY environment variable."
            )

        client = HydraClient(
            api_key=config.hydra_api_key,
            api_url=config.hydra_api_url
        )

        base_dir = client.download_must_gather(case_number)
        print(f"[analyze_data] Must-gather downloaded to: {base_dir}")

    # Run ML classification
    analyzer = DataAnalyzer(must_gather_base_dir=base_dir)
    return analyzer.analyze_files(
        file_paths=files,
        file_types=file_types,
        suggested_files_with_priority=suggested_files_with_priority,
    )
