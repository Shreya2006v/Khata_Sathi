from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
import db, bot, jobs, config


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/")
def health():
    return {"ok": True}


@app.post("/webhook/{secret}")
async def webhook(secret: str, req: Request, bg: BackgroundTasks):
    if secret != config.WEBHOOK_SECRET:
        raise HTTPException(403)
    bg.add_task(bot.handle_update, await req.json())  # return 200 fast, process after
    return {"ok": True}


@app.get("/run-daily-jobs")
async def daily(key: str):
    if key != config.CRON_KEY:
        raise HTTPException(403)
    return {"sent": await jobs.run()}
