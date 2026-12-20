import json
import os
import urllib.request

APP_ID = os.environ["DISCORD_APP_ID"]
BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]
GUILD_ID = os.environ["DISCORD_GUILD_ID"]

URL = f"https://discord.com/api/v10/applications/{APP_ID}/guilds/{GUILD_ID}/commands"

COMMANDS = [
    {
        "name": "show_roi",
        "description": "Show ROI rules from D1",
        "type": 1,
    },
    {
        "name": "set_roi",
        "description": "Update minimum ask ratio for a category",
        "type": 1,
        "options": [
            {
                "name": "scope",
                "description": "Category scope (e.g. default, synthesizers, gaming)",
                "type": 3,
                "required": True,
            },
            {
                "name": "min_ask_ratio",
                "description": "Minimum offer/ask ratio (e.g. 0.45)",
                "type": 10,
                "required": True,
            },
        ],
    },
    {
        "name": "hunt",
        "description": "Queue a Central Texas deal pull (78641, max 25mi)",
        "type": 1,
        "options": [
            {"name": "query", "description": "Search keyword", "type": 3, "required": True},
            {"name": "max_price", "description": "Max asking price ($)", "type": 10, "required": False},
            {"name": "radius", "description": "Miles from 78641 (1-25)", "type": 4, "required": False},
            {"name": "min_urgency", "description": "Minimum urgency hits", "type": 4, "required": False},
        ],
    },
    {
        "name": "watch",
        "description": "Manage recurring watch terms",
        "type": 1,
        "options": [
            {
                "name": "action",
                "description": "add, list, or remove",
                "type": 3,
                "required": True,
                "choices": [
                    {"name": "add", "value": "add"},
                    {"name": "list", "value": "list"},
                    {"name": "remove", "value": "remove"},
                ],
            },
            {"name": "term", "description": "Keyword to watch or remove", "type": 3, "required": False},
            {"name": "max_price", "description": "Max asking price ($)", "type": 10, "required": False},
        ],
    },
]

req = urllib.request.Request(
    URL,
    data=json.dumps(COMMANDS).encode("utf-8"),
    headers={
        "Authorization": f"Bot {BOT_TOKEN}",
        "Content-Type": "application/json",
    },
    method="PUT",
)
with urllib.request.urlopen(req) as resp:
    print("Status:", resp.status)
    print(resp.read().decode("utf-8"))
