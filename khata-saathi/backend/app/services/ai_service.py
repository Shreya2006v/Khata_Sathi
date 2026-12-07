import json
import re
from typing import Any
from app.config import settings
from app.schemas import ExpiryPhotoSchema, ExtractedItem, VoiceIntentSchema

VOICE_SYSTEM_PROMPT = """You are Khata Saathi, an assistant for a rural Indian kirana shop owner.
The user speaks in Hindi, Kannada, English, or a mix (Hinglish/Kanglish).
Extract the exact intent and structured fields and return ONLY valid JSON matching:
{
  "intent": "add_khata" | "repayment" | "add_expiry_batch" | "check_weekly_summary" | "add_event" | "update_cash" | "prepare_salesman_list" | "greeting_or_unknown",
  "customer_name": string or null,
  "amount": number or null,
  "items": [{"name": "english lowercase singular item name", "qty": number, "unit": string}],
  "item_name": string or null,
  "days_until_expiry": integer or null,
  "expiry_date": "YYYY-MM-DD" or null,
  "quantity": integer or null,
  "unit_cost": number or null,
  "event_name": string or null,
  "event_date": "YYYY-MM-DD" or null,
  "transcript": "what was said",
  "reply_text": "short friendly confirmation in the shop language"
}
Rules:
- add_khata = customer took goods on credit (udhaar) with a valid rupee amount > 0.
- repayment = customer paid money back with a valid rupee amount > 0.
- add_expiry_batch = owner mentions a product's expiry, "expires", "expiry", "days left", "best before", or shelf life (e.g. "bhagya rice expires in 15 days"). Extract item_name, days_until_expiry (integer, e.g. 15) or expiry_date ("YYYY-MM-DD"), quantity (default 1), and unit_cost (default 50). NEVER classify expiry/shelf-life messages as add_khata and NEVER treat the number of days as an amount in rupees.
- greeting_or_unknown = greetings (like "Hey", "Hi", "Hello", "Namaste"), unclear messages, or messages with no valid credit/repayment rupee amount.
- check_weekly_summary = owner asks for weekly report, dues, or safe cash.
- prepare_salesman_list = owner asks to prepare salesman order list / restock list.
- Never invent amounts not stated."""

EXPIRY_SYSTEM_PROMPT = """You are reading a photo of a packaged grocery product in an Indian kirana shop.
Extract the product name, expiry/best-before date (YYYY-MM-DD), quantity, and estimated unit cost in INR if visible.
Return ONLY valid JSON:
{
  "item_name": string,
  "expiry_date": "YYYY-MM-DD" or null,
  "quantity": integer (default 1),
  "unit_cost": number (default 50.0)
}"""


class AIService:
    def __init__(self, client: Any = None):
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in backend/.env to use Gemini multimodal AI."
            )
        from google import genai
        self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
        return self._client

    def _generate_json(self, contents: list) -> dict:
        from google.genai import types
        client = self._get_client()
        model = settings.GEMINI_MODEL
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0),
            )
            return json.loads(response.text)
        except Exception as exc:
            if "404" in str(exc) and model != "gemini-3.8-flash":
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=contents,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0),
                )
                return json.loads(response.text)
            raise

    def parse_voice_audio(self, audio_bytes: bytes, mime_type: str = "audio/ogg", language: str = "hi") -> VoiceIntentSchema:
        from google.genai import types
        prompt = f"{VOICE_SYSTEM_PROMPT}\nTarget reply_text language code: {language}."
        data = self._generate_json([types.Part.from_bytes(data=audio_bytes, mime_type=mime_type), prompt])
        return VoiceIntentSchema(**data)

    def parse_expiry_photo(self, image_bytes: bytes, mime_type: str = "image/jpeg") -> ExpiryPhotoSchema:
        from google.genai import types
        data = self._generate_json([types.Part.from_bytes(data=image_bytes, mime_type=mime_type), EXPIRY_SYSTEM_PROMPT])
        return ExpiryPhotoSchema(**data)

    def parse_text_message(self, text: str, language: str = "hi") -> VoiceIntentSchema:
        if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "your_gemini_api_key_here":
            try:
                prompt = f"{VOICE_SYSTEM_PROMPT}\nTarget reply_text language code: {language}.\nMessage: {text}"
                data = self._generate_json([prompt])
                return VoiceIntentSchema(**data)
            except Exception as exc:
                print(f"[ai_service] Gemini text parse fallback due to: {exc}")
        return self._fallback_parse_text(text, language)

    def _fallback_parse_text(self, text: str, language: str) -> VoiceIntentSchema:
        """Deterministic text parser when GEMINI_API_KEY is unset (local demo / smoke test)."""
        lower = text.strip().lower()

        if any(k in lower for k in ["expire", "expires", "expiry", "days left", "shelf life", "best before"]):
            days_match = re.search(r"(\d+)\s*(?:days?|din)", lower)
            days = int(days_match.group(1)) if days_match else 14
            # Extract product name before the expiry keyword
            item_part = re.split(r"\b(?:expire|expires|expiry|days left|shelf life|best before)\b", text.strip(), maxsplit=1, flags=re.IGNORECASE)[0]
            item_name = re.sub(r"^(?:the|a|an)\s+", "", item_part.strip(" ,:-"), flags=re.IGNORECASE).strip()
            return VoiceIntentSchema(
                intent="add_expiry_batch",
                item_name=item_name.title() if item_name else "Product",
                days_until_expiry=days,
                quantity=1,
                unit_cost=50.0,
                transcript=text,
                reply_text="",
            )

        if any(k in lower for k in ["report", "summary", "weekly", "hisab", "paisa", "money"]):
            return VoiceIntentSchema(intent="check_weekly_summary", transcript=text, reply_text="")

        if any(k in lower for k in ["order", "salesman", "restock", "list", "kharidi"]):
            return VoiceIntentSchema(intent="prepare_salesman_list", transcript=text, reply_text="")

        amt_match = re.search(r"(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)", lower)
        amount = float(amt_match.group(1)) if amt_match else None

        if any(k in lower for k in ["cash", "galla"]) and amount is not None and amount >= 0:
            return VoiceIntentSchema(intent="update_cash", amount=amount, transcript=text, reply_text="")

        greetings = {"hi", "hey", "hello", "namaste", "namaskara", "hii", "helo", "good morning", "good evening", "help"}
        cleaned_lower = re.sub(r"[^\w\s]", "", lower).strip()
        if cleaned_lower in greetings or amount is None or amount <= 0:
            return VoiceIntentSchema(intent="greeting_or_unknown", transcript=text, reply_text="")

        if any(k in lower for k in ["paid", "repay", "returned", "diya", "jama"]):
            name_match = re.match(r"^([A-Za-z]+)", text.strip())
            name = name_match.group(1).title() if name_match else "Customer"
            return VoiceIntentSchema(
                intent="repayment",
                customer_name=name,
                amount=amount,
                transcript=text,
                reply_text="",
            )

        # Default to add_khata only when a valid positive amount is present
        name_match = re.match(r"^([A-Za-z]+)", text.strip())
        name = name_match.group(1).title() if name_match else "Customer"
        known_items = ["sugar", "oil", "rice", "atta", "dal", "tea", "soap", "parle-g", "milk", "salt"]
        items = [ExtractedItem(name=item, qty=1, unit="unit") for item in known_items if item in lower]
        return VoiceIntentSchema(
            intent="add_khata",
            customer_name=name,
            amount=amount,
            items=items,
            transcript=text,
            reply_text="",
        )


ai_service = AIService()
