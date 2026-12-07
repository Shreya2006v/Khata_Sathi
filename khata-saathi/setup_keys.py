"""Run once: python setup_keys.py  -> creates your .env file by asking for the two keys."""
import secrets
token = input("Paste your Telegram bot token (from BotFather): ").strip()
gem = input("Paste your Gemini API key: ").strip()
with open(".env", "w") as f:
    f.write(f"TELEGRAM_BOT_TOKEN={token}\nGEMINI_API_KEY={gem}\nGEMINI_MODEL=gemini-2.5-flash\n"
            f"WEBHOOK_SECRET={secrets.token_urlsafe(24)}\nCRON_KEY={secrets.token_urlsafe(24)}\nALLOWED_CHAT_IDS=\nDB_PATH=khata.db\n")
print(".env created. Now run: python poll.py")
