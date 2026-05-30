# Handoff — "Time to Eat!" LINE Bot

## Goal
Finish and polish a personal LINE Messaging Bot called **Time to Eat! (該吃飯了)**.
The bot helps the user end food decision paralysis: they save restaurants as location pins,
and the bot guilt-trips them into eating at one whenever they ask.

The user is vibe-coding this project for a class final project (topic #9 吃飯囉).
Switched to Claude after another AI agent kept breaking things.

---

## Project Status (as of 2026-05-30)

**FEATURE COMPLETE. Demo video recorded. Live presentation on June 1 or 3.**

- 3-minute demo video uploaded (features walkthrough with voiceover) ✅
- Presentation format: 4 min total — 1 min features, 2 min dev process + AI usage, 1 min challenges
- Bot runs **locally via Flask on port 8000** for the demo (ngrok for public webhook URL)
- GitHub repo: https://github.com/Donallll/time-to-eat-bot.git
- Render deploy was attempted but not resolved — `$PORT` expansion issue in start command.
  Procfile exists (`web: gunicorn app:app --bind 0.0.0.0:$PORT --workers 1`) but left for later.

---

## Tech Stack
| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| Framework | Flask |
| LINE SDK | line-bot-sdk v3.11.0 (pydantic v1 models) |
| Scheduler | APScheduler 3.10.4 + pytz (Asia/Taipei) |
| Storage | `data.json` flat file, `threading.Lock` for thread safety |
| Deploy | Render.com target; gunicorn `--workers 1` (intentional — prevents duplicate APScheduler) |

**Working directory:** `D:\Line Bot\time-to-eat-bot\`
**Run locally:** `venv\Scripts\activate` then `python app.py` (starts on port 8000)
**Venv:** `time-to-eat-bot\venv\`

---

## Complete Feature List

### Commands
| Command / Trigger | What it does |
|---|---|
| `🍽️ Save Restaurant` / `/save` | Start save flow (location pin → nickname? → 4 tags → visited?) |
| `🎲 Find Food Now` / `/find` | Location → nearest non-cooldown spot → suggestion card |
| `📋 Saved Places List` / `/list` | Flex card with bold names, visit status, cooldown timers |
| `🏆 Badges` / `/badges` | Achievement card + retroactive unlock check |
| `⚙️ Settings` / `/settings` | Toggle notifications, set radius |
| `💡 More` / `/help` | Full command list |
| `/find [criteria]` | Filtered search (e.g. `/find ramen`) |
| `/go [name]` | Navigate directly to a named restaurant |
| `/rename [n] [name]` | Rename restaurant #n from `/list` order |
| `/delete [n or name]` | Delete a restaurant |
| `/stats` | Total check-ins, unique spots, happiness points, total spend |
| `/memories` | Last 10 spending_log entries (food item, amount, rating) |
| `/photos` | Last 10 entries that have a photo_id (food item, amount, rating) |
| `/spend [amount] [description]` | Manually log a food expense |
| `/radius` | Set search radius (km) |
| `/toggle` | Toggle push notifications |
| `/tutorial` | How-to guide |
| `/reset` | Reset conversation state to IDLE |

### Routing / Navigation modes
`🚶 Walking` · `🚲 Biking` · `🛵 Scooter/Car` · `🚌 Bus/MRT`
Each maps to a Google Maps travelmode deep link (walking/bicycling/driving/transit).
Travel time is estimated mathematically — no external API.

### Cooldown
4.5 hours after each check-in (`timedelta(hours=4.5)`).

---

## Current State of the Code (after 2026-05-30 session)

### What works end-to-end
- **Save Restaurant flow** — location pin → optional nickname (if address-like) →
  4-step tag categorization (Occasion/Cuisine/Setting/Craving) → "visited before?" →
  saved to `data.json` → achievement check
- **Find Food Now** — location → nearest non-cooldown restaurant within radius →
  suggestion Flex card → transport mode (4 options incl. transit) → routing Flex card →
  "I'm heading there!" check-in
- **Check-in** — sets 4.5h cooldown, increments `total_visits` (once only),
  `same_restaurant_counts`, `unique_restaurants_visited`, +10 happiness pts, level-up msg,
  achievement check
- **Post-meal logging** — photo → meal name → cost → rating → logged to
  `user.spending_log` and `restaurant.visit_history`; `photo_id` (LINE content ID) stored;
  `restaurant_id` stored in log entry (for dynamic name lookup); +15 happiness pts
- **Achievements** — 8 badges, checked after check-in, post-meal log, save, and
  retroactively when `/badges` is opened
- **Scheduled push** — 12:00 and 18:00 Asia/Taipei; skips users in active flows
- **Settings** — toggle notifications, set search radius
- **Rich menu** — 6 buttons, postback-based

### Rich Menu Button Labels (exact strings — important for text matching)
```
🍽️ Save Restaurant   →  postback: menu:save
🎲 Find Food Now     →  postback: menu:find
📋 Saved Places List →  postback: menu:view_places
🏆 Badges            →  postback: menu:achievements
⚙️ Settings          →  postback: menu:settings
💡 More              →  postback: menu:help
```

### Conversation States
```
IDLE
AWAITING_LOCATION_SAVE
SAVING_NAME_OVERRIDE        ← address-like pin, ask for nickname
SAVING_STEP_1 / 2 / 3 / 4  ← tag categorization steps
AWAITING_DUPLICATE_CONFIRM  ← duplicate within 100m detected
AWAITING_VISITED_STATUS     ← "have you been here before?" (text message now handled)
AWAITING_LOCATION_SEARCH
AWAITING_RADIUS
AWAITING_POST_MEAL_RATING   ← legacy state, handled but never set by current flow
AWAITING_MEAL_REST_LINK     ← photo flow: which restaurant?
AWAITING_MEAL_NAME
AWAITING_MEAL_COST
AWAITING_MEAL_RATING
```

### Achievements (8 badges)
| ID | Name | Trigger |
|---|---|---|
| food_scout | Food Scout 🔍 | Save 5 restaurants |
| food_cartographer | Food Cartographer 📍 | Save 25 restaurants |
| explorer_10 | Adventurous Eater 🗺️ | 10 entries in `unique_restaurants_visited` |
| big_foodie | You Big Foodie 🌍 | 100 entries in `unique_restaurants_visited` |
| regular_25 | The Regular 🪑 | Any `same_restaurant_counts` value ≥ 25 |
| creature_of_habit | Habitual 🏪 | Any `same_restaurant_counts` value ≥ 100 |
| night_owl | Night Owl 🦉 | 5+ restaurants with `added_at` hour ≥ 21 or < 3 |
| photographer | Food Photographer 📸 | 10 restaurants with a `photo_id` in their visit_history |

### Level System
`level = (happiness_points // 100) + 1`
+10 pts per check-in · +15 pts per completed post-meal log

---

## Dynamic Restaurant Name Lookup (`_resolve_log_entry_names`)

`spending_log` entries link back to saved places for dynamic name display in `/memories`
and `/photos`. The helper in `commands.py` has 3 tiers:

1. `restaurant_id` present → live `storage.get_restaurant()` lookup (always current)
2. No `restaurant_id` but `description` present → exact name-match against saved restaurants
   (case-insensitive). Returns current name if matched — follows renames.
3. Neither → falls back to `item_name` only

**Backfill on rename:** `cmd_rename_restaurant` scans `spending_log` for entries whose
`description` matches the old name and stamps `restaurant_id` on them. After that,
tier-1 lookup handles all future renames.

**Display rule:** `/memories` and `/photos` show only `food_item` (from `item_name`),
falling back to `rest_name` only if no food item exists. The `restaurant · food_item`
combined format was intentionally removed for consistency.

---

## Data Schema (data.json)
```json
{
  "users": {
    "<user_id>": {
      "user_id": "string",
      "display_name": "string",
      "_profile_fetched": false,
      "notifications_enabled": true,
      "notification_times": ["12:00", "18:00"],
      "search_radius_km": 1.0,
      "happiness_points": 0,
      "unique_restaurants_visited": [],
      "same_restaurant_counts": {},
      "badges": [],
      "spending_log": [
        {
          "date": "ISO datetime",
          "photo_id": "LINE content ID or null",
          "item_name": "food item name",
          "restaurant_id": "uuid or null (null for old entries)",
          "description": "restaurant name text (old entries only, no restaurant_id)",
          "amount": "number (NT$) or null",
          "rating": "1-10 or null"
        }
      ],
      "last_search_results": [],
      "last_shown_restaurant_id": null,
      "last_user_lat": null,
      "last_user_lon": null,
      "last_search_result": null,
      "last_checkin_id": null,
      "last_rating": null,
      "pending_log": null,
      "search_criteria": null,
      "tag_presets": { "Occasion": [...], "Cuisine": [...], "Setting": [...], "Craving": [...] },
      "conversation_state": "IDLE",
      "pending_restaurant": null
    }
  },
  "restaurants": {
    "<uuid>": {
      "id": "uuid", "user_id": "string", "name": "string",
      "lat": 0.0, "lon": 0.0, "category": "string",
      "tags": [], "visited": false, "cooldown_until": null,
      "total_visits": 0, "added_at": "ISO datetime",
      "visit_history": [
        { "date": "ISO", "photo_id": "string or null", "item_name": "string",
          "amount": "number or null", "rating": "1-10 or null" }
      ]
    }
  }
}
```

**Notes:**
- `amount: null` = cost not recorded (legacy). `amount: 0` = explicitly free.
- Old `spending_log` entries have `description` (restaurant name text) but no `restaurant_id`.
  New entries (post 2026-05-29 fix) always have `restaurant_id` when checked in via the bot.
- `spending_log` and `restaurant.visit_history` store the same meal events redundantly.
  Harmless — `spending_log` is used for memories/stats; `visit_history` is per-restaurant.

---

## Files Actively Edited (all in `time-to-eat-bot/`)

| File | Purpose |
|---|---|
| `bot/handlers.py` | Event routing — MessageEvent, PostbackEvent dispatch; `_reply()` helper |
| `bot/commands.py` | All user-facing command implementations |
| `bot/achievements.py` | Badge definitions + `check_achievements()` |
| `bot/storage.py` | Read/write data.json with threading.Lock |
| `bot/distance.py` | Haversine + mode-aware travel time + Google Maps URL builder |
| `bot/scheduler.py` | APScheduler push notification jobs |
| `bot/rich_menu.py` | One-time setup script (run manually after deploy) |
| `app.py` | Flask app, webhook handler, scheduler start |
| `data.json` | Live data store — gitignored, not on GitHub |
| `Procfile` | `web: gunicorn app:app --bind 0.0.0.0:$PORT --workers 1` |

---

## Critical Architectural Invariants (do not violate)

1. **`_reply()` is the only place `api.reply_message` is called** (`handlers.py`).
   Normalizes single/list messages and enforces LINE's 5-message cap.

2. **`cmd_checkin` is the single source of truth for `total_visits` increment.**
   `cmd_receive_post_meal_details` must NOT increment it.

3. **`save_tag` postback data uses `data.split(":", 2)`** (limit=2) so tags with
   colons are not truncated.

4. **`check_achievements` is called from four places:**
   `cmd_checkin`, `cmd_receive_post_meal_details`, `cmd_receive_visited_status`,
   and `cmd_show_achievements` (retroactive).

5. **`guilt_trip_job` only sets `AWAITING_LOCATION_SEARCH` for IDLE users.**
   `_ACTIVE_STATES` in `scheduler.py` defines what must not be interrupted.

6. **New user fields must go in BOTH the default dict AND the migration block** in
   `storage.get_user`. Otherwise existing users never get the new field.

---

## Everything Fixed

### Session 1 (earlier): Initial major bugs
- Missing imports, 8 unimplemented functions, relative DATA_FILE path
- New-user detection fragile, cmd_checkin never set restaurant_id in pending_log
- photographer badge used expiring photo_id, night_owl badge logic wrong
- Reroll could return the same restaurant, save_override postback too long
- Invalid Flex property fontStyle:italic, category.capitalize() crash on None
- OSRM external HTTP calls in hot path → replaced with math estimate
- pytz missing from requirements.txt, gunicorn multi-worker APScheduler duplication

### Session 2 (2026-05-29): Bug fixes + UI improvements
- cmd_reroll null-deref, scheduler overwrote state for ALL users, total_visits double-counted
- /rename sort order mismatch with /list, cmd_receive_visited_status missing achievements call
- AWAITING_VISITED_STATUS text fell to idle handler (user got stuck)
- LINE 5-message limit enforced globally, +15 happiness missing level-up check
- cmd_receive_image stored has_photo=True not actual message_id
- amount: 0 shown as "no amount" (if amount: is falsy for 0)
- night_owl badge rewrote to check added_at hour, photographer checks photo_id OR has_photo
- check_achievements now called from 4 places, new users get tag_presets

### Session 3 (2026-05-29–30): New features + polish
- **`/memories` dynamic names** — `restaurant_id` now stored in `spending_log` entries;
  `_resolve_log_entry_names` helper does live lookup with name-match fallback for old entries
- **`/photos` command** — new, shows only entries with `photo_id`
- **`/presets` removed** — was identical to `/customize`
- **Public transport mode** — `🚌 Bus/MRT` added to routing (25 km/h estimate, Google Maps transit)
- **`google_maps_url` updated** — now accepts `mode` and returns correct `travelmode` URL
- **Food map → Flex Message** — `/list` now renders with bold restaurant names,
  colour-coded status (green/orange/red)
- **Rename backfill** — `cmd_rename_restaurant` stamps `restaurant_id` on old `spending_log`
  entries that match the old name, making them dynamic from that point on
- **Memories/photos display** — shows food item only; restaurant name is fallback only
- **GitHub repo set up** — https://github.com/Donallll/time-to-eat-bot.git
- **data.json**: Taco Place entry removed for clean demo data

---

## Known Issues

### Mild: Render deployment unresolved
`$PORT` may not expand in Render's start command field. `Procfile` exists.
To fix: try deploying as a Blueprint (uses `render.yaml`) instead of a manual Web Service,
or use `render` CLI. For now, running locally with ngrok for demo.

### Mild: `spending_log` and `visit_history` redundant
Same meal events stored in both places. Harmless but wastes space over time.

### Minor: `AWAITING_POST_MEAL_RATING` state never set
Handled in dispatch but nothing sets it. Legacy from an older flow. Safe to leave.

### Minor: Rich menu image not automated
Menu structure created by `bot/rich_menu.py` but 2500×1686px PNG must be uploaded
manually to LINE CDN. Without it, menu is blank/grey but buttons still work.

---

## Pending / Future Ideas (user hasn't asked for these yet)

- **`/stats` Flex card** — visual progress bar, top restaurant, spend chart
- **Per-restaurant view** — `/visit [name]` showing visit history, ratings, photo count
- **Simplify save flow** — remove "Have you been here?" step (saves same data as first check-in)
- **Richer `/memories`** — paginate or filter by restaurant/date range

---

## SDK Gotchas (line-bot-sdk v3)

- All model classes use **pydantic v1** (`from pydantic.v1 import ...`)
- `PostbackAction` constructor param is `display_text` (Python), JSON alias `displayText`
- `FlexBox` requires BOTH `layout` AND `contents`
- `ReplyMessageRequest(reply_token=..., messages=[...])` — max 5 messages
- `ApiClient` used as context manager: `with ApiClient(configuration) as api_client:`
- All Flex content built as raw dicts → `FlexContainer.from_dict()` — consistent throughout
- Rich menu: image must be uploaded separately before menu can be set as default

---

## Environment Variables
```
LINE_CHANNEL_ACCESS_TOKEN=...  (in .env — gitignored)
LINE_CHANNEL_SECRET=...        (in .env — gitignored)
```

---

## Quick Reference: Key Function Locations

| What | File | Function |
|---|---|---|
| Reply wrapper (always use this) | handlers.py | `_reply(api, token, messages)` |
| New user welcome | handlers.py | `handle_event` (top) |
| Route message events | handlers.py | `_handle_message` |
| Route postback events | handlers.py | `_handle_postback` |
| State dispatch table | handlers.py | `state_handlers` dict in `_handle_message` |
| Save restaurant (start) | commands.py | `cmd_start_save` |
| Location received for save | commands.py | `cmd_receive_location_for_save` |
| Tag step prompt | commands.py | `cmd_prompt_saving_step` |
| Search + suggest | commands.py | `cmd_perform_search`, `_build_suggestion_card` |
| Transport mode quick reply | commands.py | `cmd_prepare_modes` |
| Routing Flex card | commands.py | `cmd_execute_routing` |
| Check-in + level up | commands.py | `cmd_checkin` |
| Photo log start | commands.py | `cmd_receive_image` |
| Finalize meal log | commands.py | `cmd_receive_post_meal_details` |
| Resolve display name for log entry | commands.py | `_resolve_log_entry_names(entry, user_id)` |
| Food map Flex card | commands.py | `cmd_list_places` |
| Rename + backfill | commands.py | `cmd_rename_restaurant` |
| Memories list | commands.py | `cmd_show_memories` |
| Photo meals list | commands.py | `cmd_show_photos` |
| Cooldown formatter | commands.py | `_fmt_cooldown(remaining: timedelta)` |
| Guilt-trip messages by mode | commands.py | `GUILT_TRIP_BY_MODE` (module-level dict) |
| Achievement card + retroactive | commands.py | `cmd_show_achievements` |
| Badge check | achievements.py | `check_achievements(user_id)` |
| Push notifications | scheduler.py | `guilt_trip_job` |
| Active states (do not interrupt) | scheduler.py | `_ACTIVE_STATES` |
| Travel time estimate | distance.py | `estimated_road_distance_and_time(km, mode)` |
| Google Maps deep link | distance.py | `google_maps_url(lat, lon, mode)` |
| Default user dict + migration | storage.py | `get_user` (both branches) |
