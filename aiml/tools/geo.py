"""
Orders a list of candidate regions by real geographic distance from a
given origin region, using the actual state-capital coordinates in
config/coordinates.py (great-circle / haversine distance - the same
formula GPS and mapping tools use, not an arbitrary ordering).
"""

import math
from typing import List, Tuple
from ..config.coordinates import STATE_CAPITAL_COORDS


def _haversine_km(coord_a, coord_b) -> float:
    lat1, lon1 = coord_a
    lat2, lon2 = coord_b
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_first(origin: str, candidates: List[str]) -> List[Tuple[str, float]]:
    """
    Returns [(region, distance_km), ...] sorted nearest-first. Regions
    with unknown coordinates are pushed to the end (still included,
    never silently dropped) with distance=None.
    """
    if origin not in STATE_CAPITAL_COORDS:
        return [(c, None) for c in candidates]

    origin_coord = STATE_CAPITAL_COORDS[origin]
    scored = []
    for c in candidates:
        if c not in STATE_CAPITAL_COORDS:
            scored.append((c, None))
            continue
        d = _haversine_km(origin_coord, STATE_CAPITAL_COORDS[c])
        scored.append((c, round(d, 1)))

    known = sorted([s for s in scored if s[1] is not None], key=lambda x: x[1])
    unknown = [s for s in scored if s[1] is None]
    return known + unknown
