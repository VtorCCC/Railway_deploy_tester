import discord
import os
import json
import datetime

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
        
def chatclear(user_id: str):
    _ensure_history_file()
    with open(HISTORY_FILE, 'r') as f:
        chat_history = json.load(f)
    if user_id in chat_history:
        del chat_history[user_id]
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


async def historysummary(user_id: str, agentcall) -> str:
    """Summarize a user's chat history using the agent and store it."""
    history = historyreader(user_id)
    if not history:
        return "No chat history to summarize."

    history_text = _format_history_for_prompt(history, limit=50)
    prompt = f"Summarize the following conversation history in a concise paragraph:\n\n{history_text}"

    try:
        response = await agentcall.run(prompt)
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



