"""
Real, publicly verifiable lat/lon of each Indian state's capital city.
Used to order candidate regions by actual geographic proximity for the
sequential threshold-walk migration (see threshold_migration.py) - "go
to the most nearby region" is computed from real coordinates, not an
arbitrary list order.
"""

STATE_CAPITAL_COORDS = {
    "Andhra Pradesh": (16.5062, 80.6480), "Arunachal Pradesh": (27.0844, 93.6053),
    "Assam": (26.1445, 91.7362), "Bihar": (25.5941, 85.1376),
    "Chandigarh": (30.7333, 76.7794), "Chhattisgarh": (21.2514, 81.6296),
    "Delhi": (28.6139, 77.2090), "Goa": (15.4909, 73.8278),
    "Gujarat": (23.2156, 72.6369), "Haryana": (30.7333, 76.7794),
    "Himachal Pradesh": (31.1048, 77.1734), "Jammu and Kashmir": (34.0837, 74.7973),
    "Jharkhand": (23.3441, 85.3096), "Karnataka": (12.9716, 77.5946),
    "Kerala": (8.5241, 76.9366), "Madhya Pradesh": (23.2599, 77.4126),
    "Maharashtra": (19.0760, 72.8777), "Manipur": (24.8170, 93.9368),
    "Meghalaya": (25.5788, 91.8933), "Mizoram": (23.7271, 92.7176),
    "Nagaland": (25.6751, 94.1086), "Odisha": (20.2961, 85.8245),
    "Puducherry": (11.9416, 79.8083), "Punjab": (30.7333, 76.7794),
    "Rajasthan": (26.9124, 75.7873), "Sikkim": (27.3389, 88.6065),
    "Tamil Nadu": (13.0827, 80.2707), "Telangana": (17.3850, 78.4867),
    "Tripura": (23.8315, 91.2868), "Uttar Pradesh": (26.8467, 80.9462),
    "Uttarakhand": (30.3165, 78.0322), "West Bengal": (22.5726, 88.3639),
    "Andaman and Nicobar Islands": (11.6234, 92.7265),
}
