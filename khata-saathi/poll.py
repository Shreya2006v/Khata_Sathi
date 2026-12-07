"""Local dev: no public URL needed. Run: python poll.py"""
import asyncio
import db, tg, bot


async def main():
    db.init()
    await tg.call("deleteWebhook")
    print("Khata Saathi running. Message your bot on Telegram. Ctrl+C to stop.")
    offset = 0
    while True:
        r = await tg.call("getUpdates", offset=offset, timeout=30)
        for u in r.get("result", []):
            offset = u["update_id"] + 1
            try:
                await bot.handle_update(u)
            except Exception as e:
                print("error:", e)

asyncio.run(main())
