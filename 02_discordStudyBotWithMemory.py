# bot client and talking only
# using on_message(self, message) as the main communication method, store memory in json.

import os
import importlib.util 
import discord
from dotenv import load_dotenv
load_dotenv()

# Import from 02_interactionModelStore.py (starts with digit, so use importlib)
_spec = importlib.util.spec_from_file_location(
    "interactionModelStore",
    os.path.join(os.path.dirname(__file__), "02_interactionModelStore.py"),
)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
Chater = _module.Chater

# --- Run the bot ---
if __name__ == "__main__":
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
    if not DISCORD_TOKEN:
        raise ValueError("DISCORD_TOKEN not found in .env file. Add DISCORD_TOKEN=your_token_here")

    intents = discord.Intents.default()
    intents.message_content = True  # required to read message content

    client = Chater(intents=intents)
    client.run(DISCORD_TOKEN)

