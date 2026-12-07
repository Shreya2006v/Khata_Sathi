import os
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "change-me")
CRON_KEY = os.getenv("CRON_KEY", "change-me")
ALLOWED = {int(x) for x in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if x.strip()}
DB_PATH = os.getenv("DB_PATH", "khata.db")
BUFFER = 0.15  # safety buffer kept out of spendable cash
