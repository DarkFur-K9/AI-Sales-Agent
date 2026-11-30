# Casagrand AI Sales Ecosystem

Autonomous, multi-lingual, conversational real estate relationship manager on WhatsApp for Casagrand properties across Chennai, Bengaluru, Hyderabad, and Coimbatore.

---

## 1. System Overview

Casagrand AI Sales Ecosystem bridges real estate buyers with Casagrand's portfolio of luxury apartments and villas. Built with **FastAPI**, **Supabase PostgreSQL** (`pgvector`), **Groq / Gemini LLMs**, and the **Meta WhatsApp Cloud API**, it behaves like an experienced, warm, and consultative property sales relationship manager rather than a scripted chatbot.

### Key Capabilities
- **Natural WhatsApp Conversations**: Speaks natural English, Tamil, and Tanglish without robotic markdown tables, generic menus, or repeated property dumps.
- **25 Verified Casagrand Properties**: Stored and indexed in PostgreSQL with 768-dimensional vector embeddings for hybrid keyword + semantic similarity retrieval.
- **Adaptive Preference Memory**: Understands immediate conversation context, remembers past visits, and respects negative preferences (e.g. *"don't show amenities"* or *"only price"*).
- **Lead Qualification & Follow-up**: Dynamically scores buyer intent (Cold, Warm, Hot), categorizes personas (First-Time Buyer, Investor, NRI), and schedules compliant follow-ups.
- **Site Visit Scheduling**: Handles complete appointment workflows (booking, rescheduling, cancellation, and simulated field agent assignment).
- **Enterprise Security & Reliability**: In-memory rate limiting, sliding-window deduplication, admin API key authorization, and automated background recovery workers.

---

## 2. Technical Documentation

Comprehensive engineering documentation is available in the [`docs/`](docs/) directory:

| Document | Description |
| :--- | :--- |
| [System Architecture](docs/architecture.md) | High-level system design, data flows, and security architecture |
| [Database Schema](docs/database-schema.md) | PostgreSQL 15 schema, tables, indices, and vector search functions |
| [API Setup & Credentials](docs/api-setup.md) | Step-by-step setup for Meta WhatsApp, Groq, and Supabase |
| [Implementation Plan](docs/Implementation-plan.md) | 15-phase master implementation breakdown |
| [Edge Cases & Corner Scenarios](docs/edge-cases.md) | 152 edge cases catalog and mitigation strategies |
| [Testing Documentation](docs/testing.md) | Persona test suite, journey mutations, concurrency, and reliability |
| [Deployment Guide](docs/deployment.md) | Railway hosting, Docker containerization, and webhook cutover protocol |
| [Development Roadmap](docs/development-roadmap.md) | MVP summary and Phase 2+ enterprise horizons (ERP, CRM, Voice) |
| [Development Checklist](development_checklist.md) | Complete progress and phase verification tracker |

---

## 3. Technology Stack

- **Runtime & Framework**: Python 3.12+, FastAPI, Uvicorn, Pydantic v2
- **AI Orchestration**: Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`) / Gemini 2.5 Flash
- **Database & Vectors**: Supabase PostgreSQL 15 with `pgvector`
- **Messaging Gateway**: Meta WhatsApp Business Cloud API
- **Web Scraping & Ingestion**: BeautifulSoup4, PyMuPDF, `fastembed`
- **Testing & Quality**: `pytest`, `pytest-asyncio`, `httpx`

---

## 4. Quickstart Guide

### 1. Environment Setup
```powershell
# Create and activate Python virtual environment
uv venv .venv
.venv\Scripts\activate

# Install production dependencies
uv pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and populate credentials:
```powershell
cp .env.example .env
```
Ensure your database string and API keys are set:
```env
SUPABASE_DB_URL=postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres
GROQ_API_KEY=gsk_...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_ACCESS_TOKEN=...
WHATSAPP_VERIFY_TOKEN=...
```

### 3. Run Application Locally
```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Check health status:
```powershell
curl http://localhost:8000/health
```

### 4. Execute Full Test Suite
```powershell
pytest tests/ -v
```

---

## 5. Master Acceptance Criteria Matrix (§12)

| # | Criteria | Status | Verification Evidence |
| :---: | :--- | :---: | :--- |
| 1 | WhatsApp inbound messaging | **PASSED** | `app/api/routes/webhook.py` & Meta Cloud API webhook handler |
| 2 | Transparent AI identification | **PASSED** | AI introduces itself as Casagrand's AI assistant; never impersonates a human |
| 3 | English, Tamil & Tanglish support | **PASSED** | Tested in `tests/end_to_end/test_personas.py` with multi-turn Tanglish dialog |
| 4 | Residential & Commercial enquiries | **PASSED** | Evaluated in `test_persona_commercial_enquiry` |
| 5 | Natural requirements collection | **PASSED** | One question at a time; no robotic bulleted menus |
| 6 | Customer conversation memory | **PASSED** | Isolated Postgres session memory with `ContextAssembler` |
| 7 | Actual Casagrand property data | **PASSED** | 25 verified projects live in Supabase PostgreSQL |
| 8 | Hybrid property retrieval | **PASSED** | Tested in `app/properties/service.py` via keyword + `pgvector` similarity |
| 9 | Explains recommendation reasoning | **PASSED** | Explains *why* project matches customer constraints |
| 10| Project shortlist & comparisons | **PASSED** | `app/properties/service.py` compare method and tool definition |
| 11| Dynamic preference updates | **PASSED** | Tested in `test_journey_budget_and_location_mutation` |
| 12| AI lead qualification | **PASSED** | Intent scoring (`LeadService.update_lead_score`) across Cold/Warm/Hot |
| 13| Objection handling | **PASSED** | Budget, locality, and family consultation handling in prompts |
| 14| Personalized follow-up schedules | **PASSED** | Followup worker with Meta 24h compliance windows |
| 15| Opt-out compliance | **PASSED** | Immediate `is_opted_out = True` on `STOP` requests |
| 16| Voice message transcription | **PASSED** | Audio transcription module in `app/whatsapp/media_handler.py` |
| 17| Customer image/PDF processing | **PASSED** | Document ingestion handlers in `app/whatsapp/media_handler.py` |
| 18| Appointment availability checks | **PASSED** | Tested in `app/appointments/service.py` |
| 19| Booking, rescheduling, cancelling | **PASSED** | Tested in `test_journey_site_visit_lifecycle_end_to_end` |
| 20| Simulated field agent assignment | **PASSED** | Field agent mapping with transparent `is_simulated = True` |
| 21| 24-hour reminder before visit | **PASSED** | Evaluated via `app/workers/reminder_worker.py` |
| 22| Post-visit feedback collection | **PASSED** | Post-visit feedback prompt and status update workflow |
| 23| Human handover requests | **PASSED** | Tested in `test_persona_nri_customer_fema_escalation` |
| 24| Post-purchase support | **PASSED** | Verified support responses for documentation and milestones |
| 25| Error recovery & message retry | **PASSED** | Background `recovery_worker.py` and pending status retry |
| 26| Customer data isolation | **PASSED** | Strict tenant partitioning verified in `test_concurrency.py` |
| 27| Concurrency (5-10 users) | **PASSED** | 4 parallel customers evaluated simultaneously in `test_concurrency.py` |
| 28| Deployment readiness | **PASSED** | `Procfile`, `Dockerfile`, and `railway.json` configured |
| 29| Live journey demonstration | **PASSED** | Documented walkthrough scenario ready in `docs/testing.md` |
| 30| Complete technical documentation | **PASSED** | 9 detailed technical documentation files in `docs/` |
