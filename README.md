# SAHAYAK AI — Universal Multimodal Intelligence & Emergency Action Orchestration Platform

**Tagline:** *"From Human Chaos to Coordinated Action."*  
Built for **Prompt Wars** — a Gemini-powered universal bridge between messy human intent and complex emergency coordination systems.

---

## Core Capabilities

1. **Multimodal Input Engine** (`/create`):
   - Simultaneously ingests **Voice** (live microphone recording + audio upload in Bengali, Hindi, and English with editable transcript), **Scene Photographs**, **Medical PDFs / Prescriptions / Lab Reports** (real text extraction via PyMuPDF), and **Mixed-Language Natural Text**.
   - Includes 1-click demonstration samples (Kolkata Urban Flooding + Bengali Voice + Medical History PDF) so judges can test the full workflow immediately.
2. **Gemini Intelligence Engine** (`backend/app/services/gemini_engine.py`):
   - Uses the Google Gen AI SDK (`google-genai`) with strict Pydantic JSON schema validation (`GeminiExtractionSchema`) and multimodal `Part` understanding.
   - Never invents missing locations, diagnoses, or timestamps. Runs in a clearly-labeled `demo_fallback` reasoning mode when `GEMINI_API_KEY` is omitted.
3. **Reality Verification Engine** (`backend/app/services/verification_engine.py`):
   - Classifies claims strictly into `VERIFIED`, `UNVERIFIED`, `CONFLICTING`, or `UNKNOWN`.
   - Separates **User-Supplied Facts**, **AI-Extracted Intelligence**, **Externally Checked Telemetry**, and **AI Recommendations**.
4. **Live Context Fusion** (`backend/app/services/context_fusion.py`):
   - Integrates OpenWeatherMap, Civic NewsAPI, and facility routing when configured; uses explicitly-labeled `SIMULATED` city context feeds otherwise.
5. **Human-Gated Action Orchestration** (`/actions`):
   - Enforces `PROPOSED → REVIEWED → APPROVED → EXECUTED → COMPLETED` (plus `REJECTED`/`FAILED`/`PENDING`).
   - Requires explicit human confirmation before executing external/consequential drafts and generates **real downloadable PDF emergency briefings** (`/api/incidents/{id}/report.pdf`).
6. **Chaos Simulator** (`/simulator`):
   - Three evolving multi-stage Indian emergency scenarios (`Kolkata Urban Flooding`, `Medical Emergency`, `Road Accident`) with live AI re-reasoning and a **Recommendation Diff** panel showing what changed at each stage.
7. **Live Tactical Map & Incident History** (`/map`, `/history`):
   - Priority-filtered geo-tactical map, nearby facility status, searchable incident archive, and inline Missing Information clarification loop.

---

## Project Structure

```text
.
├── .env.example
├── README.md
├── supabase/
│   └── schema.sql            # PostgreSQL schema + Row Level Security (RLS)
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py           # FastAPI entry point, CORS, security headers, rate limit
│   │   ├── core/             # Config & upload/input security validation
│   │   ├── models/           # Strict Pydantic v2 schemas
│   │   ├── db/               # SQLite local persistence + Supabase mirror + demo seed
│   │   ├── services/         # Gemini, Verification, Context Fusion, Actions, Simulator
│   │   └── api/              # REST endpoints
│   └── tests/
│       └── test_api.py       # Pytest integration suite
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── context/          # Shared state & accessibility announcer
        ├── components/       # LayoutShell, VerificationPanel, ActionCardList, TacticalMap
        ├── pages/            # 8 views (Command Center, Create, Intelligence, Map, Actions, Simulator, History, Settings)
        └── __tests__/        # Vitest + React Testing Library checks
```

---

## Quick Start (Local Development & Judge Demo Mode)

### 1. Environment Setup (Optional for Demo Mode)
Copy `.env.example` to `.env` (or `backend/.env`).  
Without any API keys, **SAHAYAK AI** runs out-of-the-box in clearly-labeled **Demo Mode** with local SQLite persistence (`backend/data/sahayak.db`).  
To enable live Gemini multimodal reasoning, set `GEMINI_API_KEY` in `.env`.

### 2. Run the FastAPI Backend
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
API docs are available at `http://localhost:8000/docs`.

### 3. Run the React Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Manual Testing Commands

### Backend (`pytest`)
```powershell
cd backend
python -m pytest -v
```

### Frontend (`vitest` & production build)
```powershell
cd frontend
npm test
npm run build
```

---

## Security & Safety Highlights
- **Zero Frontend Secrets:** All API keys stay strictly in backend `.env`.
- **Upload Hardening:** Extension allowlist, MIME type validation, magic-byte signature verification, 10 MB size cap, UUID-safe filenames, and HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`).
- **Life-Safety Guardrails:** Persistent **India Emergency 112** banner, explicit non-diagnostic disclaimer, and mandatory human approval before executing external drafts.
- **Accessibility:** Skip-to-content link, `aria-live` status announcer, keyboard-navigable sidebar/modals, WCAG-AA dark contrast, High Contrast toggle, and `prefers-reduced-motion` support.
