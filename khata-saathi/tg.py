import httpx
import config

API = f"https://api.telegram.org/bot{config.BOT_TOKEN}"
FILES = f"https://api.telegram.org/file/bot{config.BOT_TOKEN}"


async def call(method, **params):
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{API}/{method}", json=params)
        return r.json()


async def send(chat, text, buttons=None):
    p = {"chat_id": chat, "text": text}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
    return await call("sendMessage", **p)


async def download(file_id):
    info = await call("getFile", file_id=file_id)
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.get(f"{FILES}/{info['result']['file_path']}")
        return r.content
