# bot client and talking only
# using on_message(self, message) as the main communication method, store memory in json.

import os
#import importlib.util 
import discord
from dotenv import load_dotenv
load_dotenv()

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.github import GitHubProvider

# import f01EngStdFder_copy
# import f02interactionModelStore
from f01EngStdFder_copy import search_standards
from f02interactionModelStore import historyreader, historystore, historysummary, _format_history_for_prompt, chatclear
#------------------------------------------------------------------------

# --- Model & Agent setup ---
model = OpenAIChatModel(
    "gpt-4o-mini",
    provider=GitHubProvider(api_key=os.getenv("GITHUB_TOKEN")),
)

system_prompt = """You are a chat bot working in discord.
Try to converse with users in a friendly way.
User chat history is provided as context so you can maintain continuity in conversations.
Keep responses concise (under 2000 characters for Discord limits).
"""

agent = Agent(model, system_prompt=system_prompt)

# --- Discord client ---
class Chater(discord.Client):
    async def on_ready(self):
        print(f'Logged in as {self.user}.')

    async def on_message(self, message):
        print(f'Message from {message.author}: {message.content}')

        # Ignore messages from the bot itself
        if message.author == self.user:
            return

        user_id = str(message.author.id)
        user_content = message.content
        
        if user_content=="/clearhistory":
            # Clear history for this user
            chatclear(user_id)
            # historystore(user_id, role="system", content="")  # Store an empty message to reset history
            await message.channel.send("Your chat history has been cleared.")
            return
        
        if user_content == "/history summary":
            history = historyreader(user_id)
            summary = await historysummary(user_id, agent)
            await message.channel.send(f"**Chat Summary:**\n{summary}")
            return
        
        ## 01 caller (standards search)
        if message.content.startswith("!standards "):
            query = message.content[len("!standards "):].strip()
            if not query:
                await message.channel.send("Please provide a problem after `!standards`.")
                return

            await message.channel.send("Searching for relevant standards...")
            response_text = await search_standards(query)

            # Split for Discord's 2000 char limit
            while len(response_text) > 2000:
                split_at = response_text.rfind("\n", 0, 2000)
                if split_at == -1:
                    split_at = 2000
                await message.channel.send(response_text[:split_at])
                response_text = response_text[split_at:].lstrip("\n")
            if response_text:
                await message.channel.send(response_text)
            return
        
        ## 02 caller (general chat)
        # 1. Read history for this user
        history = historyreader(user_id)

        # 2. Store the user's new message
        historystore(user_id, role="user", content=user_content)

        # 3. Build prompt with history context and get reply from agent
        history_context = _format_history_for_prompt(history)
        prompt = f"[Chat history]\n{history_context}\n\n[New message from {message.author.name}]\n{user_content}"

        try:
            response = await agent.run(prompt)
            bot_reply = response.output
        except Exception as e:
            print(f"Agent error: {e}")
            bot_reply = "Sorry, I'm having trouble thinking right now. Try again later!"

        # 4. Store bot reply in history
        historystore(user_id, role="assistant", content=bot_reply)

        # 5. Reply to user in Discord (split if over 2000 chars)
        if len(bot_reply) <= 2000:
            await message.channel.send(bot_reply)
        else:
            for i in range(0, len(bot_reply), 2000):
                await message.channel.send(bot_reply[i:i+2000])

# --- Run the bot ---
if __name__ == "__main__":
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
    if not DISCORD_TOKEN:
        raise ValueError("DISCORD_TOKEN not found in .env file. Add DISCORD_TOKEN=your_token_here")

    intents = discord.Intents.default()
    intents.message_content = True  # required to read message content

    client = Chater(intents=intents)
    client.run(DISCORD_TOKEN)

