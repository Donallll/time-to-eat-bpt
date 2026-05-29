from apscheduler.schedulers.background import BackgroundScheduler
from linebot.v3.messaging import MessagingApi, ApiClient, Configuration, TextMessage, PushMessageRequest
from . import storage
import pytz

scheduler = BackgroundScheduler(timezone=pytz.timezone('Asia/Taipei'))

# States where an in-progress user flow should not be interrupted
_ACTIVE_STATES = {
    "AWAITING_LOCATION_SAVE", "AWAITING_DUPLICATE_CONFIRM",
    "SAVING_NAME_OVERRIDE", "SAVING_STEP_1", "SAVING_STEP_2", "SAVING_STEP_3", "SAVING_STEP_4",
    "AWAITING_VISITED_STATUS",
    "AWAITING_MEAL_REST_LINK", "AWAITING_MEAL_NAME", "AWAITING_MEAL_COST",
    "AWAITING_MEAL_RATING", "AWAITING_POST_MEAL_RATING",
    "AWAITING_RADIUS",
}

def guilt_trip_job(configuration: Configuration):
    users = storage.get_all_users()
    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)
        for user_id, user_data in users.items():
            if not user_data.get("notifications_enabled", True):
                continue
            try:
                current_state = user_data.get("conversation_state", "IDLE")
                if current_state not in _ACTIVE_STATES:
                    user_data["conversation_state"] = "AWAITING_LOCATION_SEARCH"
                    storage.save_user(user_id, user_data)

                push_request = PushMessageRequest(
                    to=user_id,
                    messages=[TextMessage(text="🍽️ Is your choice paralysis acting up? Send me your location and I'll pick for you!")]
                )
                api.push_message(push_request)
            except Exception as e:
                print(f"Failed to push message to {user_id}: {e}")

def start_scheduler(configuration: Configuration):
    if not scheduler.running:
        scheduler.add_job(
            guilt_trip_job, 'cron', hour=12, minute=0,
            args=[configuration], id='lunch_push'
        )
        scheduler.add_job(
            guilt_trip_job, 'cron', hour=18, minute=0,
            args=[configuration], id='dinner_push'
        )
        scheduler.start()
        print("Scheduler started (Asia/Taipei).")
