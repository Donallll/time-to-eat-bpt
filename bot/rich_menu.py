import os
import requests
import json
from linebot.v3.messaging import (
    Configuration, 
    ApiClient, 
    MessagingApi, 
    RichMenuRequest, 
    RichMenuArea, 
    RichMenuBounds, 
    RichMenuSize,
    PostbackAction
)
from dotenv import load_dotenv

load_dotenv()

def setup_rich_menu():
    """
    Creates and sets a 2x2 Rich Menu for the bot.
    Run this once after setting your environment variables.
    """
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
    if not token:
        print("Error: LINE_CHANNEL_ACCESS_TOKEN not set in environment.")
        return

    configuration = Configuration(access_token=token)
    
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        
        # 1. Define the Rich Menu (2500x1686 for full 6-button grid)
        rich_menu_request = RichMenuRequest(
            size=RichMenuSize(width=2500, height=1686),
            selected=True,
            name="Main Menu v2",
            chat_bar_text="Tap for Food Options!",
            areas=[
                # Top Row (y=0 to 843)
                # Save Restaurant (Top Left)
                RichMenuArea(
                    bounds=RichMenuBounds(x=0, y=0, width=833, height=843),
                    action=PostbackAction(label="Save Restaurant", data="menu:save")
                ),
                # Find Food Now (Top Mid)
                RichMenuArea(
                    bounds=RichMenuBounds(x=833, y=0, width=834, height=843),
                    action=PostbackAction(label="Find Food Now", data="menu:find")
                ),
                # My Saved Places (Top Right)
                RichMenuArea(
                    bounds=RichMenuBounds(x=1667, y=0, width=833, height=843),
                    action=PostbackAction(label="My Saved Places", data="menu:view_places")
                ),
                # Bottom Row (y=843 to 1686)
                # Achievements (Bottom Left)
                RichMenuArea(
                    bounds=RichMenuBounds(x=0, y=843, width=833, height=843),
                    action=PostbackAction(label="Achievements", data="menu:achievements")
                ),
                # Settings (Bottom Mid)
                RichMenuArea(
                    bounds=RichMenuBounds(x=833, y=843, width=834, height=843),
                    action=PostbackAction(label="Settings", data="menu:settings")
                ),
                # Help (Bottom Right)
                RichMenuArea(
                    bounds=RichMenuBounds(x=1667, y=843, width=833, height=843),
                    action=PostbackAction(label="Help", data="menu:help")
                )
            ]
        )
        
        try:
            # 2. Create the Rich Menu
            rich_menu_id = line_bot_api.create_rich_menu(rich_menu_request=rich_menu_request).rich_menu_id
            print(f"Successfully created rich menu: {rich_menu_id}")
            
            # 3. Upload Image (Note: In a real script, you'd upload a 2500x843 image here)
            # For this MVP, we are setting the structure. 
            # YOU MUST UPLOAD AN IMAGE VIA THE LINE API TO MAKE IT VISIBLE.
            # print("To make this menu visible, upload a 2500x843 image to this ID.")
            
            # 4. Set as Default
            # The LINE API requires an image to be uploaded to a rich menu before it can be set as default.
            # We are commenting out the default setting for now.
            # To set this rich menu as default, you must first upload a 2500x843 image to it
            # using the richmenu-id: {rich_menu_id} via the LINE Messaging API.
            # Then you can call line_bot_api.set_default_rich_menu(rich_menu_id=rich_menu_id)
            print("Rich menu created. To make it visible and default, upload a 2500x843 image to richmenu-id:")
            print(rich_menu_id)
            print("Then set it as default via the LINE console or API.")
            
        except Exception as e:
            print(f"Error creating rich menu: {e}")

if __name__ == "__main__":
    setup_rich_menu()
