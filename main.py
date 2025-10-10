from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import os
import asyncio
import re
import json
import requests
from praw import Reddit

# --- Environment Variables (set these in Replit Secrets) ---
TOKEN = os.getenv("TELEGRAM_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = "AppyCatcherBot/1.0"

# --- Initialize Reddit Client ---
reddit = Reddit(
    client_id=REDDIT_CLIENT_ID,
    client_secret=REDDIT_CLIENT_SECRET,
    user_agent=REDDIT_USER_AGENT
)

# --- File to store detected codes ---
CODE_FILE = "giftcodes.json"

def load_codes():
    try:
        with open(CODE_FILE, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

def save_codes(codes):
    with open(CODE_FILE, "w") as f:
        json.dump(codes, f, indent=2)

# --- Regex patterns for gift card codes ---
CODE_PATTERNS = [
    r"\b[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}\b",
    r"\b[A-Z0-9]{4}\s[A-Z0-9]{4}\s[A-Z0-9]{4}\b",
    r"\b[A-Z0-9]{16}\b"
]

def find_codes(text):
    found = set()
    for pattern in CODE_PATTERNS:
        found.update(re.findall(pattern, text))
    return list(found)

async def send_admin_alert(app, message):
    try:
        await app.bot.send_message(chat_id=ADMIN_ID, text=message)
    except Exception as e:
        print(f"Failed to send admin alert: {e}")

# --- Core Scanning Logic ---
async def perform_scan(app=None):
    print("🔍 Running automatic Reddit scan...")
    codes_found = []
    subreddits = ["giftcardexchange", "freebies", "deals", "GCTrading"]

    for sub in subreddits:
        subreddit = reddit.subreddit(sub)
        for post in subreddit.new(limit=10):
            text = f"{post.title} {post.selftext}"
            matches = find_codes(text)
            if matches:
                codes_found.extend(matches)

    if codes_found:
        saved_codes = load_codes()
        new_codes = [c for c in codes_found if c not in saved_codes]
        if new_codes:
            all_codes = saved_codes + new_codes
            save_codes(all_codes)
            msg = f"🎯 *New Gift Card Codes Found!*\n\n" + "\n".join(new_codes)
            print(msg)
            if app:
                await send_admin_alert(app, msg)
        else:
            print("📭 No new codes found.")
    else:
        print("😅 No gift card codes detected this round.")

# --- Telegram Commands ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Welcome to AppyCatcherBot! I auto-scan Reddit every 15 minutes for gift card codes.")

async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Scanning Reddit manually...")
    await perform_scan()
    await update.message.reply_text("✅ Scan complete!")

async def redeem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    codes = load_codes()
    if not codes:
        await update.message.reply_text("🎁 No codes saved yet. Run /scan to find some!")
    else:
        code_list = "\n".join(codes)
        await update.message.reply_text(f"💎 Saved Gift Card Codes:\n{code_list}")

async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if str(update.message.from_user.id) != ADMIN_ID:
        return await update.message.reply_text("🚫 Unauthorized access.")
    await update.message.reply_text("🔁 Restarting bot...")
    os.execv(sys.executable, ['python'] + sys.argv)

# --- Background Auto-Scanner ---
async def background_task(app):
    while True:
        await perform_scan(app)
        await asyncio.sleep(900)  # 900 seconds = 15 minutes

# --- Main Setup ---
async def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("scan", scan))
    app.add_handler(CommandHandler("redeem", redeem))
    app.add_handler(CommandHandler("restart", restart))

    # Start background scan
    asyncio.create_task(background_task(app))

    print("🚀 AppyCatcherBot is live and scanning every 15 minutes...")
    await app.run_polling()

if __name__ == "__main__":
    asyncio.run(main())
