# Interactive Testing Matrix

This matrix maps the state machine, user inputs, and expected system outputs for the "Time to Eat!" LINE Bot.

## Workflow Execution Matrix

| Initial State | Trigger Action | Internal Operation | Expected UI Output |
| :--- | :--- | :--- | :--- |
| `IDLE` | `/save` | Sets `SAVING_LOCATION_SAVE` | Request location pin |
| `AWAITING_LOCATION_SAVE` | Share Location | Writes pending_restaurant, checks dupe | "Nickname?" prompt |
| `SAVING_NAME_OVERRIDE` | Text Input | Updates pending_restaurant["name"] | Preset selection buttons |
| `SAVING_STEP_X` | Preset Button | Appends tag, advances step | Next step prompt |
| `SAVING_STEP_X` | "skip" | Bypasses tag, advances step | Next step prompt |
| `IDLE` | `/find` | Initiates `AWAITING_LOCATION_SEARCH` | Location request |
| `AWAITING_LOCATION_SEARCH` | Share Location | Computes OSRM or Haversine | Suggestion card |
| `IDLE` | Postback `checkin` | Updates cooldown, grants points | Rating request |
| `AWAITING_POST_MEAL_RATING` | Rating (1-10) | Validates input, updates state | Photo request |
| `AWAITING_MEAL_PHOTO` | Send Image | Saves image_id, advances state | Meal name prompt |
| `AWAITING_MEAL_NAME` | Text Input | Saves meal name, advances state | Price prompt |
| `AWAITING_MEAL_COST` | Price (Numeric) | Updates spending_log, visits | Success & Achievements |

---

## Interruption & Edge Case Mapping

### 1. The "Stuck Flow" Escape
*   **Path:** User is at any step (e.g., `AWAITING_MEAL_COST`).
*   **Action:** User sends `/reset`.
*   **System Operation:** `cmd_reset` clears `pending_restaurant`, resets state to `IDLE`, commits save to storage.
*   **UI Output:** "🔄 State reset. You're back to home!"

### 2. The Proximity Duplicate Save
*   **Path:** Saving new restaurant.
*   **Action:** Send Location Pin < 100m from existing restaurant.
*   **System Operation:** `distance.haversine_km` check returns < 0.1km. Logic returns duplicate warning.
*   **UI Output:** "⚠️ You already have '[Name]' saved very close to this location!"

### 3. The Cheating Path (Cooldown)
*   **Path:** Post-Checkin (Cooldown active).
*   **Action:** Attempt `checkin` postback for the same ID.
*   **System Operation:** `now < cooldown_time` comparison triggers.
*   **UI Output:** "⏳ You've been here recently! This spot is on cooldown..."

---

## 🎙️ Narrative Meta-Data for Presentation Coaching
- **Hook Features (Visuals):** "Saved Places List" (Numbered, clean), "Badge Collection" (Visual progress bar), "Suggestion Card" (Flex Message).
- **Standard Journey:** Saving a new spot -> Finding food nearby -> Routing via different modes -> Checking in -> Rating -> Uploading photo -> Logging price.
- **Robustness Features:** Proximity duplicate detection (100m check), 4.5-hour cooldown (anti-cheat), network fallback (OSRM to Haversine).
- **Error Recovery:** `/reset` (state-wiping), Invalid Price handling (re-prompting), Invalid Emoji input (default fallback).

---

## Technical Audit Summary
- **Distinct Workflow Paths Mapped:** 22+
- **Core Components Analyzed:** `storage.py` (Persistence), `handlers.py` (Traffic control/State machine), `commands.py` (Execution engine), `distance.py` (Geo-logic).
- **State Integrity:** All states are anchored to `user_id` and committed to atomic JSON storage, ensuring consistency across interruptions.
