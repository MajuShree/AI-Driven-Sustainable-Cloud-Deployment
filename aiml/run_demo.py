"""
CLI demo of the agentic scheduling graph, standalone (no backend needed).

Run:
    cd aiml
    pip install -r requirements.txt
    copy .env.example .env   (paste your free Groq key in)
    python run_demo.py
"""

from .graph import build_graph
from .state import SchedulerState


def main():
    app = build_graph()

    initial_state: SchedulerState = {
        "request": {
            "workload_id": "demo-workload-1",
            "current_region": "Maharashtra",
            "candidate_regions": ["Karnataka", "Tamil Nadu", "Gujarat", "Telangana"],
            "cpu_cores": 4,
            "memory_gb": 16,
            "estimated_kwh": 120.0,
            "max_cost_index": 1.5,
            "max_latency_ms": 200.0,
            "weights": {"carbon": 0.45, "water": 0.2, "cost": 0.2, "latency": 0.15},
        },
        "region_metrics": {},
        "migration_log": [],
        "monitor_iterations": 0,
    }

    result = app.invoke(initial_state)

    print("\n=== REGION METRICS ===")
    for s, m in result["region_metrics"].items():
        print(f"  {s}: {m}")

    print("\n=== DECISION ===")
    for k, v in result["decision"].items():
        print(f"  {k}: {v}")

    print("\n=== MIGRATION LOG ===")
    for line in result["migration_log"]:
        print(f"  {line}")

    print(
        f"\nMonitor iterations: {result.get('monitor_iterations')}, "
        f"spike_detected: {result.get('spike_detected')}"
    )


if __name__ == "__main__":
    main()
