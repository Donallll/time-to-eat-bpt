from linebot.v3.webhooks import MessageEvent, PostbackEvent, LocationMessageContent, TextMessageContent, ImageMessageContent
from linebot.v3.messaging import MessagingApi, TextMessage, Configuration, ApiClient, ReplyMessageRequest
from . import storage
from . import commands

def _reply(api, token, messages):
    if not isinstance(messages, list):
        messages = [messages]
    api.reply_message(ReplyMessageRequest(reply_token=token, messages=messages[:5]))

def handle_event(event, configuration: Configuration):
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        user_id = event.source.user_id
        user = storage.get_user(user_id)

        if not user.get("_profile_fetched", False):
            try:
                profile = line_bot_api.get_profile(user_id)
                user["display_name"] = profile.display_name
            except Exception:
                user["display_name"] = user.get("display_name") or "Friend"
            user["_profile_fetched"] = True
            storage.save_user(user_id, user)
            _reply(line_bot_api, event.reply_token, TextMessage(
                text=f"Welcome {user['display_name']}! 🍴\nI'm your foodie guilt-trip bot. Use the menu below to start saving your favorite restaurants!"
            ))
            return

        try:
            if isinstance(event, MessageEvent):
                _handle_message(event, user, line_bot_api)
            elif isinstance(event, PostbackEvent):
                _handle_postback(event, user, line_bot_api)
        except Exception as e:
            print(f"Error handling event: {e}")
            _reply(line_bot_api, event.reply_token, TextMessage(
                text="Something went wrong! \n\n💡 Tip: You can use '/reset' to start over."
            ))

def _handle_command(event, user, text, api):
    text_lower = text.lower()
    user_id = user["user_id"]

    if text in ("🍽️ Save Restaurant", "/save"):
        _reply(api, event.reply_token, commands.cmd_start_save(user_id, api))
        return True
    elif text in ("🎲 Find Food Now", "/find"):
        _reply(api, event.reply_token, commands.cmd_find_food_start(user_id, api))
        return True
    elif text in ("📋 Saved Places List", "/list"):
        _reply(api, event.reply_token, commands.cmd_list_places(user_id, text, api))
        return True
    elif text in ("🏆 Badges", "/badges"):
        _reply(api, event.reply_token, commands.cmd_show_achievements(user_id, api))
        return True
    elif text in ("⚙️ Settings", "/settings"):
        _reply(api, event.reply_token, commands.cmd_show_settings(user_id, api))
        return True
    elif text in ("💡 More", "/help"):
        _reply(api, event.reply_token, commands.cmd_show_help(user_id, api))
        return True

    elif text_lower.startswith("/find "):
        criteria = text[6:].strip()
        _reply(api, event.reply_token, commands.cmd_find_food_start(user_id, api, criteria))
        return True
    elif "customize" in text.lower():
        if len(text.split()) > 1:
            _reply(api, event.reply_token, commands.cmd_update_customize(user_id, text, api))
        else:
            _reply(api, event.reply_token, commands.cmd_show_customize(user_id, api))
        return True
    elif text_lower == "/stats":
        _reply(api, event.reply_token, commands.cmd_show_stats(user_id, api))
        return True
    elif text_lower == "/memories":
        _reply(api, event.reply_token, commands.cmd_show_memories(user_id, api))
        return True
    elif text_lower == "/photos":
        _reply(api, event.reply_token, commands.cmd_show_photos(user_id, api))
        return True
    elif text_lower.startswith("/go "):
        _reply(api, event.reply_token, commands.cmd_go(user_id, text, api))
        return True
    elif text_lower.startswith("/list "):
        _reply(api, event.reply_token, commands.cmd_list_places(user_id, text, api))
        return True
    elif text_lower.startswith("/delete"):
        _reply(api, event.reply_token, commands.cmd_delete_restaurant(user_id, text, api))
        return True
    elif text_lower.startswith("/rename"):
        _reply(api, event.reply_token, commands.cmd_rename_restaurant(user_id, text, api))
        return True
    elif text_lower.startswith("/spend"):
        _reply(api, event.reply_token, commands.cmd_spend_tracker(user_id, text, api))
        return True
    elif text_lower == "/tutorial":
        _reply(api, event.reply_token, commands.cmd_show_tutorial(user_id, api))
        return True
    elif text_lower == "/radius":
        _reply(api, event.reply_token, commands.cmd_radius_start(user_id, api))
        return True
    elif text_lower == "/toggle":
        _reply(api, event.reply_token, commands.cmd_toggle_notifications(user_id, api))
        return True
    elif text_lower == "/reset":
        user["conversation_state"] = "IDLE"
        user["pending_restaurant"] = None
        storage.save_user(user_id, user)
        _reply(api, event.reply_token, TextMessage(text="🔄 State reset. You're back to home!"))
        return True

    return False

def _handle_message(event, user, api: MessagingApi):
    state = user["conversation_state"]
    content = event.message

    if isinstance(content, LocationMessageContent):
        if state == "AWAITING_LOCATION_SAVE":
            reply = commands.cmd_receive_location_for_save(
                user["user_id"], content.latitude, content.longitude, content.address, content.title, api
            )
        elif state == "AWAITING_LOCATION_SEARCH":
            reply = commands.cmd_perform_search(user["user_id"], content.latitude, content.longitude, api)
        else:
            reply = TextMessage(text="📍 Location received, but I wasn't expecting one.\n\nTap 'Save' or 'Find' on the menu!")
        _reply(api, event.reply_token, reply)
        return

    if isinstance(content, ImageMessageContent):
        reply = commands.cmd_receive_image(user["user_id"], content.id, api)
        _reply(api, event.reply_token, reply)
        return

    if isinstance(content, TextMessageContent):
        text = content.text
        user_id = user["user_id"]

        if _handle_command(event, user, text, api):
            return

        state_handlers = {
            "SAVING_NAME_OVERRIDE":      lambda: commands.cmd_receive_name(user_id, text, api),
            "SAVING_STEP_1":             lambda: commands.cmd_receive_saving_tag(user_id, 1, text, api),
            "SAVING_STEP_2":             lambda: commands.cmd_receive_saving_tag(user_id, 2, text, api),
            "SAVING_STEP_3":             lambda: commands.cmd_receive_saving_tag(user_id, 3, text, api),
            "SAVING_STEP_4":             lambda: commands.cmd_receive_saving_tag(user_id, 4, text, api),
            "AWAITING_POST_MEAL_RATING": lambda: commands.cmd_receive_rating(user_id, text, api),
            "AWAITING_RADIUS":           lambda: commands.cmd_radius_set(user_id, text, api),
            "AWAITING_MEAL_REST_LINK":   lambda: commands.cmd_meal_link_rest(user_id, text, api),
            "AWAITING_MEAL_NAME":        lambda: commands.cmd_meal_name(user_id, text, api),
            "AWAITING_MEAL_COST":        lambda: commands.cmd_meal_cost(user_id, text, api),
            "AWAITING_MEAL_RATING":      lambda: commands.cmd_receive_rating(user_id, text, api),
            "AWAITING_VISITED_STATUS":   lambda: TextMessage(text="Please tap one of the buttons above to continue! 👆\n\n(Type /reset to start over.)"),
        }

        if state in state_handlers:
            _reply(api, event.reply_token, state_handlers[state]())
            return

        if text.lower() in ["hi", "hello", "start", "hey", "你好", "開始"]:
            _reply(api, event.reply_token, TextMessage(
                text=f"🍴 Hello {user['display_name']}!\n\nI'm ready to help you find food. Tap the menu below to 'Save' or 'Find' food now!"
            ))
        else:
            _reply(api, event.reply_token, TextMessage(text="I'm not sure what to do with that message. Use the menu below! 👇"))

def _handle_postback(event, user, api: MessagingApi):
    data = event.postback.data
    user_id = user["user_id"]

    if data == "menu:save":
        _reply(api, event.reply_token, commands.cmd_start_save(user_id, api))
    elif data == "menu:find":
        _reply(api, event.reply_token, commands.cmd_find_food_start(user_id, api))
    elif data == "menu:achievements":
        _reply(api, event.reply_token, commands.cmd_show_achievements(user_id, api))
    elif data == "menu:settings":
        _reply(api, event.reply_token, commands.cmd_show_settings(user_id, api))
    elif data == "menu:view_places":
        _reply(api, event.reply_token, commands.cmd_view_places(user_id, api))
    elif data == "menu:help":
        _reply(api, event.reply_token, commands.cmd_show_help(user_id, api))
    elif data == "menu:badge_info":
        _reply(api, event.reply_token, commands.cmd_show_badge_info(user_id, api))
    elif data == "menu:tutorial":
        _reply(api, event.reply_token, commands.cmd_show_tutorial(user_id, api))
    elif data == "menu:memories":
        _reply(api, event.reply_token, commands.cmd_show_memories(user_id, api))

    elif data.startswith("search:go:"):
        rest_id = data.split(":", 2)[2]
        _reply(api, event.reply_token, commands.cmd_prepare_modes(user_id, rest_id, api))
    elif data == "search:reroll":
        _reply(api, event.reply_token, commands.cmd_reroll(user_id, api))

    elif data.startswith("visit:"):
        status = data.split(":")[1]
        _reply(api, event.reply_token, commands.cmd_receive_visited_status(user_id, status, api))

    elif data.startswith("checkin:"):
        rest_id = data.split(":")[1]
        _reply(api, event.reply_token, commands.cmd_checkin(user_id, rest_id, api))

    elif data == "set:toggle_notify":
        _reply(api, event.reply_token, commands.cmd_toggle_notifications(user_id, api))
    elif data == "set:radius_start":
        _reply(api, event.reply_token, commands.cmd_radius_start(user_id, api))
    elif data == "set:view_places":
        _reply(api, event.reply_token, commands.cmd_view_places(user_id, api))

    elif data == "confirm_save":
        _reply(api, event.reply_token, commands.cmd_prompt_saving_step(user_id, 1, api))
    elif data == "cancel_save":
        user_obj = storage.get_user(user_id)
        user_obj["pending_restaurant"] = None
        user_obj["conversation_state"] = "IDLE"
        storage.save_user(user_id, user_obj)
        _reply(api, event.reply_token, TextMessage(text="❌ Save cancelled."))
    elif data.startswith("save_tag:"):
        parts = data.split(":", 2)  # limit splits so tag value is preserved intact
        step = int(parts[1])
        tag = parts[2]
        _reply(api, event.reply_token, commands.cmd_receive_saving_tag(user_id, step, tag, api))

    elif data.startswith("mode:"):
        mode = data.split(":")[1]
        _reply(api, event.reply_token, commands.cmd_execute_routing(user_id, mode, api))
