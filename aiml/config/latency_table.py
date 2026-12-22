"""
Network latency ESTIMATE between Indian states - not measured RTT.

No real ping/traceroute dataset exists for this project, so instead of
a hand-picked lookup table, this derives latency from a real physical
quantity: great-circle distance between real state-capital coordinates
(config/coordinates.py), run through a standard fiber-optic
propagation model:

    latency_ms = (great_circle_km * route_factor / fiber_speed_km_per_ms
                  + fixed_switching_overhead_ms) * 2   [round trip]

  - fiber_speed_km_per_ms ~ 204 km/ms (speed of light in glass fiber,
    ~0.68c - standard networking constant, not tuned to fit anything)
  - route_factor = 1.35: real terrestrial fiber never runs point-to-
    point in a straight line - 1.3-1.4x over great-circle distance is
    the commonly cited real-world inflation from routing through IXPs
    and cable ducts following roads/rail
  - fixed_switching_overhead_ms = 5: router/switch hop overhead

Every value is tagged source="estimated_table" - this is still an
ESTIMATE, not a measurement. But every number feeding it (the
coordinates, the speed of light in fiber, the routing-inflation
factor) is a real, independently verifiable physical quantity, rather
than a hand-typed number picked to look reasonable.

Replace with real measured RTTs (cloud provider inter-region latency
figures, or your own traceroute data) before using this beyond a
class project demo.
"""

import math
from typing import Optional, Tuple
from .coordinates import STATE_CAPITAL_COORDS

FIBER_SPEED_KM_PER_MS = 204.0
ROUTE_INFLATION_FACTOR = 1.35
FIXED_SWITCHING_OVERHEAD_MS = 5.0


def _haversine_km(coord_a, coord_b) -> float:
    lat1, lon1 = coord_a
    lat2, lon2 = coord_b
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def estimate_latency_ms(source_region: str, target_region: str) -> Tuple[Optional[float], str]:
    """Returns (round_trip_latency_ms, source). Always source='estimated_table'."""
    if source_region == target_region:
        return 0.5, "estimated_table"  # same-region loopback, not literally zero

    if source_region not in STATE_CAPITAL_COORDS or target_region not in STATE_CAPITAL_COORDS:
        return None, "estimated_table"

    dist_km = _haversine_km(STATE_CAPITAL_COORDS[source_region], STATE_CAPITAL_COORDS[target_region])
    one_way_ms = (dist_km * ROUTE_INFLATION_FACTOR) / FIBER_SPEED_KM_PER_MS + FIXED_SWITCHING_OVERHEAD_MS
    return round(one_way_ms * 2, 1), "estimated_table"
