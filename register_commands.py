import os
import requests

APP_ID = os.environ["DISCORD_APP_ID"]
BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]
GUILD_ID = os.environ["DISCORD_GUILD_ID"]

url = f"https://discord.com/api/v10/applications/{APP_ID}/guilds/{GUILD_ID}/commands"
headers = {"Authorization": f"Bot {BOT_TOKEN}"}

commands = [
    {
        "name": "show_roi",
        "description": "Show current ROI thresholds for default and all categories",
    },
    {
        "name": "set_roi",
        "description": "Update minimum ROI% and dollar profit threshold",
        "options": [
            {"name": "min_percent", "description": "Minimum ROI % (e.g. 30)", "type": 10, "required": False},
            {"name": "min_profit", "description": "Minimum dollar profit (e.g. 40)", "type": 10, "required": False},
            {"name": "category", "description": "Optional category (e.g. synthesizers, gaming)", "type": 3, "required": False},
            {
                "name": "mode",
                "description": "Require both thresholds or either",
                "type": 3,
                "required": False,
                "choices": [{"name": "both", "value": "both"}, {"name": "either", "value": "either"}],
            },
        ],
    },
]

for cmd in commands:
    r = requests.post(url, headers=headers, json=cmd)
    print(cmd["name"], r.status_code, r.text)
