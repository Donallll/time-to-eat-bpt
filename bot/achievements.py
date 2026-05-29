from typing import List, Dict, Any
from datetime import datetime
from . import storage

def _is_late_night(added_at: str) -> bool:
    try:
        hour = datetime.fromisoformat(added_at).hour
        return hour >= 21 or hour < 3
    except (ValueError, AttributeError):
        return False

def _has_photo(visit: dict) -> bool:
    return bool(visit.get("photo_id") or visit.get("has_photo"))

BADGES = [
    {
        "id": "big_foodie",
        "name": "You Big Foodie 🌍",
        "description": "Visited 100 different restaurants.",
        "check": lambda user, restaurants: len(user.get("unique_restaurants_visited", [])) >= 100
    },
    {
        "id": "creature_of_habit",
        "name": "Why Do You Eat This Every Meal? 🏪",
        "description": "Visited the same restaurant 100 times.",
        "check": lambda user, restaurants: any(v >= 100 for v in user.get("same_restaurant_counts", {}).values())
    },
    {
        "id": "explorer_10",
        "name": "Adventurous Eater 🗺️",
        "description": "Visited 10 different restaurants.",
        "check": lambda user, restaurants: len(user.get("unique_restaurants_visited", [])) >= 10
    },
    {
        "id": "regular_25",
        "name": "The Regular 🪑",
        "description": "Visited the same restaurant 25 times.",
        "check": lambda user, restaurants: any(v >= 25 for v in user.get("same_restaurant_counts", {}).values())
    },
    {
        "id": "photographer",
        "name": "Food Photographer 📸",
        "description": "Logged a photo meal at 10 different restaurants.",
        "check": lambda user, restaurants: len(set(
            r["id"] for r in restaurants
            if any(_has_photo(v) for v in r.get("visit_history", []))
        )) >= 10
    },
    {
        "id": "night_owl",
        "name": "Night Owl 🦉",
        "description": "Saved 5 or more restaurants after 9 PM.",
        "check": lambda user, restaurants: sum(
            1 for r in restaurants if _is_late_night(r.get("added_at", ""))
        ) >= 5
    },
    {
        "id": "food_scout",
        "name": "Food Scout 🔍",
        "description": "Saved 5 restaurants to your food map.",
        "check": lambda user, restaurants: len(restaurants) >= 5
    },
    {
        "id": "food_cartographer",
        "name": "Food Cartographer 📍",
        "description": "Saved 25 restaurants to your food map.",
        "check": lambda user, restaurants: len(restaurants) >= 25
    },
]

def check_achievements(user_id: str) -> List[Dict[str, Any]]:
    user = storage.get_user(user_id)
    restaurants = storage.get_user_restaurants(user_id)

    newly_unlocked = []
    for badge in BADGES:
        if badge["id"] not in user.get("badges", []):
            if badge["check"](user, restaurants):
                newly_unlocked.append(badge)
                user.setdefault("badges", []).append(badge["id"])

    if newly_unlocked:
        storage.save_user(user_id, user)

    return newly_unlocked
