"""
FastAPI backend wrapping the aiml/ LangGraph scheduler.

Run:
    cd backend
    pip install -r requirements.txt
    copy ..\\aiml\\.env.example ..\\aiml\\.env   (paste your Groq key in)
    uvicorn main:app --reload --port 8000

Endpoints:
    GET  /regions   -> list states the trained model can forecast for
    POST /schedule   -> run the full agentic graph for a workload request
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# aiml/ lives one directory up from this file
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiml.graph import build_graph
from aiml.threshold_migration import run_threshold_walk
from aiml.tools.ml_tools import list_available_regions
from aiml.tools.workload_ledger import get_region_cumulative_today, get_all_regions_cumulative_today

app = FastAPI(title="Sustainable Cloud Scheduler API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


class ScheduleRequest(BaseModel):
    workload_id: str = Field(..., examples=["demo-workload-1"])
    current_region: str = Field(..., examples=["Maharashtra"])
    candidate_regions: List[str] = Field(..., examples=[["Karnataka", "Tamil Nadu", "Gujarat", "Telangana"]])
    cpu_cores: int = 4
    memory_gb: int = 16
    estimated_kwh: float = 120.0
    max_cost_index: float = 1.5
    max_latency_ms: float = 200.0
    weights: Dict[str, float] = Field(
        default_factory=lambda: {"carbon": 0.45, "water": 0.2, "cost": 0.2, "latency": 0.15}
    )
    workload_image: Optional[str] = Field(
        default=None,
        examples=["myregistry/my-service:latest"],
        description="Real container image to deploy on migration. Falls back to the 'hello-world' demo image if omitted.",
    )
    workload_docker_args: Optional[List[str]] = Field(
        default=None,
        examples=[["-p", "8080:80", "--restart", "unless-stopped"]],
        description="Extra `docker run` flags the real image needs (ports, volumes, restart policy, etc.).",
    )


class RegionMetricOut(BaseModel):
    carbon_gco2_per_kwh: Optional[float] = None
    carbon_source: Optional[str] = None
    water_stress_score: Optional[float] = None
    cost_index: Optional[float] = None
    cost_source: Optional[str] = None
    latency_ms: Optional[float] = None
    latency_source: Optional[str] = None
    feasible: Optional[bool] = None
    sustainability_score: Optional[float] = None


class ScheduleResponse(BaseModel):
    region_metrics: Dict[str, RegionMetricOut]
    decision: dict
    migration_log: List[str]
    migration_executed: Optional[bool] = None
    monitor_iterations: Optional[int] = None
    spike_detected: Optional[bool] = None


@app.get("/regions")
def get_regions():
    """States the trained carbon model can actually forecast for."""
    return {"regions": list_available_regions()}


@app.get("/region-load/{region}")
def region_load(region: str):
    """Real cumulative load (workload count, kWh, CO2, trees owed) that
    `region` has absorbed today, across BOTH scheduling algorithms -
    persists across requests via aiml/workload_ledger.db. This is what
    lets you see, e.g., that 4 workloads already landed in Maharashtra
    this morning before a 5th one is scheduled this evening."""
    return get_region_cumulative_today(region)


@app.get("/region-load")
def all_region_load():
    """Cumulative load for every region that has at least one workload
    recorded today, busiest (by CO2) first."""
    return {"regions": get_all_regions_cumulative_today()}


@app.post("/schedule", response_model=ScheduleResponse)
def schedule(req: ScheduleRequest):
    """Runs the full agentic scheduling graph for one workload request."""
    graph = _get_graph()

    initial_state = {
        "request": req.model_dump(),
        "region_metrics": {},
        "migration_log": [],
        "monitor_iterations": 0,
    }

    try:
        result = graph.invoke(initial_state)
    except RuntimeError as e:
        # e.g. missing GROQ_API_KEY - surface as a clear 500, not a stack trace
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "region_metrics": result.get("region_metrics", {}),
        "decision": result.get("decision", {}),
        "migration_log": result.get("migration_log", []),
        "migration_executed": result.get("migration_executed"),
        "monitor_iterations": result.get("monitor_iterations"),
        "spike_detected": result.get("spike_detected"),
    }


@app.post("/schedule-threshold-walk")
def schedule_threshold_walk(req: ScheduleRequest):
    """
    Sequential nearest-neighbor threshold-walk: checks the current
    region against its own carbon/water thresholds, hops to the next
    NEAREST candidate if exceeded, and persists a tightened threshold
    on whichever region the workload actually lands in - see
    aiml/threshold_migration.py for the full algorithm.

    Different algorithm from /schedule (which scores all candidates
    at once) - `weights`/`max_cost_index`/`max_latency_ms` are
    accepted for a consistent request shape but not used here.
    """
    result = run_threshold_walk(req.model_dump())
    return {
        "region_metrics": result.get("region_metrics", {}),
        "decision": result.get("decision", {}),
        "walk_log": result.get("walk_log", []),
        "migration_log": result.get("migration_log", []),
        "migration_executed": result.get("migration_executed"),
    }


@app.get("/health")
def health():
    return {"status": "ok"}
