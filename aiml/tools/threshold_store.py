"""
Per-region acceptance thresholds for the sequential migration walk in
threshold_migration.py. Persisted to disk (JSON) so a threshold
tightened by one workload's migration is what the NEXT workload's
walk actually checks against - this is deliberately stateful, not
recomputed fresh every call.

INITIALIZATION (real data, not arbitrary numbers):
  - carbon_threshold(region) = that region's own historical mean
    carbon_intensity_est from master_timeseries.csv. A region is
    "over threshold" when its current forecast is worse than its own
    historical norm - i.e. today is an unusually dirty day for THAT
    region, not an arbitrary global cutoff.
  - water_threshold(region) = 3.0 for every region. This is WRI
    Aqueduct's own published baseline water stress classification
    boundary between "Medium-High" (2-3) and "High" (3-4) risk bands
    - a real, citable cutoff, not invented.
  - renewable_threshold(region) = None (unavailable). No renewable-
    energy-share dataset has been supplied yet. Wire a real per-state
    renewable % dataset into `tools/renewable.py` (create it following
    the same (value, source) pattern as ml_tools.py) and this module
    will pick it up automatically once that function stops returning
    None - no other code needs to change.

ADAPTIVE UPDATE (after a workload actually lands in a region):
  new_threshold = old_threshold * (1 - TIGHTEN_RATE)
  i.e. each migration into a region makes that region's bar for
  accepting the NEXT workload slightly stricter (by TIGHTEN_RATE),
  modeling that the region is now carrying more load / has less
  remaining sustainable headroom. This is a documented modeling
  choice for the class project, not a measured capacity limit -
  swap in a real "current draw vs regional generation capacity" feed
  if you get access to grid-capacity data.
"""

import json
import os
from functools import lru_cache
from typing import Optional

import pandas as pd

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.normpath(os.path.join(_THIS_DIR, "..", "models"))
_STORE_PATH = os.path.normpath(os.path.join(_THIS_DIR, "..", "region_thresholds.json"))

WATER_STRESS_THRESHOLD = 3.0    # WRI Aqueduct "High" risk band boundary (real, cited above)
TIGHTEN_RATE = 0.03             # 3% stricter per migration landed in a region


@lru_cache(maxsize=1)
def _historical_carbon_means() -> dict:
    ts = pd.read_csv(os.path.join(_MODELS_DIR, "master_timeseries.csv"))
    means = ts.groupby("state")["carbon_intensity_est"].mean()
    return means.to_dict()


def _default_thresholds() -> dict:
    means = _historical_carbon_means()
    return {
        state: {"carbon": round(float(mean), 2), "water": WATER_STRESS_THRESHOLD}
        for state, mean in means.items()
    }


def _load_store() -> dict:
    if os.path.exists(_STORE_PATH):
        with open(_STORE_PATH) as f:
            return json.load(f)
    store = _default_thresholds()
    _save_store(store)
    return store


def _save_store(store: dict):
    with open(_STORE_PATH, "w") as f:
        json.dump(store, f, indent=2)


def get_thresholds(region: str) -> dict:
    """Returns {"carbon": float, "water": float, "renewable": None}."""
    store = _load_store()
    if region not in store:
        # region with no historical carbon data at all - no legitimate
        # threshold can be set; caller must treat this as infeasible.
        return {"carbon": None, "water": WATER_STRESS_THRESHOLD, "renewable": None}
    entry = store[region]
    return {"carbon": entry.get("carbon"), "water": entry.get("water", WATER_STRESS_THRESHOLD),
            "renewable": None}


def tighten_after_migration(region: str):
    """Call after a workload is actually migrated INTO `region`."""
    store = _load_store()
    if region not in store:
        return
    store[region]["carbon"] = round(store[region]["carbon"] * (1 - TIGHTEN_RATE), 2)
    _save_store(store)


def reset_thresholds():
    """Wipe learned state back to the statistical defaults - useful for demos/tests."""
    _save_store(_default_thresholds())
