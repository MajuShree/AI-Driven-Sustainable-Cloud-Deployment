"""
Shared type definitions for the sustainable-scheduling graph.

These TypedDicts are the contract between the LangGraph agentic layer
(this `aiml` package) and whoever calls it (the FastAPI backend, or the
`run_demo.py` CLI). Keeping every field explicitly typed here means the
backend can build a Pydantic request/response model that mirrors this
exactly, instead of guessing the shape of a dict.
"""

from typing import TypedDict, List, Dict, Optional


class WorkloadRequest(TypedDict):
    workload_id: str
    current_region: str
    candidate_regions: List[str]
    cpu_cores: int
    memory_gb: int
    estimated_kwh: float
    max_cost_index: float
    max_latency_ms: float
    # relative importance of each objective in the deterministic baseline
    # score - does not have to sum to 1, only relative weight matters
    weights: Dict[str, float]
    # Optional: real container image to deploy on migration (e.g.
    # "myregistry/my-service:latest"). Falls back to the "hello-world"
    # demo image (tools/docker_migration.DEFAULT_IMAGE) if omitted.
    workload_image: Optional[str]
    # Optional: extra `docker run` flags the real image needs, e.g.
    # ["-p", "8080:80", "--restart", "unless-stopped"].
    workload_docker_args: Optional[List[str]]


class RegionMetrics(TypedDict, total=False):
    state: str
    carbon_gco2_per_kwh: Optional[float]
    carbon_source: str          # "ml_model" | "unavailable"
    water_stress_score: Optional[float]
    cost_index: Optional[float]
    cost_source: str            # "measured" (real cloud pricing) | "unavailable"
    latency_ms: Optional[float]
    latency_source: str         # "estimated_table"
    feasible: bool
    sustainability_score: Optional[float]
    # threshold-walk algorithm (threshold_migration.py) fields:
    carbon_threshold: Optional[float]
    water_threshold: Optional[float]
    renewable_share_pct: Optional[float]
    renewable_source: str       # "unavailable" until tools/renewable.py is wired to real data


class Decision(TypedDict, total=False):
    chosen_region: str
    reason: str
    rejected_regions: Dict[str, str]
    carbon_saved_gco2_per_kwh: Optional[float]
    trees_to_offset: int
    offset_basis: str
    # set by the reasoning agent, not the deterministic layer
    agent_justification: str
    agent_overrode_baseline: bool
    baseline_ranking: List[Dict[str, float]]
    # threshold-walk algorithm (threshold_migration.py) field:
    walk_order: List[str]
    # cumulative load in the chosen region AFTER this workload is
    # recorded - real running totals from the persistent ledger, not a
    # per-workload-only figure (see tools/workload_ledger.py)
    region_cumulative_load_after: Dict[str, object]


class SchedulerState(TypedDict, total=False):
    request: WorkloadRequest
    region_metrics: Dict[str, RegionMetrics]
    decision: Decision
    migration_log: List[str]
    migration_executed: bool
    monitor_iterations: int
    spike_detected: bool
    walk_log: List[str]
