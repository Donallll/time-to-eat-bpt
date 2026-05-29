import math
import json
import urllib.request
import logging

logger = logging.getLogger(__name__)

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    """
    Returns straight-line distance in kilometers between two GPS coordinates.
    Uses the Haversine formula.
    """
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2)**2
    return 2 * R * math.asin(math.sqrt(a))

def estimated_road_distance_and_time(straight_km: float, mode: str = "foot", correction_factor: float = 1.35):
    """
    Applies a road-path correction to straight-line distance and estimates travel time.
    Speeds: foot=5km/h, bike=15km/h, car=30km/h (urban with stops).
    Returns (road_km: float, minutes: int).
    """
    road_km = straight_km * correction_factor
    speeds = {"foot": 5.0, "bike": 15.0, "car": 30.0, "transit": 25.0}
    speed = speeds.get(mode, 5.0)
    minutes = round((road_km / speed) * 60)
    return road_km, minutes

def get_osrm_routing_data(lat1, lon1, lat2, lon2, mode="foot"):
    """
    Fetches real-world distance and duration from OSRM for a specific mode.
    Modes: 'foot', 'bike', 'car'
    Returns (road_km: float, duration_minutes: int).
    Falls back to mathematical estimation if API fails.
    """
    # Mapping our internal modes to OSRM endpoint naming and profile names
    # OpenStreetMap Germany endpoint structure: 
    # https://routing.openstreetmap.de/{endpoint}/route/v1/{profile}/{coords}
    profile_map = {
        "foot": ("routed-foot", "foot"),
        "bike": ("routed-bike", "bike"),
        "car": ("routed-car", "car")
    }
    
    endpoint, profile = profile_map.get(mode, profile_map["foot"])
    
    # OSRM expects [lon,lat;lon,lat]
    url = f"https://routing.openstreetmap.de/{endpoint}/route/v1/{profile}/{lon1},{lat1};{lon2},{lat2}?overview=false"
    
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            data = json.loads(response.read().decode())
            
        if data.get("code") == "Ok" and data.get("routes"):
            route = data["routes"][0]
            road_km = route["distance"] / 1000.0
            duration_minutes = round(route["duration"] / 60.0)
            return road_km, duration_minutes
            
    except Exception as e:
        logger.error(f"OSRM API call failed ({mode}): {e}. Falling back to estimation.")
    
    # Fallback to mathematical estimation (always assumes walking speed for fallback)
    straight_km = haversine_km(lat1, lon1, lat2, lon2)
    return estimated_road_distance_and_time(straight_km)

def google_maps_url(dest_lat: float, dest_lon: float, mode: str = "foot") -> str:
    """Returns a Google Maps directions deep link for the given mode."""
    travelmode = {"foot": "walking", "bike": "bicycling", "car": "driving", "transit": "transit"}.get(mode, "walking")
    return f"https://www.google.com/maps/dir/?api=1&destination={dest_lat},{dest_lon}&travelmode={travelmode}"
