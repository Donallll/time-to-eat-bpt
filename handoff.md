# Handoff — "Time to Eat!" LINE Bot

## Goal
Finish and polish a personal LINE Messaging Bot called **Time to Eat! (該吃飯了)**.
The bot helps the user end food decision paralysis: they save restaurants as location pins,
and the bot guilt-trips them into eating at one whenever they ask.

The user is vibe-coding this project and switched to Claude after another AI agent kept
breaking things. The user wants Claude to own the code quality and drive it to completion.

---

## Tech Stack
| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| Framework | Flask |
| LINE SDK | line-bot-sdk v3.11.0 (pydantic v1 models) |
| Scheduler | APScheduler 3.10.4 + pytz (Asia/Taipei) |
| Storage | `data.json` flat file, `threading.Lock` for thread safety |
| Deploy | Render.com, gunicorn `--workers 1` (intentional — prevents duplicate APScheduler) |

**Working directory:** `D:\Line Bot\time-to-eat-bot\`
**Run locally:** `venv\Scripts\python.exe app.py` (starts on port 8000)
**Venv:** `time-to-eat-bot\venv\`

---

## Current State of the Code (after 2026-05-29 session)

### What works end-to-end
- **Save Restaurant flow** — rich menu → location pin → optional nickname step
  (if address-like) → 4-step tag categorization (Occasion/Cuisine/Setting/Craving)
  → "visited before?" → saved to `data.json` → achievement check
- **Find Food Now** — location → nearest non-cooldown restaurant within radius →
  suggestion Flex card → transport mode → routing card → "I'm heading there!" check-in
- **Check-in** — sets 4.5h cooldown, increments `total_visits` (once, not twice),
  increments `same_restaurant_counts`, adds to `unique_restaurants_visited`,
  +10 happiness points, level-up message if threshold crossed, checks achievements
- **Post-meal logging** — photo → meal name → cost → rating → logged to
  `user.spending_log` and `restaurant.visit_history`; `photo_id` (LINE content ID)
  stored; +15 happiness points with level-up check
- **Achievements** — 8 badges, checked after each check-in, post-meal log, save,
  AND retroactively every time the /badges screen is opened
- **Scheduled push notifications** — 12:00 and 18:00 Asia/Taipei; skips users
  in active conversation flows
- **Settings** — toggle notifications, set search radius
- **Rich menu** (6 buttons, postback-based)

### Rich Menu Button Labels (exact strings — important for text matching)
```
🍽️ Save Restaurant   →  postback: menu:save
🎲 Find Food Now     →  postback: menu:find
📋 Saved Places List →  postback: menu:view_places
🏆 Badges            →  postback: menu:achievements
⚙️ Settings          →  postback: menu:settings
💡 More              →  postback: menu:help
```
Text command fallbacks also use these exact strings (e.g. user types "🍽️ Save Restaurant").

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
AWAITING_POST_MEAL_RATING   ← legacy state, handled but not set by current checkin flow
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

**Important:** `unique_restaurants_visited` is populated by:
1. `cmd_checkin` (every check-in through the bot)
2. `cmd_receive_visited_status` when user saves and answers "Yes, I've been here"

`same_restaurant_counts` is populated by `cmd_checkin` only (not by "yes I've been here").

### Level System
`level = (happiness_points // 100) + 1`
+10 pts per check-in (with level-up check in `cmd_checkin`).
+15 pts per completed post-meal log (with level-up check in `cmd_receive_post_meal_details`).

### Data Schema (data.json)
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
      "spending_log": [],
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

**visit_history `amount` field:** `null` means cost wasn't recorded (legacy entries).
`0` means the meal was explicitly free. Numbers are NT$.

---

## Files Actively Edited (all in `time-to-eat-bot/`)

| File | Purpose |
|---|---|
| `bot/handlers.py` | Event routing — MessageEvent, PostbackEvent dispatch; `_reply()` helper |
| `bot/commands.py` | All user-facing command implementations |
| `bot/achievements.py` | Badge definitions + `check_achievements()` |
| `bot/storage.py` | Read/write data.json with threading.Lock |
| `bot/distance.py` | Haversine + mode-aware travel time estimate (no external API) |
| `bot/scheduler.py` | APScheduler push notification jobs |
| `bot/rich_menu.py` | One-time setup script (run manually after deploy) |
| `app.py` | Flask app, webhook handler, scheduler start |
| `data.json` | Live data store — contains real user data, kept in sync with schema |

---

## Critical Architectural Invariants (do not violate)

1. **`_reply()` helper is the only place `api.reply_message` is called** (`handlers.py`).
   It normalizes single messages/lists and enforces LINE's 5-message-per-reply cap.
   Command functions return message objects or lists — they never call the API directly.

2. **`cmd_checkin` is the single source of truth for `total_visits` increment.**
   `cmd_receive_post_meal_details` must NOT increment it — doing so double-counts. 

3. **`save_tag` postback data uses `data.split(":", 2)`** (limit=2) so tags containing
   colons are not truncated. Do not change to `split(":")` without a limit.

4. **`check_achievements` is called from four places:**
   `cmd_checkin`, `cmd_receive_post_meal_details`, `cmd_receive_visited_status`,
   and `cmd_show_achievements` (retroactive). Keep all four.

5. **`guilt_trip_job` only sets `AWAITING_LOCATION_SEARCH` when state is IDLE.**
   Any other active state must not be interrupted. See `_ACTIVE_STATES` in `scheduler.py`.

6. **New users get all fields from the DEFAULT_USER dict in `storage.get_user`.**
   The migration block in the `else` branch only runs for existing users. If you add
   a new field, put it in BOTH the default dict AND the migration block.

---

## Everything Fixed in Sessions to Date

### Session 1 (earlier — exact date unknown): Initial major bugs
- Missing imports (`uuid`, `random`, `achievements`) → NameError crashes
- 8 functions referenced in handlers but not implemented in commands
- `DATA_FILE = "data.json"` (relative path) → breaks in production
- New-user detection used `display_name == "New User"` → fragile infinite retry
- `cmd_checkin` never initialized `pending_log` with `restaurant_id` → broke post-meal flow
- `achievements.py` `photographer` badge checked expiring `photo_id` → changed to `has_photo`
- `night_owl` badge missing from `cmd_show_achievements` display
- Reroll could return the same restaurant just shown
- `save_override` postback encoded lat/lon → could exceed LINE's 300-char postback limit
- `"fontStyle": "italic"` in Flex message → invalid LINE property
- `category.capitalize()` crash when category is None
- OSRM external HTTP calls in hot path — replaced with mathematical estimate
- `pytz` missing from requirements.txt
- gunicorn default workers would spawn duplicate APScheduler instances → added `--workers 1`
- Exact-match fix for rich menu button label text commands

### Session 2 (2026-05-29): Code review + bug fixes + data cleanup

**Bug fixes (all confirmed):**
- `cmd_reroll` null-deref crash: added guard when `get_restaurant` returns None
- Scheduler overwrites `conversation_state` for ALL users at noon/6pm: fixed to skip active flows
- `total_visits` double-incremented (once in `cmd_checkin`, once in `cmd_receive_post_meal_details`): removed second increment
- `/rename` sort order differed from `/list`: both now sort by `name` only
- `cmd_receive_visited_status` didn't update `unique_restaurants_visited`: fixed + calls `check_achievements`
- `AWAITING_VISITED_STATUS` text messages fell to idle handler (user got stuck): added state handler
- LINE 5-message reply limit: enforced globally via `_reply()` helper + `[:5]` on all multi-message returns
- +15 happiness in `cmd_receive_post_meal_details` had no level-up check: added
- `cmd_receive_image` stored `has_photo=True` not the actual `message_id`: now stores as `photo_id`
- `if amount:` was False for free ($0) meals: fixed to `if amount is not None`
- `night_owl` badge checked `category == "latenight"` (never set by UI): rewritten to check `added_at` hour
- `photographer` badge checked `has_photo` only: now checks both `photo_id` and `has_photo`
- `save_tag` postback used `split(":")` without limit: changed to `split(":", 2)`
- `check_achievements` only called from `cmd_checkin`: now also called from `cmd_receive_visited_status` and `cmd_show_achievements` (retroactive)
- New users didn't get `tag_presets` in DEFAULT_USER: fixed in `storage.py`

**UI improvements:**
- Badges screen: `🍽️ 9 check-ins` → `🍽️ Check-ins: 9`
- Saved places list: header now shows `✅ N visited · ⏳ N wishlist`; each entry uses two lines with status indented (`🔴 Cooldown: 2h 15m left`, `✅ 3 visits`, `⏳ Not visited yet`)
- Handlers refactored: big `_reply()` helper eliminates isinstance-guard copy-paste; state dispatch is now a dict

**data.json cleanup:**
- Removed stale/deleted restaurant `d43e8883` from `last_search_results`
- Added `ea007854` and `d65182de` to `unique_restaurants_visited` (were visited but never tracked due to old bug)
- Fixed `total_visits` on two restaurants inflated by the double-increment bug (2→1)
- Removed garbage tags (`["🍽️","Save","Restaurant"]`, `"/customize"`, `"🍽️ Save Restaurant"`, duplicate `"Fast Food"`) and bad categories
- Trimmed trailing space from "Saizeriya " name
- Finalized stale `pending_log` (Fish Tacos, $300, ⭐8) into `cda5eca8` visit_history and spending_log, then cleared it
- Standardized visit_history format: removed redundant `restaurant_id`/`description` fields, changed `amount: 0` → `null` for legacy entries
- `badges: []` → `["explorer_10", "night_owl", "food_scout"]` (3 badges now correctly awarded)

---

## Known Issues Still Remaining

### Mild: `spending_log` and `visit_history` describe the same events redundantly
When a meal is logged, the same entry is appended to `user.spending_log` AND
`restaurant.visit_history`. The user's spending_log additionally stores a `description`
field (restaurant name). This is slightly redundant storage but harmless.

### Mild: `cmd_show_memories` is minimal
Shows recent `spending_log` entries as a plain text list. Could be upgraded to pull
from `restaurant.visit_history` for richer display (restaurant name, tags, photo presence).
User hasn't asked for this yet.

### Mild: the 5-step save flow is friction-heavy
Saving = location pin → optional nickname → 4 tag steps → "visited before?" = up to
6 interactions. Users may abandon mid-flow. Removing the "visited before?" step would
reduce to 5 and the only data it creates (`visited: true`) is also set automatically
during check-in. Ask user before changing.

### Minor: `AWAITING_POST_MEAL_RATING` state exists but is never set
It's handled in the text dispatch (routes to `cmd_receive_rating`) but nothing in the
current code sets this state. It may be a legacy state from an older flow where rating
was asked immediately after check-in. Could be pruned, or repurposed if a "quick rate
without photo" feature is added. Safe to leave as-is.

### Minor: `rich_menu.py` image upload not automated
The rich menu structure is created by `bot/rich_menu.py` but the 2500×1686 PNG
background image must be uploaded manually to LINE's CDN. Without it, the menu is
blank/grey even though buttons work. This is a one-time deploy task.

---

## Next Steps (Priority Order)

### 1. Deploy to Render and test end-to-end ← THE MAIN THING
The code is stable and all known bugs are fixed. The next meaningful step is live testing.
- Push code to GitHub (a repo with this code; `render.yaml` is already present)
- Set `LINE_CHANNEL_ACCESS_TOKEN` and `LINE_CHANNEL_SECRET` in Render dashboard env vars
- After deploy URL is live, set it as webhook in LINE Developer Console
- Run `python bot/rich_menu.py` locally (with env vars exported) to create the menu structure
- Upload a 2500×1686px menu image via LINE API to make buttons visible

**End-to-end flows to verify after deploy (in order):**
1. First message → welcome message appears
2. Save Restaurant: full flow (location → nickname if needed → 4 tags → visited?)
3. Find Food Now → pick transport mode → check-in → post-meal photo log
4. `/list` — verify cooldown display and visited/wishlist counts look right
5. `/badges` — 3 badges should already be showing (explorer_10, night_owl, food_scout)
6. Settings → toggle notifications ON → set radius to 1km
7. Scheduled push (trigger manually by temporarily changing scheduler hour) → verify only 1 message, state is set to AWAITING_LOCATION_SEARCH, send location → bot picks food

### 2. Rich menu background image
Design (or commission) a 2500×1686px PNG with 6 labeled cells matching the button layout.
Then upload via: `POST https://api-data.line.me/v2/bot/richmenu/{richMenuId}/content`
with `Content-Type: image/png` and `Authorization: Bearer {token}`.

### 3. Richer `/memories` view
Option A: paginate through the existing `spending_log` with more formatting
Option B: per-restaurant view showing visit history, ratings trend, and photo count
Could be a Flex carousel (one bubble per restaurant). User hasn't requested yet.

### 4. Consider simplifying the save flow
The "Have you been here before?" step adds friction. The only consequence of answering
"yes" is that `visited: true` and `total_visits: 1` are set — both of which get set
on the first check-in anyway. Removing it collapses 6 steps to 5.
**Ask user before removing** — they may want to track pre-bot visits.

### 5. Consider adding a `/stats` Flex card
Currently `/stats` returns plain text. A Flex card with visual progress bar, total spend
chart, and top-visited restaurant would be much more engaging. Straightforward to build.

---

## SDK Gotchas (line-bot-sdk v3)

- All model classes use **pydantic v1** (`from pydantic.v1 import ...`)
- `PostbackAction` constructor param is `display_text` (Python snake_case),
  JSON alias is `displayText`
- `FlexBox` requires BOTH `layout` AND `contents` as `Field(...)` — omitting either
  raises a validation error
- `FlexButton` requires `action` as `Field(...)`
- `ReplyMessageRequest(reply_token=..., messages=[...])` — messages must be a list,
  maximum 5 messages per reply
- `ApiClient` is used as a context manager: `with ApiClient(configuration) as api_client:`
- All flex content is built as raw dicts and passed through `FlexContainer.from_dict()`
  — intentional and consistent throughout the codebase
- Rich menu: `chat_bar_text` (Python) / `chatBarText` (JSON); image must be uploaded
  separately before the menu can be set as default

---

## Environment Variables
```
LINE_CHANNEL_ACCESS_TOKEN=...  (in .env, also set in Render dashboard)
LINE_CHANNEL_SECRET=...        (in .env, also set in Render dashboard)
```
The `.env` file at `time-to-eat-bot/.env` contains real credentials — already gitignored.

---

## Quick Reference: Key Function Locations

| What | File | Function |
|---|---|---|
| New user welcome | handlers.py | `handle_event` (top of function) |
| Reply wrapper (use this, not api directly) | handlers.py | `_reply(api, token, messages)` |
| Route message events | handlers.py | `_handle_message` |
| Route postback events | handlers.py | `_handle_postback` |
| State dispatch table | handlers.py | `state_handlers` dict inside `_handle_message` |
| Save restaurant (start) | commands.py | `cmd_start_save` |
| Location received for save | commands.py | `cmd_receive_location_for_save` |
| Tag step prompt | commands.py | `cmd_prompt_saving_step` |
| Save step constant | commands.py | `_SAVING_STEPS` (module-level dict, not rebuilt each call) |
| Search + suggest | commands.py | `cmd_perform_search`, `_build_suggestion_card` |
| Transport mode prompt | commands.py | `cmd_prepare_modes` |
| Routing card | commands.py | `cmd_execute_routing` |
| Check-in + level up | commands.py | `cmd_checkin` |
| Photo log start | commands.py | `cmd_receive_image` |
| Finalize meal log | commands.py | `cmd_receive_post_meal_details` |
| Cooldown time formatter | commands.py | `_fmt_cooldown(remaining: timedelta) -> str` |
| Achievements card (+ retroactive check) | commands.py | `cmd_show_achievements` |
| Badge check | achievements.py | `check_achievements(user_id)` |
| Late-night check helper | achievements.py | `_is_late_night(added_at: str) -> bool` |
| Push notifications | scheduler.py | `guilt_trip_job` |
| Active-state list (do not interrupt) | scheduler.py | `_ACTIVE_STATES` |
| Distance estimate | distance.py | `estimated_road_distance_and_time(km, mode)` |
| Google Maps deep link | distance.py | `google_maps_url(lat, lon)` |
| Default user dict | storage.py | `get_user` (first branch of if/else) |
| User migration | storage.py | `get_user` (second branch, `else`) |
