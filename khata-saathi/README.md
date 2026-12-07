# Khata Saathi (₹0, Production-Ready Kirana Advisor)

**Khata Saathi** is a vernacular WhatsApp voice & photo assistant (plus an instant Mobile Web Simulator & Shop Money Dashboard) that turns a rural kirana shop's credit notebook (`khata`) into a cash-aware buying advisor.

## Tech Stack (100% Free / ₹0)
- **Backend:** FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 (SQLite by default, PostgreSQL/Supabase compatible via `DATABASE_URL`)
- **Multimodal AI:** Google Gemini API (`google-genai` SDK, `gemini-3.8-flash` free tier) for raw audio & expiry-date photo extraction
- **Vernacular TTS:** `edge-tts` (Hindi, Kannada, English regional MP3 voice replies)
- **Frontend:** React + Vite + Tailwind CSS
- **Real WhatsApp + Simulator:** Official Meta WhatsApp Cloud API (`/webhook`) + Mobile Web Simulator (`/api/simulator/*`)

## Quick Start

### 1. Configure Environment
```bash
cd backend
cp .env.example .env
# Add your free GEMINI_API_KEY from https://aistudio.google.com
```

### 2. Launch Backend
```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate  |  Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Launch Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` to use the **WhatsApp Simulator**, **Shop Money & Khata Dashboard**, **Salesman Order Card**, and **Village Insights**.

## Running Automated Tests
```bash
cd backend
pytest -v
```

## Meta WhatsApp Cloud API Setup
1. Expose your backend URL (e.g., Render/Railway or `ngrok http 8000`).
2. In the Meta Developer Portal → WhatsApp → Configuration:
   - **Callback URL:** `https://your-domain.com/webhook`
   - **Verify Token:** value of `WHATSAPP_VERIFY_TOKEN` in `backend/.env`
3. Set `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID` in `backend/.env`.
