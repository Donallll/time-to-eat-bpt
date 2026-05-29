import json
import os
import threading
from typing import Dict, Any, List, Optional

DATA_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data.json")
# Thread lock for atomic file operations
_lock = threading.Lock()

def _load_data() -> Dict[str, Any]:
    """Reads the JSON file and returns its content. Creates file if missing."""
    if not os.path.exists(DATA_FILE):
        initial_data = {"users": {}, "restaurants": {}}
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(initial_data, f, indent=4)
        return initial_data
    
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {"users": {}, "restaurants": {}}

def _save_all_data(data: Dict[str, Any]):
    """Writes the entire data dictionary back to the JSON file."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_user(user_id: str) -> Dict[str, Any]:
    """Retrieves a user by ID. Creates a default user if not found."""
    with _lock:
        data = _load_data()
        if user_id not in data["users"]:
            data["users"][user_id] = {
                "user_id": user_id,
                "display_name": "",
                "_profile_fetched": False,
                "notifications_enabled": True,
                "notification_times": ["12:00", "18:00"],
                "search_radius_km": 1.0,
                "happiness_points": 0,
                "unique_restaurants_visited": [],
                "same_restaurant_counts": {},
                "badges": [],
                "spending_log": [],
                "last_search_results": [],
                "last_shown_restaurant_id": None,
                "last_user_lat": None,
                "last_user_lon": None,
                "last_search_result": None,
                "last_checkin_id": None,
                "last_rating": None,
                "pending_log": None,
                "search_criteria": None,
                "conversation_state": "IDLE",
                "pending_restaurant": None,
                "tag_presets": {
                    "Occasion": ["Regular Meal", "Snacks", "Desserts", "Drinks"],
                    "Cuisine": ["Taiwanese", "Japanese", "Western", "SE Asian"],
                    "Setting": ["Breakfast", "Night Market", "Dinner", "Café"],
                    "Craving": ["Rice", "Noodles", "Soup/Pot", "Light"]
                }
            }
            _save_all_data(data)
        else:
            # Migration for existing users
            user = data["users"][user_id]
            modified = False
            if "spending_log" not in user:
                user["spending_log"] = []
                modified = True
            if "last_search_results" not in user:
                user["last_search_results"] = []
                modified = True
            if "pending_log" not in user:
                user["pending_log"] = None
                modified = True
            if "search_criteria" not in user:
                user["search_criteria"] = None
                modified = True
            if "tag_presets" not in user:
                user["tag_presets"] = {
                    "Occasion": ["Regular Meal", "Snacks", "Desserts", "Drinks"],
                    "Cuisine": ["Taiwanese", "Japanese", "Western", "SE Asian"],
                    "Setting": ["Breakfast", "Night Market", "Dinner", "Café"],
                    "Craving": ["Rice", "Noodles", "Fried", "Soup/Pot", "Light"]
                }
                modified = True
            else:
                # Migration to new category keys if needed
                presets = user["tag_presets"]
                if "A" in presets:
                    user["tag_presets"] = {
                        "Occasion": ["Regular Meal", "Snacks", "Desserts", "Drinks"],
                        "Cuisine": ["Taiwanese", "Japanese", "Western", "SE Asian"],
                        "Setting": ["Breakfast", "Night Market", "Dinner", "Café"],
                        "Craving": ["Rice", "Noodles", "Fried", "Soup/Pot", "Light"]
                    }
                    modified = True
            if modified:
                _save_all_data(data)
        return data["users"][user_id]

def save_user(user_id: str, user_dict: Dict[str, Any]):
    """Saves/Updates user data."""
    with _lock:
        data = _load_data()
        data["users"][user_id] = user_dict
        _save_all_data(data)

def get_restaurant(restaurant_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a restaurant by ID."""
    with _lock:
        data = _load_data()
        return data["restaurants"].get(restaurant_id)

def save_restaurant(restaurant_id: str, restaurant_dict: Dict[str, Any]):
    """Saves/Updates restaurant data."""
    with _lock:
        data = _load_data()
        data["restaurants"][restaurant_id] = restaurant_dict
        _save_all_data(data)

def get_user_restaurants(user_id: str) -> List[Dict[str, Any]]:
    """Returns all restaurants belonging to a specific user."""
    with _lock:
        data = _load_data()
        return [r for r in data["restaurants"].values() if r["user_id"] == user_id]

def delete_restaurant(restaurant_id: str):
    """Deletes a restaurant from storage."""
    with _lock:
        data = _load_data()
        if restaurant_id in data["restaurants"]:
            del data["restaurants"][restaurant_id]
            _save_all_data(data)

def get_all_users() -> Dict[str, Dict[str, Any]]:
    """Retrieves all users (useful for scheduled jobs)."""
    with _lock:
        data = _load_data()
        return data["users"]
