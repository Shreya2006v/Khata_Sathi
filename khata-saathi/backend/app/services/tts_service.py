import asyncio
import uuid
import edge_tts
from app.config import settings

VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
    "kn": "kn-IN-SapnaNeural",
    "en": "en-IN-NeerjaNeural",
}


async def generate_voice_reply(text: str, language: str = "hi") -> str | None:
    """Generate a regional MP3 voice reply using edge-tts and return its static URL."""
    if not text or not text.strip():
        return None
    voice = VOICE_MAP.get(language, VOICE_MAP["hi"])
    filename = f"reply_{uuid.uuid4().hex[:12]}.mp3"
    output_path = settings.AUDIO_OUTPUT_DIR / filename
    try:
        communicate = edge_tts.Communicate(text.strip(), voice)
        await asyncio.wait_for(communicate.save(str(output_path)), timeout=12.0)
        if output_path.exists() and output_path.stat().st_size > 0:
            return f"/static/audio/{filename}"
    except Exception as exc:
        print(f"[tts_service] edge-tts failed: {exc}")
    return None
