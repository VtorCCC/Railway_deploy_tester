import discord
import os
import json
import datetime
from dotenv import load_dotenv

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.github import GitHubProvider
load_dotenv()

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

# --- File path for chat history ---
HISTORY_FILE = os.path.join(os.path.dirname(__file__), "02_memory", "chat_history.json")
SUMMARY_FILE = os.path.join(os.path.dirname(__file__), "02_memory", "chat_summary.json")


def _ensure_history_file():
    """Create the history file and directory if they don't exist."""
    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    if not os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'w') as f:
            json.dump({}, f)


# --- File operators ---
def historyreader(user_id: str) -> list:
    _ensure_history_file()
    with open(HISTORY_FILE, 'r') as f:
        chat_history = json.load(f)
    return chat_history.get(user_id, [])


def historystore(user_id: str, role: str, content: str):
    _ensure_history_file()
    with open(HISTORY_FILE, 'r') as f:
        chat_history = json.load(f)
    if user_id not in chat_history:
        chat_history[user_id] = []
    chat_history[user_id].append({
        'role': role,
        'content': content,
        'time': datetime.datetime.now().isoformat()
    })
    with open(HISTORY_FILE, 'w') as f:
        json.dump(chat_history, f, indent=4)


def _format_history_for_prompt(history: list, limit: int = 10) -> str:
    """Format recent history into a string the agent can read."""
    recent = history[-limit:]  # keep last N messages
    if not recent:
        return "No previous conversation history."
    lines = []
    for msg in recent:
        lines.append(f"{msg['role']}: {msg['content']}")
    return "\n".join(lines)


async def historysummary(user_id: str) -> str:
    """Summarize a user's chat history using the agent and store it."""
    history = historyreader(user_id)
    if not history:
        return "No chat history to summarize."

    history_text = _format_history_for_prompt(history, limit=50)
    prompt = f"Summarize the following conversation history in a concise paragraph:\n\n{history_text}"

    try:
        response = await agent.run(prompt)
        summary = response.output
    except Exception as e:
        print(f"Summary error: {e}")
        return "Sorry, I couldn't generate a summary right now."

    # Store summary in a separate json file
    os.makedirs(os.path.dirname(SUMMARY_FILE), exist_ok=True)
    if os.path.exists(SUMMARY_FILE):
        with open(SUMMARY_FILE, 'r') as f:
            summaries = json.load(f)
    else:
        summaries = {}

    summaries[user_id] = {
        'summary': summary,
        'time': datetime.datetime.now().isoformat(),
        'message_count': len(history)
    }
    with open(SUMMARY_FILE, 'w') as f:
        json.dump(summaries, f, indent=4)

    return summary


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
            historystore(user_id, role="system", content="")  # Store an empty message to reset history
            await message.channel.send("Your chat history has been cleared.")
            return
        
        if user_content == "/history summary":
            summary = await historysummary(user_id)
            await message.channel.send(f"**Chat Summary:**\n{summary}")
            return
        
        
        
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


