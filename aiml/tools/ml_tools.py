"""
Bridges the trained model artifacts (from 02_train_model.py) into the
agentic graph as plain Python functions. The ML model is never
replaced by the agent - it's one tool the graph calls before any
reasoning happens.

Every function returns a `source` label alongside its value so nothing
downstream (backend, dashboard, ESG report) can present an estimate as
a measurement:
    "ml_model"     -> came from the trained RF model
    "unavailable"  -> no data existed for this state at all
"""

import os
from functools import lru_cache
from typing import Optional, Tuple, List

import joblib
import pandas as pd

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.normpath(os.path.join(_THIS_DIR, "..", "models"))


@lru_cache(maxsize=1)
def _load_artifacts():
    rf_model = joblib.load(os.path.join(_MODELS_DIR, "rf_carbon_model.pkl"))
    encoders = joblib.load(os.path.join(_MODELS_DIR, "label_encoders.pkl"))
    feature_cols = joblib.load(os.path.join(_MODELS_DIR, "feature_cols.pkl"))
    static_features = pd.read_csv(os.path.join(_MODELS_DIR, "static_state_features.csv"))
    timeseries = pd.read_csv(os.path.join(_MODELS_DIR, "master_timeseries.csv"))

    timeseries["date"] = pd.to_datetime(timeseries["date"])
    timeseries["month"] = timeseries["date"].dt.month
    timeseries["day_of_year"] = timeseries["date"].dt.dayofyear

    # Stand-in for "current conditions": each state's most recent real
    # weather/demand row. Swap this for a live weather/demand API call
    # per state when wiring this to a real-time deployment (see README).
    latest_conditions = (
        timeseries.sort_values("date")
        .groupby("state", as_index=False)
        .tail(1)
        .set_index("state")
    )
    return rf_model, encoders, feature_cols, static_features, latest_conditions


def predict_carbon(region: str) -> Tuple[Optional[float], str]:
    """
    Predicts gCO2/kWh for `region` using the trained Random Forest model
    and that state's most recent real weather/demand row.
    Returns (value, source) - value is None if the state has no row at
    all (never fabricated).
    """
    rf_model, encoders, feature_cols, _static, latest_conditions = _load_artifacts()

    if region not in latest_conditions.index:
        return None, "unavailable"

    row = latest_conditions.loc[[region]]
    input_row = {}
    for col in feature_cols:
        base_col = col.replace("_enc", "")
        if col in row.columns:
            input_row[col] = row[col].values[0]
        elif col.endswith("_enc") and base_col in encoders and base_col in row.columns:
            try:
                input_row[col] = encoders[base_col].transform([str(row[base_col].values[0])])[0]
            except Exception:
                input_row[col] = 0
        elif base_col in row.columns:
            input_row[col] = row[base_col].values[0]
        else:
            input_row[col] = 0

    X = pd.DataFrame([input_row])[feature_cols].fillna(0)
    pred = float(rf_model.predict(X)[0])
    return pred, "ml_model"


def get_water_stress(region: str) -> Optional[float]:
    """Static per-state water stress score (real, from Aqueduct - see README)."""
    _, _, _, static_features, _ = _load_artifacts()
    row = static_features[static_features["state"] == region]
    if row.empty or "water_stress_score" not in row.columns:
        return None
    return float(row["water_stress_score"].values[0])


def list_available_regions() -> List[str]:
    """States the trained model can actually forecast for (has a real target)."""
    _, _, _, static_features, _ = _load_artifacts()
    return sorted(static_features[static_features["mef_co2_mean"].notna()]["state"].tolist())
