"""CiteSieve Studio: clean-room offline literature screening, deduplication, and ranking engine."""

from .models import (
    AuditSummary,
    ClusterGroup,
    DissentEntry,
    DocumentItem,
    FacetVector,
    RankedRow,
    ScreeningSpec,
    ScreeningTier,
    SnapshotBundle,
)
from .readers import ingest_snapshot
from .deduplicator import cluster_duplicates
from .scorer import build_preanalysis
from .guard import finalize_deliverables
from .selftest import handle_case_smoke, run_selftest_suite

__all__ = [
    "AuditSummary",
    "ClusterGroup",
    "DissentEntry",
    "DocumentItem",
    "FacetVector",
    "RankedRow",
    "ScreeningSpec",
    "ScreeningTier",
    "SnapshotBundle",
    "build_preanalysis",
    "cluster_duplicates",
    "finalize_deliverables",
    "handle_case_smoke",
    "ingest_snapshot",
    "run_selftest_suite",
]
