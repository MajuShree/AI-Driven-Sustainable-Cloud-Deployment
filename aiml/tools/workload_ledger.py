"""
Persistent workload ledger - the missing piece that answers "has this
region already absorbed load today?"

WHY THIS EXISTS
---------------
Before this module, every /schedule and /schedule-threshold-walk call
was almost entirely stateless: the only thing persisted anywhere was
`region_thresholds.json`, and that only records a single tightened
carbon-threshold *number* per region - not which workloads landed
there, how many, when, or how much energy/carbon they actually
represented. Two consequences of that gap:

  1. If four workloads land in Maharashtra in the morning and none of
     them individually breach that region's threshold, the fifth
     workload that afternoon is scheduled with ZERO knowledge that
     four other workloads already exist there. The carbon forecast
     itself may shift with time-of-day (the ML model's weather/demand
     features), but that is the model picking up ambient patterns -
     not the scheduler tracking real regional load.
  2. Trees-to-offset was computed per-workload only and immediately
     discarded - there was no way to know the cumulative afforestation
     obligation for a region over a day/week without manually summing
     log lines by hand.

This ledger fixes both: every workload that is actually scheduled
(whether it migrates or stays put) gets one row here, and
`get_region_cumulative_today` gives real running totals per region
that the reasoning agent can query as a tool (see graph.py) and that
`/region-load/<region>` exposes to the frontend/dashboard.

WHAT THIS DOES NOT DO
----------------------
This tracks cumulative kWh, CO2, and trees-owed - the objectives
where we actually have real data to accumulate (kWh is exactly what
the workload request declares; CO2 is a direct multiplication of that
kWh by the ML model's carbon forecast). It deliberately does NOT track
a cumulative "water used" figure, because no real per-state Indian
water-usage-effectiveness (WUE) dataset exists to convert kWh into
liters honestly (see README / project changelog) - CEEW's own 2025
report on India's data centres notes most state policies don't even
publish a WUE standard. Faking a conversion factor here would be worse
than not having the feature. The real, static, per-state WRI Aqueduct
water_stress_score continues to be used as-is in scoring; only the
*cumulative* layer is carbon/kWh-only, and that's an honest reflection
of what data supports today, not an oversight.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.normpath(os.path.join(_THIS_DIR, "..", "workload_ledger.db"))

_SCHEMA = """
CREATE TABLE IF NOT EXISTS workload_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workload_id TEXT NOT NULL,
    region TEXT NOT NULL,
    algorithm TEXT NOT NULL,          -- 'weighted_agentic' | 'threshold_walk'
    timestamp_utc TEXT NOT NULL,      -- ISO 8601, UTC
    kwh REAL NOT NULL,
    carbon_gco2_per_kwh REAL,
    co2_emitted_kg REAL,
    trees_offset INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_workload_log_region ON workload_log(region);
CREATE INDEX IF NOT EXISTS idx_workload_log_timestamp ON workload_log(timestamp_utc);
"""


@contextmanager
def _conn():
    connection = sqlite3.connect(_DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db():
    with _conn() as c:
        c.executescript(_SCHEMA)


def record_workload(
    workload_id: str,
    region: str,
    algorithm: str,
    kwh: float,
    carbon_gco2_per_kwh: Optional[float],
    trees_offset: int,
    timestamp_utc: Optional[str] = None,
) -> None:
    """Records one workload landing in `region` (whether or not it
    actually migrated - staying put still consumes energy there)."""
    init_db()
    co2_emitted_kg = (
        (carbon_gco2_per_kwh * kwh) / 1000.0
        if carbon_gco2_per_kwh is not None else None
    )
    ts = timestamp_utc or datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO workload_log
               (workload_id, region, algorithm, timestamp_utc, kwh,
                carbon_gco2_per_kwh, co2_emitted_kg, trees_offset)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (workload_id, region, algorithm, ts, kwh,
             carbon_gco2_per_kwh, co2_emitted_kg, trees_offset),
        )


def get_region_cumulative_today(region: str) -> dict:
    """Real running totals for `region` since UTC midnight today:
    workload_count, total_kwh, total_co2_kg, total_trees_owed."""
    init_db()
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _conn() as c:
        row = c.execute(
            """SELECT
                   COUNT(*) as workload_count,
                   COALESCE(SUM(kwh), 0) as total_kwh,
                   COALESCE(SUM(co2_emitted_kg), 0) as total_co2_kg,
                   COALESCE(SUM(trees_offset), 0) as total_trees_owed
               FROM workload_log
               WHERE region = ? AND timestamp_utc LIKE ?""",
            (region, f"{today_prefix}%"),
        ).fetchone()
    return {
        "region": region,
        "since_utc_date": today_prefix,
        "workload_count": row["workload_count"],
        "total_kwh": round(row["total_kwh"], 2),
        "total_co2_kg": round(row["total_co2_kg"], 2),
        "total_trees_owed": row["total_trees_owed"],
    }


def get_all_regions_cumulative_today() -> list:
    """Same as above but for every region that has at least one row
    today - used by the /region-load summary endpoint."""
    init_db()
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _conn() as c:
        rows = c.execute(
            """SELECT region,
                   COUNT(*) as workload_count,
                   COALESCE(SUM(kwh), 0) as total_kwh,
                   COALESCE(SUM(co2_emitted_kg), 0) as total_co2_kg,
                   COALESCE(SUM(trees_offset), 0) as total_trees_owed
               FROM workload_log
               WHERE timestamp_utc LIKE ?
               GROUP BY region
               ORDER BY total_co2_kg DESC""",
            (f"{today_prefix}%",),
        ).fetchall()
    return [
        {
            "region": r["region"],
            "since_utc_date": today_prefix,
            "workload_count": r["workload_count"],
            "total_kwh": round(r["total_kwh"], 2),
            "total_co2_kg": round(r["total_co2_kg"], 2),
            "total_trees_owed": r["total_trees_owed"],
        }
        for r in rows
    ]


def reset_ledger():
    """Wipe all recorded workloads - useful for demos/tests, mirrors
    threshold_store.reset_thresholds()."""
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM workload_log")
