from flask import Flask, request, abort
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi
from linebot.v3.webhooks import MessageEvent, PostbackEvent
from bot.handlers import handle_event
from bot.scheduler import start_scheduler
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Configuration
channel_secret = os.getenv("LINE_CHANNEL_SECRET")
channel_access_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")

if not channel_secret or not channel_access_token:
    print("WARNING: LINE_CHANNEL_SECRET or LINE_CHANNEL_ACCESS_TOKEN not set!")

handler = WebhookHandler(channel_secret)
configuration = Configuration(access_token=channel_access_token)

# Start background scheduler
start_scheduler(configuration)

@app.route("/webhook", methods=["POST"])
def webhook():
    # Get X-Line-Signature header value
    signature = request.headers.get("X-Line-Signature", "")

    # Get request body as text
    body = request.get_data(as_text=True)

    # Handle webhook body
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    except Exception as e:
        print(f"Error in webhook handler: {e}")
        abort(500)

    return "OK", 200

@handler.add(MessageEvent)
def handle_message(event):
    handle_event(event, configuration)

@handler.add(PostbackEvent)
def handle_postback(event):
    handle_event(event, configuration)

@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok"}, 200

if __name__ == "__main__":
    app.run(port=8000)
