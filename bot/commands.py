import uuid
import re
import random
from datetime import datetime, timedelta
from linebot.v3.messaging import (
    MessagingApi,
    TextMessage,
    QuickReply,
    QuickReplyItem,
    PostbackAction,
    FlexMessage,
    FlexContainer
)
from . import storage
from . import distance
from . import achievements

def cmd_show_settings(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    notify_status = "Enabled ✅" if user.get("notifications_enabled", True) else "Disabled ❌"
    radius = user.get("search_radius_km", 5.0)

    flex_contents = {
        "type": "bubble",
        "header": {"type": "box", "layout": "vertical", "contents": [{"type": "text", "text": "⚙️ SETTINGS", "weight": "bold", "color": "#3498DB", "size": "lg"}]},
        "body": {
            "type": "box", "layout": "vertical", "spacing": "md",
            "contents": [
                {"type": "text", "text": f"🔔 Notifications: {notify_status}", "size": "sm"},
                {"type": "text", "text": f"📍 Search Radius: {radius} km", "size": "sm"},
                {"type": "separator", "margin": "md"}
            ]
        },
        "footer": {
            "type": "box", "layout": "vertical", "spacing": "sm",
            "contents": [
                {"type": "button", "action": {"type": "postback", "label": "Toggle Notifications", "data": "set:toggle_notify"}, "style": "secondary"},
                {"type": "button", "action": {"type": "postback", "label": "Change Search Radius", "data": "set:radius_start"}, "style": "secondary"}
            ]
        }
    }
    return FlexMessage(alt_text="Settings Menu", contents=FlexContainer.from_dict(flex_contents))

def cmd_show_help(user_id, api: MessagingApi):
    text = (
        "🌟 MAIN FEATURES 🌟\n"
        "═══════════════════════\n"
        "🍽️ Save Restaurant (/save)\n"
        "🎲 Find Food Now (/find)\n"
        "📋 Saved Places List (/list)\n"
        "🏆 Badges (/badges)\n"
        "⚙️ Settings (/settings)\n"
        "💡 More (/help)\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "💬 TEXT COMMANDS\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🚀 /go [name]\n"
        "↳ Navigate to a specific restaurant.\n\n"
        "💸 /spend [amount] [description]\n"
        "↳ Log food spending.\n\n"
        "✏️ /rename [number] [new name]\n"
        "↳ Rename a saved place.\n\n"
        "🗑️ /delete [name]\n"
        "↳ Delete a saved place.\n\n"
        "🔍 /find [criteria]\n"
        "↳ Search for food by cuisine/tag.\n\n"
        "🛠️ /customize\n"
        "↳ Update saving tag buttons.\n\n"
        "📊 /stats\n"
        "↳ View your dining statistics.\n\n"
        "🧠 /memories\n"
        "↳ View your dining memories.\n\n"
        "📸 /photos\n"
        "↳ View meals you logged with a photo.\n\n"
        "📖 /tutorial\n"
        "↳ View the tutorial.\n\n"
        "📏 /radius\n"
        "↳ Set your search radius.\n\n"
        "🔔 /toggle\n"
        "↳ Toggle notifications.\n\n"
        "🔄 /reset\n"
        "↳ Reset your current conversation state."
    )
    return TextMessage(text=text)


def cmd_show_badge_info(user_id, api: MessagingApi):
    return TextMessage(text=(
        "🏆 Badge Criteria\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🔍 Scout — Save 5 restaurants\n"
        "📍 Cartographer — Save 25 restaurants\n"
        "🗺️ Explorer — Check in at 10 different spots\n"
        "🌍 Big Foodie — Check in at 100 different spots\n"
        "🪑 Regular — Visit the same place 25 times\n"
        "🏪 Habitual — Visit the same place 100 times\n"
        "🦉 Night Owl — Save 5 restaurants after 9 PM\n"
        "📸 Photographer — Log a photo meal at 10 spots"
    ))

GUILT_TRIP_BY_MODE = {
    "foot": [
        "🚶 It's only a {time}-minute walk, stop being lazy!",
        "🚶 It's getting cold, why aren't you here yet? 🥺",
        "🚶 A {time}-minute walk is good for your digestion anyway."
    ],
    "bike": [
        "🚲 Just a {time}-minute bike ride! Pedaling makes you hungrier.",
        "🚲 The wind in your hair, a {time}-minute ride, and then food. Perfect.",
        "🚲 Stop deliberating. Your bike is already waiting."
    ],
    "car": [
        "🛵 It's a {time}-minute ride. Grab your helmet and go!",
        "🛵 Fate chose this restaurant. It's only {time} minutes away by motor.",
        "🛵 You saved this for a reason. {time} minutes and you're there!"
    ],
    "transit": [
        "🚌 Hop on! About {time} minutes by bus or MRT.",
        "🚇 {time} minutes on transit. Find a seat and daydream about food.",
        "🚌 The bus doesn't wait, but the food will. {time} minutes!"
    ]
}

def cmd_start_save(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    user["conversation_state"] = "AWAITING_LOCATION_SAVE"
    storage.save_user(user_id, user)
    return TextMessage(text="📍 Please share a location pin in this chat.\n\n🍴 I'll save it to your food map!")

def cmd_receive_location_for_save(user_id, lat, lon, address, title, api: MessagingApi):
    user = storage.get_user(user_id)
    name = title or address or "Unnamed Restaurant"

    rests = storage.get_user_restaurants(user_id)
    for r in rests:
        if distance.haversine_km(lat, lon, r["lat"], r["lon"]) < 0.1:
            user["pending_restaurant"] = {
                "lat": lat, "lon": lon, "address": address or "", "name": name, "tags": []
            }
            user["conversation_state"] = "AWAITING_DUPLICATE_CONFIRM"
            storage.save_user(user_id, user)
            quick_reply = QuickReply(items=[
                QuickReplyItem(action=PostbackAction(label="Save Anyway", data="confirm_save", display_text="Save Anyway")),
                QuickReplyItem(action=PostbackAction(label="Cancel", data="cancel_save", display_text="Cancel"))
            ])
            return TextMessage(text=f"⚠️ You already have '{r['name']}' saved very close! Save anyway?", quick_reply=quick_reply)

    is_address_like = any(char.isdigit() for char in name) and ("," in name or " " in name)

    user["pending_restaurant"] = {
        "lat": lat, "lon": lon, "address": address, "name": name, "tags": []
    }

    if is_address_like or not title:
        user["conversation_state"] = "SAVING_NAME_OVERRIDE"
        storage.save_user(user_id, user)
        return TextMessage(text=f"📍 I detected an address: {name}\n\nWould you like to give this spot a nickname?\n\n(Type the nickname, or 'skip' to use the address)")
    else:
        storage.save_user(user_id, user)
        return cmd_prompt_saving_step(user_id, 1, api)

def cmd_receive_name(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_restaurant"):
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ Something went wrong. Let's start over.")

    if text.lower() != "skip":
        user["pending_restaurant"]["name"] = text

    storage.save_user(user_id, user)
    return cmd_prompt_saving_step(user_id, 1, api)

_SAVING_STEPS = {
    1: {"key": "Occasion",  "prompt": "🍴 What's the occasion for this spot?",     "hint": "A heavy regular meal, or just a quick boba run?",  "state": "SAVING_STEP_1"},
    2: {"key": "Cuisine",   "prompt": "🌍 What type of cuisine is this?",           "hint": "Japanese, Western, Taiwanese...",                  "state": "SAVING_STEP_2"},
    3: {"key": "Setting",   "prompt": "🏘️ What's the setting or time context?",     "hint": "Breakfast, Lunch, or Dinner?",                     "state": "SAVING_STEP_3"},
    4: {"key": "Craving",   "prompt": "😋 What specific craving does this satisfy?","hint": "Are you feeling like hot soup or something fried?", "state": "SAVING_STEP_4"},
}

def cmd_prompt_saving_step(user_id, step, api: MessagingApi):
    user = storage.get_user(user_id)
    presets = user.get("tag_presets", {})

    step_info = _SAVING_STEPS[step]
    user["conversation_state"] = step_info["state"]
    storage.save_user(user_id, user)

    labels = presets.get(step_info["key"], [])
    quick_reply_items = [
        QuickReplyItem(action=PostbackAction(label=label, data=f"save_tag:{step}:{label}", display_text=label))
        for label in labels
    ]
    quick_reply_items.append(
        QuickReplyItem(action=PostbackAction(label="Skip ⏩", data=f"save_tag:{step}:skip", display_text="Skip"))
    )

    preset_examples = ", ".join(labels[:3])
    full_prompt = (
        f"{step_info['prompt']}\n\n"
        f"{step_info['hint']}\n\n"
        f"✨ Suggested: {preset_examples}\n\n"
        "💡 Tap a button or type your own tag. Type 'skip' to skip this step."
    )
    return TextMessage(text=full_prompt, quick_reply=QuickReply(items=quick_reply_items))

def cmd_receive_saving_tag(user_id, step, tag, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_restaurant"):
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ Something went wrong. Let's start over.")

    if tag.lower() != "skip" and not tag.lower().startswith("/"):
        user["pending_restaurant"]["tags"].append(tag)

    storage.save_user(user_id, user)

    if step < 4:
        return cmd_prompt_saving_step(user_id, step + 1, api)
    else:
        return cmd_finish_categorization(user_id, api)

def cmd_finish_categorization(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    user["conversation_state"] = "AWAITING_VISITED_STATUS"
    storage.save_user(user_id, user)

    quick_reply = QuickReply(items=[
        QuickReplyItem(action=PostbackAction(label="Yes, I've been here", data="visit:yes", display_text="Yes")),
        QuickReplyItem(action=PostbackAction(label="No, not yet", data="visit:no", display_text="No"))
    ])
    return TextMessage(text="🍴 Have you been to this place before?", quick_reply=quick_reply)

def cmd_show_customize(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    presets = user.get("tag_presets", {})
    categories = ["Occasion", "Cuisine", "Setting", "Craving"]

    lines = [
        "⚙️ CUSTOMIZE YOUR BUTTONS\n",
        "You can change the labels on your saving buttons to match your taste!\n",
        "------------------------------------------------------"
    ]
    for i, key in enumerate(categories, 1):
        labels = presets.get(key, [])
        lines.append(f"{i}. {key}:\n   ↳ {', '.join(labels)}")

    lines.append("\n📖 HOW TO UPDATE:")
    lines.append("Type '/customize' followed by the step number and your new labels separated by ', '.")
    lines.append("Example: /customize 2 Japanese, Korean, Italian")
    lines.append("\n✨ Your buttons will update instantly!")

    return TextMessage(text="\n".join(lines))

def cmd_update_customize(user_id, text, api: MessagingApi):
    match = re.match(r"/customize\s+(\d+)\s+(.+)", text, re.IGNORECASE)
    if not match:
        return TextMessage(text="📖 Usage: /customize [1-4] [Tag1, Tag2, Tag3]\n\nExample: /customize 2 Japanese, Korean, Italian")

    try:
        idx = int(match.group(1))
        keys = ["Occasion", "Cuisine", "Setting", "Craving"]
        if not (1 <= idx <= 4):
            raise ValueError
        key = keys[idx - 1]
        new_items = [t.strip()[:20] for t in match.group(2).split(',') if t.strip()]
    except (ValueError, IndexError):
        return TextMessage(text="❌ Invalid input. Please check the format and try again.")

    user = storage.get_user(user_id)
    user["tag_presets"][key] = new_items
    storage.save_user(user_id, user)

    return TextMessage(text=f"✅ {key} presets updated!\n\nNew buttons: {', '.join(new_items)}")

def cmd_receive_visited_status(user_id, visited_str, api: MessagingApi):
    user = storage.get_user(user_id)
    pending = user.get("pending_restaurant")
    if not pending:
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ Error: No restaurant pending.")

    rest_id = str(uuid.uuid4())
    restaurant = {
        "id": rest_id,
        "user_id": user_id,
        "name": pending["name"],
        "lat": pending["lat"],
        "lon": pending["lon"],
        "category": pending["tags"][0] if pending["tags"] else "General",
        "tags": pending["tags"],
        "visited": visited_str == "yes",
        "cooldown_until": None,
        "total_visits": 1 if visited_str == "yes" else 0,
        "added_at": datetime.now().isoformat(),
        "visit_history": []
    }

    storage.save_restaurant(rest_id, restaurant)

    if visited_str == "yes" and rest_id not in user.get("unique_restaurants_visited", []):
        user.setdefault("unique_restaurants_visited", []).append(rest_id)

    user["pending_restaurant"] = None
    user["conversation_state"] = "IDLE"
    storage.save_user(user_id, user)

    new_badges = achievements.check_achievements(user_id)

    status_msg = "Saved to your regulars! ✅" if restaurant["visited"] else "Added to your wishlist! 📝"
    replies = [TextMessage(text=f"✨ {status_msg}\n\n📍 {restaurant['name']} is now in your food map.")]
    for badge in new_badges:
        replies.append(TextMessage(text=f"🏆 Achievement Unlocked: {badge['name']}!\n{badge['description']}"))
    return replies[:5]

def cmd_receive_tags(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    user["conversation_state"] = "IDLE"
    storage.save_user(user_id, user)
    return TextMessage(text="Use the menu buttons to get started! 👇")

def cmd_find_food_start(user_id, api: MessagingApi, criteria=None):
    user = storage.get_user(user_id)
    user["conversation_state"] = "AWAITING_LOCATION_SEARCH"
    user["search_criteria"] = criteria.lower() if criteria else None
    storage.save_user(user_id, user)

    if criteria:
        return TextMessage(text=f"📍 Please send me your location.\n\n🔍 I will find you the best '{criteria}' nearby! 😋")
    return TextMessage(text="📍 Please send me your location.\n\n🍴 I will find you a spot with excellent food!\n\n💡 Tip: Use /go [name] if you want to head to a specific restaurant immediately! (e.g. /go Ramen Shop)")

def cmd_perform_search(user_id, lat, lon, api: MessagingApi):
    user = storage.get_user(user_id)
    restaurants = storage.get_user_restaurants(user_id)
    criteria = user.get("search_criteria")

    user["conversation_state"] = "IDLE"
    user["search_criteria"] = None
    storage.save_user(user_id, user)

    if not restaurants:
        return TextMessage(text="📍 You have no saved restaurants yet!\n\n🍽️ Tap 'Save Restaurant' to start building your food map.")

    candidates = []
    now = datetime.now()

    if criteria and criteria.startswith("id:"):
        target_id = criteria[3:]
        target = storage.get_restaurant(target_id)
        if target:
            candidates = [target]

    if not candidates:
        for r in restaurants:
            if r.get("cooldown_until"):
                if now < datetime.fromisoformat(r["cooldown_until"]):
                    continue
            if criteria:
                tags = [t.lower() for t in r.get("tags", [])]
                name = r["name"].lower()
                cat = r.get("category", "").lower()
                if criteria not in tags and criteria not in name and criteria not in cat:
                    continue
            dist = distance.haversine_km(lat, lon, r["lat"], r["lon"])
            if dist <= user["search_radius_km"]:
                candidates.append(r)

    if not candidates:
        if criteria and not criteria.startswith("id:"):
            return TextMessage(text=f"😔 I couldn't find any '{criteria}' within {user['search_radius_km']}km that isn't on cooldown.\n\n🔍 Please try something else!")

        all_dists = [(distance.haversine_km(lat, lon, r["lat"], r["lon"]), r) for r in restaurants]
        closest_dist, _ = min(all_dists, key=lambda x: x[0])
        road_km, _ = distance.estimated_road_distance_and_time(closest_dist)
        return TextMessage(text=f"😔 No saved restaurants within {user['search_radius_km']}km right now.\n\n📍 The closest one is {road_km:.1f}km away. Go discover somewhere new and save it!")

    target = random.choice(candidates)
    user["last_search_results"] = [c["id"] for c in candidates]
    user["last_user_lat"] = lat
    user["last_user_lon"] = lon
    user["last_shown_restaurant_id"] = target["id"]
    storage.save_user(user_id, user)
    return _build_suggestion_card(target, len(candidates) > 1)

def cmd_reroll(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    candidate_ids = user.get("last_search_results", [])
    if not candidate_ids:
        return TextMessage(text="❌ No search context found. Please send your location again!")

    if len(candidate_ids) <= 1:
        return TextMessage(text="🎲 That was the only spot nearby! Try increasing your search radius in Settings.")

    current_id = user.get("last_shown_restaurant_id")
    available = [rid for rid in candidate_ids if rid != current_id] or candidate_ids

    new_id = random.choice(available)
    user["last_shown_restaurant_id"] = new_id
    storage.save_user(user_id, user)

    target = storage.get_restaurant(new_id)
    if not target:
        # Restaurant was deleted — remove stale ID and try again with what's left
        remaining = [rid for rid in candidate_ids if rid != new_id]
        user["last_search_results"] = remaining
        storage.save_user(user_id, user)
        if not remaining:
            return TextMessage(text="❌ All nearby spots seem to have been deleted. Please search again!")
        target = storage.get_restaurant(random.choice(remaining))
        if not target:
            return TextMessage(text="❌ Could not load restaurant. Please search again!")

    return _build_suggestion_card(target, len(candidate_ids) > 1)

def _build_suggestion_card(target, can_reroll):
    visit_count = target.get("total_visits", 0)
    visit_text = f"🍜 You've been here {visit_count} time{'s' if visit_count != 1 else ''}" if visit_count > 0 else "🌟 New spot — you've never been here!"
    tags_text = "🏷️ " + ", ".join(target.get("tags", [])) if target.get("tags") else "📍 Saved Location"

    footer_contents = [
        {"type": "button", "action": {"type": "postback", "label": "Let's Go! 🗺️", "data": f"search:go:{target['id']}"}, "style": "primary"},
    ]
    if can_reroll:
        footer_contents.append({"type": "button", "action": {"type": "postback", "label": "Reroll 🎲", "data": "search:reroll"}, "style": "secondary", "margin": "sm"})

    flex_contents = {
      "type": "bubble",
      "body": {
        "type": "box", "layout": "vertical", "spacing": "sm",
        "contents": [
          {"type": "text", "text": "🍴 SUGGESTION", "weight": "bold", "color": "#E67E22", "size": "sm"},
          {"type": "text", "text": target["name"], "weight": "bold", "size": "xl", "margin": "sm", "wrap": True},
          {"type": "text", "text": tags_text, "size": "sm", "color": "#888888"},
          {"type": "text", "text": visit_text, "size": "sm", "color": "#888888"},
          {"type": "separator", "margin": "md"},
          {"type": "text", "text": "Does this work for you?", "margin": "md", "size": "sm", "color": "#555555"}
        ]
      },
      "footer": {
        "type": "box", "layout": "vertical", "spacing": "sm", "contents": footer_contents
      }
    }
    return FlexMessage(alt_text=f"Suggestion: {target['name']}", contents=FlexContainer.from_dict(flex_contents))

def cmd_prepare_modes(user_id, restaurant_id, api: MessagingApi):
    user = storage.get_user(user_id)
    target = storage.get_restaurant(restaurant_id)
    if not target:
        return TextMessage(text="❌ Restaurant not found.")

    user["last_search_result"] = {
        "user_lat": user.get("last_user_lat"),
        "user_lon": user.get("last_user_lon"),
        "target_id": target["id"]
    }
    storage.save_user(user_id, user)

    quick_reply = QuickReply(items=[
        QuickReplyItem(action=PostbackAction(label="🚶 Walking", data="mode:foot", display_text="Walking")),
        QuickReplyItem(action=PostbackAction(label="🚲 Biking", data="mode:bike", display_text="Biking")),
        QuickReplyItem(action=PostbackAction(label="🛵 Scooter/Car", data="mode:car", display_text="Scooter/Car")),
        QuickReplyItem(action=PostbackAction(label="🚌 Bus/MRT", data="mode:transit", display_text="Bus/MRT")),
    ])
    return TextMessage(text=f"How are we getting to {target['name']}? 🗺️", quick_reply=quick_reply)

def cmd_delete_restaurant(user_id, text, api: MessagingApi):
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        return TextMessage(text="📖 Usage: /delete [number] or /delete [name]")

    query = parts[1].strip()
    rests = storage.get_user_restaurants(user_id)
    rests.sort(key=lambda x: x["name"])

    try:
        idx = int(query) - 1
        if not (0 <= idx < len(rests)):
            return TextMessage(text="❌ Number out of range. Use /list to see your spots.")
        target = rests[idx]
    except ValueError:
        matches = [r for r in rests if query.lower() in r["name"].lower()]
        if not matches:
            return TextMessage(text=f"❓ Could not find '{query}'. Use /list to see your spots.")
        if len(matches) > 1:
            match_list = "\n".join([f"• {m['name']}" for m in matches[:5]])
            return TextMessage(text=f"🔍 Multiple matches — be more specific or use /delete [number]:\n\n{match_list}")
        target = matches[0]

    storage.delete_restaurant(target["id"])
    return TextMessage(text=f"🗑️ Deleted '{target['name']}' from your food map.")

def _fmt_cooldown(remaining: timedelta) -> str:
    secs = int(remaining.total_seconds())
    h, m = secs // 3600, (secs % 3600) // 60
    return f"{h}h {m}m" if h > 0 else f"{m}m"

def cmd_list_places(user_id, text, api: MessagingApi):
    rests = storage.get_user_restaurants(user_id)
    if not rests:
        return TextMessage(text="📍 Your food map is empty!\n\n🍽️ Start by saving some places.")

    now = datetime.now()
    rests.sort(key=lambda x: x["name"])

    visited_count = sum(1 for r in rests if r.get("visited", False))
    unvisited_count = len(rests) - visited_count
    on_cooldown_count = 0

    rows = []
    for i, r in enumerate(rests, 1):
        visits = r.get("total_visits", 0)
        cooldown = r.get("cooldown_until")
        on_cooldown = False

        if cooldown:
            cooldown_dt = datetime.fromisoformat(cooldown)
            if now < cooldown_dt:
                time_str = _fmt_cooldown(cooldown_dt - now)
                status_text = f"🔴 {time_str}"
                status_color = "#E74C3C"
                on_cooldown = True
                on_cooldown_count += 1

        if not on_cooldown:
            if not r.get("visited", False):
                status_text = "⏳ Wishlist"
                status_color = "#E67E22"
            elif visits > 0:
                status_text = f"✅ {visits} visit{'s' if visits != 1 else ''}"
                status_color = "#27AE60"
            else:
                status_text = "✅ Visited"
                status_color = "#27AE60"

        rows.append({
            "type": "box", "layout": "horizontal", "margin": "sm",
            "contents": [
                {
                    "type": "text",
                    "text": f"{i}. {r['name']}",
                    "weight": "bold", "size": "sm", "flex": 1, "wrap": True
                },
                {
                    "type": "text",
                    "text": status_text,
                    "size": "xs", "color": status_color,
                    "flex": 0, "align": "end", "gravity": "center", "wrap": False
                }
            ]
        })

    body_contents = [
        {"type": "text", "text": f"🍴 Your Food Map  ({len(rests)} spots)", "weight": "bold", "size": "md"},
        {"type": "text", "text": f"✅ {visited_count} visited  ·  ⏳ {unvisited_count} wishlist", "size": "xs", "color": "#888888", "margin": "xs"},
        {"type": "separator", "margin": "sm"},
        *rows,
    ]
    if on_cooldown_count:
        body_contents.append({"type": "separator", "margin": "sm"})
        body_contents.append({
            "type": "text",
            "text": f"🔴 {on_cooldown_count} spot{'s' if on_cooldown_count != 1 else ''} on cooldown",
            "size": "xs", "color": "#E74C3C", "margin": "xs"
        })

    flex_contents = {
        "type": "bubble",
        "body": {
            "type": "box", "layout": "vertical", "spacing": "none",
            "contents": body_contents
        },
        "footer": {
            "type": "box", "layout": "vertical",
            "contents": [
                {"type": "text", "text": "💡 /delete [number] · /rename [number] [new name]",
                 "size": "xs", "color": "#AAAAAA", "wrap": True}
            ]
        }
    }
    return FlexMessage(
        alt_text=f"Your Food Map ({len(rests)} spots)",
        contents=FlexContainer.from_dict(flex_contents)
    )

def cmd_rename_restaurant(user_id, text, api: MessagingApi):
    parts = text.split(maxsplit=2)
    if len(parts) < 3:
        return TextMessage(text="📖 Usage: /rename [Number] [New Name]")

    try:
        idx = int(parts[1]) - 1
        new_name = parts[2].strip()
    except ValueError:
        return TextMessage(text="❌ Invalid number.")

    rests = storage.get_user_restaurants(user_id)
    rests.sort(key=lambda x: x["name"])  # same order as /list

    if not (0 <= idx < len(rests)):
        return TextMessage(text="❌ Number out of range.")

    target = rests[idx]
    old_name = target["name"]
    target["name"] = new_name
    storage.save_restaurant(target["id"], target)

    # Backfill restaurant_id into any log entries that were linked by the old name text,
    # so memories/photos will now follow this restaurant's name dynamically going forward.
    user = storage.get_user(user_id)
    backfilled = False
    for entry in user.get("spending_log", []):
        if not entry.get("restaurant_id") and entry.get("description", "").strip() == old_name.strip():
            entry["restaurant_id"] = target["id"]
            backfilled = True
    if backfilled:
        storage.save_user(user_id, user)

    return TextMessage(text=f"✅ Renamed to '{new_name}'.")

def cmd_spend_tracker(user_id, text, api: MessagingApi):
    parts = text.split(maxsplit=2)
    if len(parts) < 2:
        return cmd_show_stats(user_id, api)

    try:
        amount = float(parts[1])
        description = parts[2] if len(parts) > 2 else "Food/Snack"

        user = storage.get_user(user_id)
        user.setdefault("spending_log", []).append({
            "date": datetime.now().isoformat(),
            "amount": amount,
            "description": description
        })
        storage.save_user(user_id, user)

        return TextMessage(text=f"💸 Logged: ${amount} for {description}.\n\nYour wallet feels lighter! 😅")
    except ValueError:
        return TextMessage(text="📖 Usage: /spend [amount] [description]\n\nExample: /spend 150 snacks")

def cmd_execute_routing(user_id, mode, api: MessagingApi):
    user = storage.get_user(user_id)
    search_context = user.get("last_search_result")

    if not search_context:
        return TextMessage(text="❓ Oops! I lost your search results. Can you send your location again?")

    target = storage.get_restaurant(search_context["target_id"])
    if not target:
        return TextMessage(text="❌ Restaurant not found anymore!")

    lat, lon = search_context["user_lat"], search_context["user_lon"]
    straight_km = distance.haversine_km(lat, lon, target["lat"], target["lon"])
    road_km, duration_min = distance.estimated_road_distance_and_time(straight_km, mode=mode)
    gmaps_url = distance.google_maps_url(target["lat"], target["lon"], mode)

    variants = GUILT_TRIP_BY_MODE.get(mode, GUILT_TRIP_BY_MODE["foot"])
    guilt_trip = random.choice(variants).replace("{time}", str(duration_min))

    mode_emoji = {"foot": "🚶", "bike": "🚲", "car": "🛵", "transit": "🚌"}.get(mode, "📍")
    category = (target.get("category") or "food").capitalize()

    flex_contents = {
      "type": "bubble",
      "body": {
        "type": "box", "layout": "vertical", "spacing": "md",
        "contents": [
          {"type": "text", "text": target["name"], "weight": "bold", "size": "xl", "wrap": True},
          {"type": "text", "text": f"🍴 {category}", "size": "sm", "color": "#888888"},
          {"type": "text", "text": f"{mode_emoji} {road_km:.1f} km · ~{duration_min} min", "size": "sm", "color": "#888888"},
          {"type": "separator", "margin": "md"},
          {"type": "text", "text": guilt_trip, "margin": "md", "wrap": True, "color": "#555555"}
        ]
      },
      "footer": {
        "type": "box", "layout": "vertical", "spacing": "sm",
        "contents": [
          {"type": "button", "style": "link", "height": "sm", "action": {"type": "uri", "label": "🗺️ Navigate", "uri": gmaps_url}},
          {"type": "button", "style": "primary", "height": "sm", "action": {"type": "postback", "label": "✅ I'm heading there!", "data": f"checkin:{target['id']}"}}
        ]
      }
    }

    return FlexMessage(alt_text=f"Time to eat at {target['name']}!", contents=FlexContainer.from_dict(flex_contents))

def cmd_checkin(user_id, restaurant_id, api: MessagingApi):
    user = storage.get_user(user_id)
    restaurant = storage.get_restaurant(restaurant_id)

    if not restaurant:
        return [TextMessage(text="❌ Error: Restaurant not found.")]

    now = datetime.now()
    if restaurant.get("cooldown_until"):
        cooldown_time = datetime.fromisoformat(restaurant["cooldown_until"])
        if now < cooldown_time:
            time_str = _fmt_cooldown(cooldown_time - now)
            return [TextMessage(text=f"⏳ You've been here recently! Cooldown ends in {time_str}. Try somewhere new!")]

    restaurant["cooldown_until"] = (now + timedelta(hours=4.5)).isoformat()
    restaurant["total_visits"] = restaurant.get("total_visits", 0) + 1
    restaurant["visited"] = True
    storage.save_restaurant(restaurant_id, restaurant)

    old_level = user.get("happiness_points", 0) // 100
    user["happiness_points"] = user.get("happiness_points", 0) + 10
    new_level = user["happiness_points"] // 100

    if restaurant_id not in user.get("unique_restaurants_visited", []):
        user.setdefault("unique_restaurants_visited", []).append(restaurant_id)

    counts = user.setdefault("same_restaurant_counts", {})
    counts[restaurant_id] = counts.get(restaurant_id, 0) + 1

    user["pending_log"] = {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant["name"]
    }
    user["last_checkin_id"] = restaurant_id
    user["conversation_state"] = "IDLE"
    storage.save_user(user_id, user)

    new_badges = achievements.check_achievements(user_id)

    replies = [TextMessage(text=f"🎉 Enjoy your meal at {restaurant['name']}!\n\n📸 Send me a photo of your meal when you're done to log it!")]
    if new_level > old_level:
        replies.append(TextMessage(text=f"⬆️ Level Up! You're now a Level {new_level + 1} Foodie! Keep eating! 🎉"))
    for badge in new_badges:
        replies.append(TextMessage(text=f"🏆 Achievement Unlocked: {badge['name']}!\n{badge['description']}"))
    return replies[:5]  # LINE limit

def cmd_receive_rating(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    rest_id = user.get("last_checkin_id")
    if not rest_id:
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ State error. \n\n💡 Tip: You can use '/reset' to start over.")

    if text.lower() != "skip":
        try:
            rating = int(text)
            if not (1 <= rating <= 10):
                raise ValueError
            if not user.get("pending_log"):
                user["pending_log"] = {}
            user["pending_log"]["rating"] = rating
        except ValueError:
            return TextMessage(text="⭐ Please enter a number between 1 and 10:\n\n💡 Tip: You can use '/reset' to start over.")
    else:
        if not user.get("pending_log"):
            user["pending_log"] = {}
        user["pending_log"]["rating"] = None

    return cmd_receive_post_meal_details(user_id, "done", api)

def cmd_receive_post_meal_details(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    pending = user.get("pending_log", {})
    rest_id = pending.get("restaurant_id")

    now = datetime.now()
    log_entry = {
        "date": now.isoformat(),
        "photo_id": pending.get("photo_id"),
        "item_name": pending.get("item_name", "Unknown Item"),
        "restaurant_id": pending.get("restaurant_id"),
        "amount": pending.get("amount", 0),
        "rating": pending.get("rating"),
    }

    user.setdefault("spending_log", []).append(log_entry)

    old_level = user.get("happiness_points", 0) // 100
    if rest_id:
        rest = storage.get_restaurant(rest_id)
        if rest:
            rest.setdefault("visit_history", []).append(log_entry)
            rest["visited"] = True
            # total_visits already incremented by cmd_checkin — do NOT increment again
            storage.save_restaurant(rest["id"], rest)
            user["happiness_points"] = user.get("happiness_points", 0) + 15

    new_level = user["happiness_points"] // 100

    user["conversation_state"] = "IDLE"
    user["pending_log"] = None
    user["last_checkin_id"] = None
    user["last_rating"] = None
    storage.save_user(user_id, user)

    new_badges = achievements.check_achievements(user_id)
    replies = [TextMessage(text="✅ Experience logged!\n\n😋 I've saved the photo, price, and rating to your history.")]
    if new_level > old_level:
        replies.append(TextMessage(text=f"⬆️ Level Up! You're now a Level {new_level + 1} Foodie! Keep eating! 🎉"))
    for badge in new_badges:
        replies.append(TextMessage(text=f"🏆 Achievement Unlocked: {badge['name']}!\n{badge['description']}"))
    return replies[:5]  # LINE limit

def cmd_show_achievements(user_id, api: MessagingApi):
    # Retroactive check — catches badges that should have been awarded but weren't
    new_badges = achievements.check_achievements(user_id)
    user = storage.get_user(user_id)

    badge_visuals = [
        ("big_foodie",        "🌍", "Big Foodie"),
        ("creature_of_habit", "🏪", "Habitual"),
        ("explorer_10",       "🗺️", "Explorer"),
        ("regular_25",        "🪑", "Regular"),
        ("night_owl",         "🦉", "Night Owl"),
        ("photographer",      "📸", "Photographer"),
        ("food_scout",        "🔍", "Scout"),
        ("food_cartographer", "📍", "Cartographer"),
    ]

    earned_ids = set(user.get("badges", []))

    def _badge_box(bid, icon, label):
        earned = bid in earned_ids
        return {
            "type": "box", "layout": "vertical", "spacing": "xs", "flex": 1,
            "contents": [
                {"type": "text", "text": icon if earned else "🔒",
                 "size": "xl", "align": "center"},
                {"type": "text", "text": label, "size": "xxs", "align": "center",
                 "wrap": True, "color": "#333333" if earned else "#cccccc"}
            ]
        }

    rows = []
    for chunk_start in range(0, len(badge_visuals), 4):
        chunk = badge_visuals[chunk_start:chunk_start + 4]
        rows.append({
            "type": "box", "layout": "horizontal",
            "margin": "md", "spacing": "sm",
            "contents": [_badge_box(*b) for b in chunk]
        })

    earned_count = len(earned_ids)
    points = user.get("happiness_points", 0)
    level = (points // 100) + 1
    progress = points % 100
    total_checkins = sum(user.get("same_restaurant_counts", {}).values())

    flex_contents = {
      "type": "bubble",
      "header": {
        "type": "box", "layout": "vertical", "paddingAll": "20px",
        "backgroundColor": "#FFF3E0",
        "contents": [
          {"type": "text", "text": "🏆 ACCOMPLISHMENTS", "weight": "bold", "color": "#E67E22", "size": "sm"},
          {"type": "text", "text": f"Level {level} Foodie", "weight": "bold", "size": "xxl", "margin": "sm"},
          {
            "type": "box", "layout": "vertical", "margin": "md",
            "contents": [
              {
                "type": "box", "layout": "vertical", "height": "8px",
                "backgroundColor": "#DDDDDD", "cornerRadius": "4px",
                "contents": [{
                    "type": "box", "layout": "vertical",
                    "width": f"{max(progress, 4)}%", "height": "8px",
                    "backgroundColor": "#E67E22", "cornerRadius": "4px",
                    "contents": []
                }]
              },
              {"type": "text", "text": f"{progress} / 100 pts to Level {level + 1}",
               "size": "xxs", "color": "#aaaaaa", "margin": "xs"}
            ]
          }
        ]
      },
      "body": {
        "type": "box", "layout": "vertical", "spacing": "sm",
        "contents": [
          {
            "type": "box", "layout": "horizontal",
            "contents": [
              {"type": "text", "text": f"🍽️ Check-ins: {total_checkins}", "size": "sm", "color": "#555555", "flex": 1},
              {"type": "text", "text": f"🏅 {earned_count}/{len(badge_visuals)} badges", "size": "sm", "color": "#555555", "flex": 1, "align": "end"}
            ]
          },
          {"type": "separator", "margin": "sm"},
          {"type": "text", "text": "Badge Collection", "weight": "bold", "size": "sm", "margin": "sm"},
          *rows
        ]
      },
      "footer": {
        "type": "box", "layout": "vertical",
        "contents": [
          {"type": "button", "action": {"type": "postback", "label": "How to earn badges?", "data": "menu:badge_info"}, "style": "link", "height": "sm"}
        ]
      }
    }

    card = FlexMessage(alt_text="Your Achievements", contents=FlexContainer.from_dict(flex_contents))

    if new_badges:
        msgs = [TextMessage(text=f"🏆 Achievement Unlocked: {b['name']}!\n{b['description']}") for b in new_badges]
        msgs.append(card)
        return msgs[:5]
    return card

def cmd_go(user_id, text, api: MessagingApi):
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        return TextMessage(text="📖 Usage: /go [restaurant name]\n\nExample: /go McDonald's")

    target_name = parts[1].strip().lower()
    rests = storage.get_user_restaurants(user_id)
    matches = [r for r in rests if target_name in r["name"].lower()]

    if not matches:
        return TextMessage(text=f"❓ I couldn't find '{parts[1]}' in your food map.\n\nTry /list to see your saved spots!")

    if len(matches) > 1:
        match_list = "\n".join([f"• {m['name']}" for m in matches[:5]])
        return TextMessage(text=f"🔍 I found multiple matches. Please be more specific:\n\n{match_list}")

    target = matches[0]
    user = storage.get_user(user_id)
    user["conversation_state"] = "AWAITING_LOCATION_SEARCH"
    user["search_criteria"] = f"id:{target['id']}"
    storage.save_user(user_id, user)

    return TextMessage(text=f"🍴 Let's go to {target['name']}!\n\n📍 Please send me your location pin to start navigation.")

def cmd_receive_image(user_id, message_id, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_log"):
        user["pending_log"] = {}

    user["pending_log"]["photo_id"] = message_id  # store actual LINE content ID

    if user["pending_log"].get("restaurant_id"):
        user["conversation_state"] = "AWAITING_MEAL_NAME"
        storage.save_user(user_id, user)
        return TextMessage(text="📸 Got it! What's this meal called?\n\n(or type 'skip')")

    user["conversation_state"] = "AWAITING_MEAL_REST_LINK"
    storage.save_user(user_id, user)
    return TextMessage(text="📸 Nice! Where are you eating? (Type the restaurant name, or 'skip')")

def cmd_meal_link_rest(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_log"):
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ Something went wrong.\n\nPlease try again!")

    if text.lower() != "skip":
        rests = storage.get_user_restaurants(user_id)
        search_term = text.lower()
        matches = [r for r in rests if search_term in r["name"].lower() or any(search_term in t.lower() for t in r.get("tags", []))]

        if matches:
            user["pending_log"]["restaurant_id"] = matches[0]["id"]
            user["pending_log"]["restaurant_name"] = matches[0]["name"]
        else:
            user["pending_log"]["restaurant_name"] = text

    user["conversation_state"] = "AWAITING_MEAL_NAME"
    storage.save_user(user_id, user)
    return TextMessage(text="📝 What is this meal called?\n\n(or type 'skip')")

def cmd_meal_name(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_log"):
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ State error.\n\n💡 Tip: You can use '/reset' to start over.")

    if text.lower() != "skip":
        user["pending_log"]["item_name"] = text

    user["conversation_state"] = "AWAITING_MEAL_COST"
    storage.save_user(user_id, user)
    return TextMessage(text="💰 How much did it cost?\n\n(or type 'skip')")

def cmd_meal_cost(user_id, text, api: MessagingApi):
    user = storage.get_user(user_id)
    if not user.get("pending_log"):
        user["conversation_state"] = "IDLE"
        storage.save_user(user_id, user)
        return TextMessage(text="❌ State error.\n\n💡 Tip: You can use '/reset' to start over.")

    if text.lower() != "skip":
        numbers = re.findall(r"[-+]?\d*\.\d+|\d+", text)
        if numbers:
            user["pending_log"]["amount"] = float(numbers[0])
        else:
            return TextMessage(text="❌ I couldn't find a price in your message.\n\nPlease enter the cost as a number (e.g., 250), or type 'skip' to bypass.")

    user["conversation_state"] = "AWAITING_MEAL_RATING"
    storage.save_user(user_id, user)
    return TextMessage(text="⭐ Rate this meal from 1-10!\n\n(or type 'skip')")


def cmd_toggle_notifications(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    user["notifications_enabled"] = not user.get("notifications_enabled", True)
    storage.save_user(user_id, user)
    status = "enabled 🔔" if user["notifications_enabled"] else "disabled 🔕"
    return TextMessage(text=f"Notifications are now {status}.")


def cmd_radius_start(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    user["conversation_state"] = "AWAITING_RADIUS"
    storage.save_user(user_id, user)
    current = user.get("search_radius_km", 1.0)
    return TextMessage(text=f"📏 Current search radius: {current}km\n\nEnter new radius in km (e.g. type '2' or '1.5'):")


def cmd_radius_set(user_id, text, api: MessagingApi):
    try:
        radius = float(text.strip())
        if radius <= 0:
            raise ValueError
    except ValueError:
        return TextMessage(text="❌ Please enter a valid positive number (e.g. '2' or '1.5').")
    user = storage.get_user(user_id)
    user["search_radius_km"] = radius
    user["conversation_state"] = "IDLE"
    storage.save_user(user_id, user)
    return TextMessage(text=f"✅ Search radius updated to {radius}km!")


def cmd_view_places(user_id, api: MessagingApi):
    return cmd_list_places(user_id, "/list", api)


def cmd_show_stats(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    restaurants = storage.get_user_restaurants(user_id)
    spending_log = user.get("spending_log", [])
    total_spend = sum(e.get("amount", 0) for e in spending_log)
    total_checkins = sum(user.get("same_restaurant_counts", {}).values())
    unique = len(user.get("unique_restaurants_visited", []))
    points = user.get("happiness_points", 0)
    msg = (
        f"📊 Your Stats\n"
        f"──────────────────\n"
        f"🍽️ Total Check-ins: {total_checkins}\n"
        f"🗺️ Unique Spots Visited: {unique}\n"
        f"📍 Saved Restaurants: {len(restaurants)}\n"
        f"🏆 Happiness Points: {points}\n"
        f"💸 Total Food Spend: ${total_spend:.0f}"
    )
    return TextMessage(text=msg)


def _resolve_log_entry_names(entry, user_id):
    """Returns (restaurant_name_or_None, food_item_or_None) for a spending_log entry.
    Tries restaurant_id first (dynamic), then falls back to name-matching description
    against saved restaurants so old entries without restaurant_id still resolve."""
    food_item = entry.get("item_name") or None
    if food_item in (None, "Unknown Item"):
        food_item = None

    rest_id = entry.get("restaurant_id")
    if rest_id:
        rest = storage.get_restaurant(rest_id)
        return (rest["name"] if rest else None), food_item

    description = entry.get("description") or None
    if description:
        rests = storage.get_user_restaurants(user_id)
        desc_lower = description.lower()
        match = next((r for r in rests if r["name"].lower() == desc_lower), None)
        if match:
            return match["name"], food_item
        return description, food_item

    return None, food_item


def cmd_show_memories(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    spending_log = user.get("spending_log", [])
    if not spending_log:
        return [TextMessage(text="📖 No dining memories yet!\n\nCheck in to a restaurant to start building your food diary.")]
    recent = spending_log[-10:][::-1]
    lines = ["📖 Recent Dining Memories\n──────────────────"]
    for entry in recent:
        date_str = entry.get("date", "")[:10]
        rest_name, food_item = _resolve_log_entry_names(entry, user_id)
        if rest_name and food_item:
            name = f"{rest_name} · {food_item}"
        else:
            name = rest_name or food_item or "Meal"
        amount = entry.get("amount")
        rating = entry.get("rating")
        line = f"• {date_str} — {name}"
        if amount is not None:
            line += f" (${amount:.0f})"
        if rating:
            line += f" ⭐{rating}/10"
        lines.append(line)
    return [TextMessage(text="\n".join(lines))]


def cmd_show_photos(user_id, api: MessagingApi):
    user = storage.get_user(user_id)
    photo_entries = [e for e in user.get("spending_log", []) if e.get("photo_id")]
    if not photo_entries:
        return [TextMessage(text="📸 No photo meals yet!\n\nSend a photo after checking in to log it here.")]
    recent = photo_entries[-10:][::-1]
    total = len(photo_entries)
    lines = [f"📸 Photo Meals ({total} total)\n──────────────────"]
    for entry in recent:
        date_str = entry.get("date", "")[:10]
        rest_name, food_item = _resolve_log_entry_names(entry, user_id)
        if rest_name and food_item:
            name = f"{rest_name} · {food_item}"
        else:
            name = rest_name or food_item or "Meal"
        amount = entry.get("amount")
        rating = entry.get("rating")
        line = f"📷 {date_str} — {name}"
        if amount is not None:
            line += f" (${amount:.0f})"
        if rating:
            line += f" ⭐{rating}/10"
        lines.append(line)
    return [TextMessage(text="\n".join(lines))]


def cmd_show_tutorial(user_id, api: MessagingApi):
    text = (
        "📖 HOW TO USE TIME TO EAT!\n"
        "══════════════════════\n\n"
        "1️⃣ SAVE A RESTAURANT\n"
        "   Tap 'Save Restaurant' → send a location pin → categorize it → add tags.\n\n"
        "2️⃣ FIND FOOD NOW\n"
        "   Tap 'Find Food Now' → send your location → I'll pick the closest saved spot!\n\n"
        "3️⃣ CHECK IN\n"
        "   Tap '✅ I'm heading there!' on a suggestion to earn Happiness Points.\n\n"
        "4️⃣ ACHIEVEMENTS\n"
        "   Visit new places and earn badges as you explore!\n\n"
        "5️⃣ SETTINGS\n"
        "   Toggle daily reminders and adjust your search radius.\n\n"
        "💡 TIP: Use '/go [name]' to navigate directly to a specific spot!"
    )
    return TextMessage(text=text)
