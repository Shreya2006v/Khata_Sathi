"""All Gemini calls live here. Swap the model by editing only this file."""
import json
import config

_client = None


def _gen(parts):
    global _client
    from google import genai
    from google.genai import types
    if _client is None:
        _client = genai.Client(api_key=config.GEMINI_KEY)
    r = _client.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=parts,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0),
    )
    return json.loads(r.text)


VOICE_PROMPT = """You listen to a voice note from a village kirana (grocery) shop owner in India.
Language may be Kannada, Hindi, Telugu, Marathi, Tamil or English, often mixed.
Return ONLY JSON:
{"intent": "add_khata" | "payment_received" | "check_balance" | "unknown",
 "customer_name": string or null,
 "items": [{"name": "english lowercase singular item name", "qty": "as spoken or null"}],
 "amount": number or null,
 "transcript": "what was said, in original language"}
add_khata = goods given on credit (udhaar). payment_received = customer paid money back.
check_balance = owner asks how much a customer owes. Never guess an amount that was not said."""

EXPIRY_PROMPT = """This is a photo of a packaged product in an Indian shop. Read the expiry / best-before date.
Return ONLY JSON: {"product_name": string or null, "expiry_date": "YYYY-MM-DD" or null, "confidence": "high" or "low"}
Dates are usually DD/MM/YY or MM/YYYY. If only month and year, use the last day of that month.
If only a manufacture date and a 'best before N months' are printed, compute the expiry.
If you cannot read it, return expiry_date null."""


def parse_voice(audio: bytes):
    from google.genai import types
    return _gen([types.Part.from_bytes(data=audio, mime_type="audio/ogg"), VOICE_PROMPT])


def parse_expiry(image: bytes):
    from google.genai import types
    return _gen([types.Part.from_bytes(data=image, mime_type="image/jpeg"), EXPIRY_PROMPT])
