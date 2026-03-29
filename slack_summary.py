import anthropic
import os
from datetime import datetime, timedelta
from slack_sdk import WebClient
from dotenv import load_dotenv

load_dotenv()

claude = anthropic.Anthropic(api_key=os.getenv(""))
slack = WebClient(token=os.getenv("SLACK_BOT_TOKEN"))

# Channels to summarise — add your channel names here
CHANNELS_TO_WATCH = ["social", "new-channel"]

def get_messages(channel_id, hours_back=24):
    """Fetch messages from a channel from the last N hours."""
    oldest = (datetime.now() - timedelta(hours=hours_back)).timestamp()
    result = slack.conversations_history(
        channel=channel_id,
        oldest=oldest,
        limit=100
    )
    messages = []
    for msg in result["messages"]:
        if msg.get("text") and not msg.get("bot_id"):
            messages.append(msg["text"])
    return messages

def summarise(channel_name, messages):
    """Send messages to Claude for summarisation."""
    if not messages:
        return f"No messages in #{channel_name} in the last 24 hours."

    text = "\n".join(messages)
    response = claude.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        messages=[{
            "role": "user",
            "content": f"""Summarise this Slack channel activity from #{channel_name} in the last 24 hours.

Be concise — 3-5 bullet points max.
Flag anything that needs attention or a decision.
Skip small talk.

Messages:
{text}"""
        }]
    )
    return response.content[0].text

def post_digest(summaries):
    """Post the full digest to a specific channel."""
    # Post to #social or any channel the bot is in
    result = slack.conversations_list(types="public_channel")
    channels = {ch["name"]: ch["id"] for ch in result["channels"]}

    # Post to first channel bot is in — change "social" to any channel you prefer
    target_channel = channels.get("social") or channels.get("general")

    today = datetime.now().strftime("%A, %b %d")
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"📋 Daily Digest — {today}"}
        }
    ]

    for channel_name, summary in summaries.items():
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*#{channel_name}*\n{summary}"}
        })
        blocks.append({"type": "divider"})

    slack.chat_postMessage(channel=target_channel, blocks=blocks)
    print("✅ Digest posted to #social!")

def main():
    # Get all channels in workspace
    result = slack.conversations_list(types="public_channel,private_channel")
    all_channels = {ch["name"]: ch["id"] for ch in result["channels"]}

    summaries = {}
    for channel_name in CHANNELS_TO_WATCH:
        if channel_name not in all_channels:
            print(f"⚠️ #{channel_name} not found — make sure bot is invited")
            continue

        print(f"Reading #{channel_name}...")
        channel_id = all_channels[channel_name]
        messages = get_messages(channel_id)
        summaries[channel_name] = summarise(channel_name, messages)

    post_digest(summaries)

if __name__ == "__main__":
    main()
