/**
 * The trained ML model and the threshold-walk algorithm operate on
 * Indian STATES (see aiml/config/coordinates.py / master_timeseries.csv).
 * Real hyperscalers name their India regions after cities, not states
 * (e.g. AWS ap-south-1 = Mumbai, ap-south-2 = Hyderabad; Azure Central
 * India = Pune, South India = Chennai; GCP asia-south1 = Mumbai,
 * asia-south2 = Delhi NCR) - source-checked August 2026.
 *
 * This file is a DISPLAY layer only: it maps every state the backend
 * knows about to its capital city so the UI reads the way a cloud
 * console does ("Mumbai" instead of "Maharashtra"), and separately
 * flags the handful of states that host a real, named AWS/Azure/GCP
 * region today so that association isn't overstated for the rest.
 * The underlying request/response payloads still use state names -
 * this is purely cosmetic and never silently changes what's sent to
 * the API.
 */

// Same coordinates as aiml/config/coordinates.py (kept in sync manually).
export const STATE_COORDS = {
  "Andhra Pradesh": [16.5062, 80.6480], "Arunachal Pradesh": [27.0844, 93.6053],
  "Assam": [26.1445, 91.7362], "Bihar": [25.5941, 85.1376],
  "Chandigarh": [30.7333, 76.7794], "Chhattisgarh": [21.2514, 81.6296],
  "Delhi": [28.6139, 77.2090], "Goa": [15.4909, 73.8278],
  "Gujarat": [23.2156, 72.6369], "Haryana": [30.7333, 76.7794],
  "Himachal Pradesh": [31.1048, 77.1734], "Jammu and Kashmir": [34.0837, 74.7973],
  "Jharkhand": [23.3441, 85.3096], "Karnataka": [12.9716, 77.5946],
  "Kerala": [8.5241, 76.9366], "Madhya Pradesh": [23.2599, 77.4126],
  "Maharashtra": [19.0760, 72.8777], "Manipur": [24.8170, 93.9368],
  "Meghalaya": [25.5788, 91.8933], "Mizoram": [23.7271, 92.7176],
  "Nagaland": [25.6751, 94.1086], "Odisha": [20.2961, 85.8245],
  "Puducherry": [11.9416, 79.8083], "Punjab": [30.7333, 76.7794],
  "Rajasthan": [26.9124, 75.7873], "Sikkim": [27.3389, 88.6065],
  "Tamil Nadu": [13.0827, 80.2707], "Telangana": [17.3850, 78.4867],
  "Tripura": [23.8315, 91.2868], "Uttar Pradesh": [26.8467, 80.9462],
  "Uttarakhand": [30.3165, 78.0322], "West Bengal": [22.5726, 88.3639],
  "Andaman and Nicobar Islands": [11.6234, 92.7265],
  "Dadra and Nagar Haveli": [20.1809, 73.0169], "Daman and Diu": [20.3974, 72.8328],
};

// State -> capital/major city shown in the UI. Static geography, not
// cloud-specific.
export const STATE_CITY = {
  "Andhra Pradesh": "Amaravati", "Arunachal Pradesh": "Itanagar",
  "Assam": "Guwahati", "Bihar": "Patna",
  "Chandigarh": "Chandigarh", "Chhattisgarh": "Raipur",
  "Delhi": "New Delhi", "Goa": "Panaji",
  "Gujarat": "Gandhinagar", "Haryana": "Chandigarh",
  "Himachal Pradesh": "Shimla", "Jammu and Kashmir": "Srinagar",
  "Jharkhand": "Ranchi", "Karnataka": "Bengaluru",
  "Kerala": "Thiruvananthapuram", "Madhya Pradesh": "Bhopal",
  "Maharashtra": "Mumbai", "Manipur": "Imphal",
  "Meghalaya": "Shillong", "Mizoram": "Aizawl",
  "Nagaland": "Kohima", "Odisha": "Bhubaneswar",
  "Puducherry": "Puducherry", "Punjab": "Chandigarh",
  "Rajasthan": "Jaipur", "Sikkim": "Gangtok",
  "Tamil Nadu": "Chennai", "Telangana": "Hyderabad",
  "Tripura": "Agartala", "Uttar Pradesh": "Lucknow",
  "Uttarakhand": "Dehradun", "West Bengal": "Kolkata",
  "Andaman and Nicobar Islands": "Port Blair",
  "Dadra and Nagar Haveli": "Silvassa", "Daman and Diu": "Daman",
};

// States that host a real, named region from a major hyperscaler
// today (checked against provider docs, August 2026). Everything
// else still gets a city label above, just without a provider badge.
export const CLOUD_REGION_BADGES = {
  "Maharashtra": ["AWS ap-south-1", "GCP asia-south1", "Azure West India"],
  "Telangana": ["AWS ap-south-2", "Azure South Central India"],
  "Delhi": ["GCP asia-south2"],
  "Tamil Nadu": ["Azure South India"],
  // Note: "Pune" (Maharashtra) is Azure's Central India region; both
  // Mumbai and Pune sit in Maharashtra, so the badge is attached at
  // the state level here since the underlying data is state-level.
};

export function cityLabel(state) {
  return STATE_CITY[state] || state;
}

export function regionDisplayName(state) {
  const city = cityLabel(state);
  return city === state ? state : `${city} (${state})`;
}

export function badgesFor(state) {
  return CLOUD_REGION_BADGES[state] || [];
}

// Haversine distance in km - mirrors aiml/tools/geo.py, used client
// side only for the illustrative map/flow visualizations.
export function distanceKm(stateA, stateB) {
  const a = STATE_COORDS[stateA];
  const b = STATE_COORDS[stateB];
  if (!a || !b) return null;
  const R = 6371;
  const [lat1, lon1] = a;
  const [lat2, lon2] = b;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const s =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.asin(Math.sqrt(s));
}
