# Time to Eat! (該吃飯了) 🍴

A guilt-tripping foodie LINE Bot that helps you end decision paralysis by forcing you to eat at the restaurants you've saved.

## Features
- **Save Restaurants**: Send a location pin, categorize it, and add tags.
- **Find Food Now**: Send your location, and the bot picks the closest saved spot within your radius.
- **Guilt-Trip Notifications**: Proactive daily pushes at 12:00 and 18:00 to remind you to eat.
- **Achievement System**: Earn badges and "Happiness Points" for dining out.
- **Settings**: Toggle notifications and adjust search radius.

## Tech Stack
- Python 3.11+
- Flask
- line-bot-sdk v3
- APScheduler
- Render.com (Deployment)

## Setup
1. Copy `.env.example` to `.env` and fill in your LINE Channel Secret and Access Token.
2. Install dependencies: `pip install -r requirements.txt`.
3. Run locally: `python app.py`.
4. Run Rich Menu setup: `python bot/rich_menu.py`.
