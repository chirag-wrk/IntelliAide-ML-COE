"""Step 0 -- locate cluster-scoped resource files inside a collected archive.

Archive layout (the collector hash directory is the archive root)::

    <archive-root>/
      cluster-scoped-resources/
        config.openshift.io/clusterversions.yaml
        config.openshift.io/clusteroperators.yaml
        core/nodes/<node>.yaml
        machineconfiguration.openshift.io/machineconfigpools/<pool>.yaml
      namespaces/<ns>/core/events.yaml

Root resolution accepts any path at or above the archive root and walks
down to the directory holding ``namespaces/`` -- the same anchor the event
parser keys on, so both halves of the pipeline agree on one root.

This module performs **fetch only**.  Nothing here reads ``status`` fields;
that is ``step1_parse.parse_cluster_state``.

Input:  path at/above/inside an archive root
Output: List[dict] -- raw resource documents with provenance stamped
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from intelliaide.coe.step0_cluster_state.loaders import load_resource_documents

# Resource kind -> path relative to cluster-scoped-resources/.
# A "*" marks a directory glob (one object per file); otherwise the file is
# a *List wrapper holding many objects.
RESOURCE_SPECS: Tuple[Tuple[str, str], ...] = (
    ("ClusterVersion", "config.openshift.io/clusterversions.yaml"),
    ("ClusterOperator", "config.openshift.io/clusteroperators.yaml"),
    ("Node", "core/nodes/*.yaml"),
    (
        "MachineConfigPool",
        "machineconfiguration.openshift.io/machineconfigpools/*.yaml",
    ),
)

_CLUSTER_SCOPED_DIR = "cluster-scoped-resources"


def find_archive_root(path: str | Path) -> Optional[Path]:
    """Return the archive root directory at or beneath *path*.

    The root is the directory containing ``namespaces/``.  A sibling
    ``cluster-scoped-resources/`` directory is preferred when several
    candidates match, since that is the directory this step needs.

    Adapted from the shared ingress helper in the IntelliAide library
    (``coe/ingress/mg_root.py``) and narrowed to stdlib + pathlib so this
    package keeps the repo's dependency surface unchanged.
    """
    root = Path(path).expanduser()
    if not root.is_dir():
        # A file was supplied (e.g. an events.yaml); walk up to the root.
        for ancestor in root.resolve().parents:
            if (ancestor / "namespaces").is_dir():
                return ancestor
        return None

    root = root.resolve()
    if (root / "namespaces").is_dir():
        return root

    candidates = [
        candidate
        for candidate in sorted(
            (p for p in root.rglob("*") if p.is_dir()),
            key=lambda p: len(p.parts),
        )
        if (candidate / "namespaces").is_dir()
    ]
    if not candidates:
        return None

    for candidate in candidates:
        if (candidate / _CLUSTER_SCOPED_DIR).is_dir():
            return candidate
    return candidates[0]


def _empty_report() -> Dict[str, Any]:
    return {
        "archive_root": "",
        "cluster_scoped_found": False,
        "files_read": 0,
        "files_failed": [],
        "files_redacted": [],
        "missing_resources": [],
        "documents_by_kind": {},
    }


def _resolve_resource_paths(base: Path, relative: str) -> List[Path]:
    """Expand one resource spec into concrete file paths.

    Some collectors replace cluster-scoped objects with
    ``<name>.yaml.redacted`` (content ``REDACTED``). Those are matched too,
    so the report can distinguish "redacted by the collector" from
    "absent"; the loader yields no documents for redacted content.
    """
    if "*" in relative:
        found = set(base.glob(relative)) | set(base.glob(relative + ".redacted"))
        return sorted(found)
    candidate = base / relative
    if candidate.is_file():
        return [candidate]
    redacted = base / (relative + ".redacted")
    return [redacted] if redacted.is_file() else []


def discover_cluster_state(
    path: str | Path,
    collection_id: str = "",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fetch every cluster-scoped resource document under *path*.

    Each returned entry wraps one resource object::

        {
            "resource_kind": "Node",
            "doc": {...},                 # raw YAML object, untouched
            "_source_file": "<abs path>",
            "_ingest_file": "<abs path>",
            "_collection_id": "<archive dir name>",
        }

    Provenance keys mirror those stamped by
    ``step1_parse.parse_normalize.run_with_report`` so downstream dedup and
    entity-key disambiguation treat both inputs identically.

    Missing files are recorded in the report rather than raised: archives
    are frequently partial, and a missing pool file must not abort the run.
    Collector-redacted files (``*.yaml.redacted``) are listed under
    ``files_redacted`` and contribute no documents.

    Returns:
        (documents, report)
    """
    report = _empty_report()

    archive_root = find_archive_root(path)
    if archive_root is None:
        return [], report
    report["archive_root"] = str(archive_root)

    base = archive_root / _CLUSTER_SCOPED_DIR
    if not base.is_dir():
        report["missing_resources"] = [rel for _kind, rel in RESOURCE_SPECS]
        return [], report
    report["cluster_scoped_found"] = True

    resolved_collection = collection_id or archive_root.name
    documents: List[Dict[str, Any]] = []

    for kind, relative in RESOURCE_SPECS:
        paths = _resolve_resource_paths(base, relative)
        if not paths:
            report["missing_resources"].append(relative)
            continue

        for file_path in paths:
            report["files_read"] += 1
            if file_path.name.endswith(".redacted"):
                report["files_redacted"].append(str(file_path))
            raw_docs, failed = load_resource_documents(file_path)
            if failed:
                report["files_failed"].append(str(file_path))
                continue
            for raw in raw_docs:
                documents.append(
                    {
                        "resource_kind": kind,
                        "doc": raw,
                        "_source_file": str(file_path),
                        "_ingest_file": str(file_path),
                        "_collection_id": resolved_collection,
                    }
                )

    counts: Dict[str, int] = {}
    for entry in documents:
        counts[entry["resource_kind"]] = counts.get(entry["resource_kind"], 0) + 1
    report["documents_by_kind"] = dict(sorted(counts.items()))

    return documents, report
