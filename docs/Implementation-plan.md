# Casagrand AI Sales Ecosystem — Phase-Wise Implementation Plan

> [!NOTE]
> This implementation plan operationalizes the [System Architecture](file:///c:/Users/jagad/OneDrive/Desktop/Casagrand-Sale-Agnt/docs/architecture.md) and [Problem Statement](file:///c:/Users/jagad/OneDrive/Desktop/Casagrand-Sale-Agnt/docs/Problem_Statement.txt) into 15 sequential/partially parallel phases. Each phase must pass its **Acceptance Criteria** before advancing to the next.

---

## Phase Dependency Overview

```mermaid
flowchart TD
    P1["Phase 1: Project Foundation"] --> P2["Phase 2: Database Architecture"]
    P1 --> P7["Phase 7: WhatsApp Integration"]
    P1 --> P12["Phase 12: Security & Reliability"]
    P2 --> P3["Phase 3: Property Data Collection"]
    P2 --> P4["Phase 4: Property Retrieval"]
    P2 --> P5["Phase 5: AI Orchestrator"]
    P2 --> P6["Phase 6: Customer Memory"]
    P3 --> P4
    P4 --> P5
    P5 --> P6
    P5 --> P7
    P6 --> P7
    P5 --> P8["Phase 8: Lead Qualification"]
    P6 --> P8
    P7 --> P9["Phase 9: Follow-up Engine"]
    P8 --> P9
    P7 --> P10["Phase 10: Site-Visit Management"]
    P8 --> P10
    P7 --> P11["Phase 11: Human Handover"]
    P8 --> P11
    P7 --> P12
    P9 --> P13["Phase 13: End-to-End Testing"]
    P10 --> P13
    P11 --> P13
    P12 --> P13
    P13 --> P14["Phase 14: Deployment"]
    P14 --> P15["Phase 15: Final Delivery & Demo"]
```

---

## Credential Gateways (Just-In-Time Policy)

Per Section 9 of the Problem Statement, external credentials are **never requested upfront**. They are requested only at the exact phase that requires them:

| Phase | Required Credentials |
|---|---|
| Phase 1 | None (runs 100% locally) |
| Phase 2 | `SUPABASE_URL`, `SUPABASE_DB_URL` (for live migration & integration tests) |
| Phase 5 | `GROQ_API_KEY` (for live LLM orchestrator & tool-calling tests) |
| Phase 7 | `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `META_APP_SECRET` (test webhook only; do not replace production bot) |
| Phase 14 | Railway project environment variables + explicit user approval before switching production webhook |

---

## Phase 1 — Project Foundation

1. **Objective**: Establish the repository skeleton, Python virtual environment, FastAPI application entry point, configuration management, structured logging, error handling, health-check endpoint, and initial test suite.
2. **Problem Being Solved**: Without a clean, modular foundation and standardized configuration/logging, downstream database, AI, and webhook modules will become tightly coupled and hard to test or deploy.
3. **Technical Design**:
   - Use `pydantic-settings` (`BaseSettings`) to load and validate environment variables from `.env` with safe defaults for local startup.
   - Configure structured JSON logging (`app/core/logging.py`) with request/correlation context and secret redaction.
   - Define a centralized `AppError` exception hierarchy (`app/core/exceptions.py`) registered on the FastAPI app.
   - Expose `GET /health` returning service status, version, and environment readiness.
4. **Files and Components to Implement**:
   - `app/__init__.py`, `app/main.py`, `app/config.py`
   - `app/api/__init__.py`, `app/api/dependencies.py`, `app/api/routes/__init__.py`, `app/api/routes/health.py`
   - `app/core/__init__.py`, `app/core/logging.py`, `app/core/exceptions.py`
   - `.env.example`, `.gitignore`, `requirements.txt`, `README.md`, `development_checklist.md`
   - `tests/conftest.py`, `tests/unit/test_health.py`, `tests/unit/test_config.py`
5. **Required Dependencies**:
   - `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-dotenv`, `pytest`, `httpx`, `pytest-asyncio`
6. **Implementation Steps**:
   1. Initialize Python virtual environment and pin compatible dependency versions in `requirements.txt`.
   2. Create `.gitignore` (excluding `.env`, `__pycache__/`, `.venv/`, logs, downloaded media) and `.env.example` with placeholders.
   3. Implement `app/config.py`, `app/core/logging.py`, and `app/core/exceptions.py`.
   4. Implement `app/api/routes/health.py` and wire `app/main.py`.
   5. Create `README.md` (local setup instructions) and `development_checklist.md`.
   6. Write unit tests for `/health` and configuration loading.
7. **Testing Procedure**:
   - Start FastAPI locally with `uvicorn app.main:app --reload` and verify `GET /health` returns `200 OK`.
   - Run `pytest tests/unit/test_health.py tests/unit/test_config.py`.
   - Run `git status` / check `.gitignore` to confirm no secrets are tracked.
8. **Acceptance Criteria**:
   - Application starts locally without errors.
   - `GET /health` returns `200 OK` with expected JSON payload.
   - Configuration loads cleanly from environment / `.env`.
   - No secrets are committed; `.env.example` contains only placeholders.
   - All Phase 1 automated tests pass.
9. **Known Limitations**:
   - `/health` checks application liveness only; DB and Groq connectivity checks are added in Phases 2 and 5.
10. **Next Phase Dependencies**:
    - Phase 2 (Database Architecture), Phase 7 (WhatsApp Integration), and Phase 12 (Security) depend on Phase 1's app factory, config, and logging.

---

## Phase 2 — Database Architecture

1. **Objective**: Design and implement the Supabase PostgreSQL + `pgvector` schema, migrations, connection pooling, indexes, customer isolation rules, and async repository CRUD layer.
2. **Problem Being Solved**: Customer conversations, structured profiles, scraped property catalogs, embeddings, lead stages, follow-ups, appointments, and consent records require durable, relational + vector storage with strict customer isolation.
3. **Technical Design**:
   - Use `asyncpg` connection pool (`app/database/connection.py`) with SSL enforced for Supabase.
   - Enable `pgvector` extension and create all 16 tables defined in `docs/architecture.md` §4.1:
     `customers`, `customer_profiles`, `conversations`, `messages`, `properties`, `property_embeddings`, `property_amenities`, `property_media`, `property_sources`, `shortlists`, `lead_stages`, `follow_ups`, `appointments`, `field_agents`, `handover_requests`, `consent_records`, `uploaded_files` (17 tables total including `property_embeddings`).
   - Enforce `UNIQUE` constraint on `customers.phone_number` and `messages.wa_message_id`.
   - Add HNSW index on `property_embeddings.embedding` and B-tree/partial indexes per `docs/architecture.md` §4.3.
   - Enforce customer-level isolation in every repository query by requiring `customer_id` scoping.
4. **Files and Components to Implement**:
   - `app/database/__init__.py`, `app/database/connection.py`, `app/database/models.py`
   - `app/database/migrations/001_initial_schema.sql`, `002_pgvector_setup.sql`, `003_indexes.sql`
   - `app/database/repositories/`: `customer_repo.py`, `message_repo.py`, `property_repo.py`, `shortlist_repo.py`, `lead_repo.py`, `followup_repo.py`, `appointment_repo.py`, `agent_repo.py`, `handover_repo.py`, `consent_repo.py`
   - `docs/database-schema.md`
   - `tests/integration/test_db_operations.py`
5. **Required Dependencies**:
   - `asyncpg`, `pgvector` (PostgreSQL extension)
   - **Credential Check**: Request `SUPABASE_URL` / `SUPABASE_DB_URL` before running live migrations.
6. **Implementation Steps**:
   1. Write SQL migration scripts (`001`–`003`) and a lightweight migration runner script.
   2. Implement `connection.py` with lifecycle hooks in `app/main.py` (`lifespan`) and update `/health` to verify DB ping.
   3. Define Pydantic DB models in `app/database/models.py`.
   4. Implement async repository classes with parameterized SQL (preventing SQL injection) and strict `customer_id` scoping.
   5. Document schema in `docs/database-schema.md`.
7. **Testing Procedure**:
   - Apply migrations to Supabase PostgreSQL.
   - Run `pytest tests/integration/test_db_operations.py` testing CRUD, foreign key constraints, duplicate `wa_message_id` rejection, and cross-customer isolation (Customer A cannot read Customer B's records).
8. **Acceptance Criteria**:
   - Migrations apply cleanly and are repeatable.
   - All tables, foreign keys, and indexes exist in Supabase.
   - Records persist and validate cleanly.
   - Customer isolation is verified by automated tests.
   - `/health` reports healthy DB connectivity.
9. **Known Limitations**:
   - Property and embedding tables are empty until Phases 3 and 4 populate them.
10. **Next Phase Dependencies**:
    - Phases 3, 4, 5, and 6 depend on Phase 2's schema and repositories.

---

## Phase 3 — Property Data Collection

1. **Objective**: Build the hybrid scraping pipeline to collect all publicly listed Casagrand projects across all operating cities, normalize and deduplicate records, track sources/changes, and store them in PostgreSQL.
2. **Problem Being Solved**: Recommendations must be grounded in real, verified, multi-city Casagrand project data rather than hardcoded samples or fabricated LLM knowledge.
3. **Technical Design**:
   - **Discovery** (`scraper/discover.py`): Crawl `casagrand.co.in` sitemaps/listing pages across all cities (Chennai, Bengaluru, Hyderabad, Coimbatore, Pune, etc.) to enumerate project URLs.
   - **Hybrid Extraction** (`scraper/scrape.py`, `scraper/extract_pdf.py`):
     - `BeautifulSoup4` for static HTML pages.
     - `Playwright` (headless Chromium) for JS-rendered project details/tabs.
     - `PyMuPDF` (`fitz`) / `pdfplumber` for publicly linked project brochures.
   - **Normalization & Deduplication** (`scraper/normalize.py`, `scraper/deduplicate.py`): Standardize city names, BHK formats, price strings, and project statuses (`ongoing`, `upcoming`, `completed`); deduplicate by `(project_name, city, location)` composite key.
   - **Change Detection**: Compute `raw_data_hash` in `property_sources`; skip unchanged properties and flag missing/uncertain fields as `NULL` / `pricing_verified = false`.
   - **Weekly Schedule** (`scraper/scheduler.py`): APScheduler cron job (Sunday 2:00 AM IST) + manual CLI `scripts/run_scraper.py`.
4. **Files and Components to Implement**:
   - `scraper/__init__.py`, `discover.py`, `scrape.py`, `extract_pdf.py`, `normalize.py`, `deduplicate.py`, `scheduler.py`
   - `scripts/run_scraper.py`
   - `tests/unit/test_normalize.py`, `tests/unit/test_deduplicate.py`, `tests/integration/test_scraper_pipeline.py`
5. **Required Dependencies**:
   - `beautifulsoup4`, `lxml`, `playwright`, `pymupdf`, `pdfplumber`, `httpx`, `apscheduler`
6. **Implementation Steps**:
   1. Implement URL discovery and respectful rate-limiting (polite delays, no auth/anti-bot bypass).
   2. Implement static + Playwright scrapers and PDF brochure text extractor.
   3. Implement normalizer (explicitly leaving missing prices/dates as `None`) and deduplicator.
   4. Wire persistence into `property_repo.py` (`properties`, `property_amenities`, `property_media`, `property_sources`).
   5. Add weekly scheduler and manual CLI trigger.
7. **Testing Procedure**:
   - Unit test normalization and deduplication with fixture HTML/PDFs.
   - Run `python scripts/run_scraper.py` against public Casagrand listings and inspect PostgreSQL rows for completeness, source URLs, and absence of fabricated fields.
8. **Acceptance Criteria**:
   - Pipeline discovers and scrapes Casagrand projects across operating cities.
   - Extracted data persists in PostgreSQL with `source_url` and `last_verified_at`.
   - Duplicate runs update/skip without creating duplicate project rows.
   - Missing fields remain explicitly unknown (`NULL` / `pricing_verified = false`).
   - Failures on individual URLs are logged without crashing the pipeline.
9. **Known Limitations**:
   - Unit-level real-time inventory is out of scope for MVP (project-level only; simulated availability handled in Phase 10).
10. **Next Phase Dependencies**:
    - Phase 4 (Property Knowledge and Retrieval) requires populated property records from Phase 3.

---

## Phase 4 — Property Knowledge and Retrieval

1. **Objective**: Implement local embedding generation, `pgvector` semantic search, structured SQL filtering, hybrid search merging, and configurable multi-factor ranking.
2. **Problem Being Solved**: Pure SQL cannot match lifestyle/semantic queries (e.g., "quiet family community near IT parks with good greenery"), while pure vector search ignores hard constraints like budget, city, and BHK.
3. **Technical Design**:
   - **Local Embeddings**: Use `sentence-transformers/all-MiniLM-L6-v2` (384-dim, zero API cost) to embed project descriptions + amenities + location context into `property_embeddings`.
   - **Incremental Embedding**: Only regenerate embeddings when `properties.updated_at > property_embeddings.created_at`.
   - **Hybrid Search** (`app/properties/service.py`):
     1. Run SQL structured filter (`city`, `budget`, `bhk_configs`, `category`, `project_status`) returning up to 50 candidates.
     2. Run `pgvector` cosine similarity search returning top 10 semantic candidates.
     3. Merge, deduplicate, and score using configurable weights (`budget_fit: 0.30`, `location_fit: 0.25`, `config_fit: 0.20`, `amenity_fit: 0.15`, `lifestyle_fit: 0.10`), adjustable by customer segment.
   - **TTL Cache** (`app/utils/cache.py`): Cache repeated property detail lookups in memory.
4. **Files and Components to Implement**:
   - `app/properties/__init__.py`, `app/properties/service.py`, `app/properties/schemas.py`
   - `app/ai/recommendations.py`
   - `app/utils/cache.py`
   - `scripts/generate_embeddings.py`
   - `tests/unit/test_ranking.py`, `tests/integration/test_property_search.py`
5. **Required Dependencies**:
   - `sentence-transformers` (or `fastembed` for lightweight CPU footprint on Railway)
6. **Implementation Steps**:
   1. Implement embedding generator script and incremental update hook after scraping.
   2. Implement SQL filter builder in `property_repo.py` and vector similarity query.
   3. Implement hybrid merge + configurable ranking engine in `app/ai/recommendations.py` (producing match reasons + trade-offs/unmet preferences).
   4. Add in-memory TTL cache for hot property queries.
7. **Testing Procedure**:
   - Generate embeddings for scraped properties.
   - Run integration tests querying combinations of city, budget, BHK, status, and natural-language lifestyle preferences.
   - Verify ranking order, source URL retention, and trade-off metadata.
8. **Acceptance Criteria**:
   - Natural-language queries retrieve semantically relevant Casagrand projects.
   - Structured filters accurately constrain city, budget, BHK, category, and status.
   - Hybrid search ranks top 3–5 matches with explainable scores and source URLs.
   - Embeddings are not regenerated for unchanged properties.
9. **Known Limitations**:
   - CPU-based local embedding model (`all-MiniLM-L6-v2`) is English-focused; Tanglish/Tamil queries should be normalized/translated to English search terms by the AI Orchestrator (Phase 5) before embedding.
10. **Next Phase Dependencies**:
    - Phase 5 (AI Orchestrator) consumes Phase 4's search and ranking tools.

---

## Phase 5 — AI Orchestrator

1. **Objective**: Build the central Groq-powered AI orchestrator with modular prompts, deterministic intent pre-filtering, structured tool calling, and strict anti-hallucination guardrails.
2. **Problem Being Solved**: Customer conversations require natural multilingual understanding (English, Tamil, Tanglish), dynamic tool execution, and strict factual grounding without spinning up expensive multi-agent loops.
3. **Technical Design**:
   - **Single Orchestrator** (`app/ai/orchestrator.py`): Central loop calling Groq Chat Completions API with tool definitions.
   - **Model Selection**: Benchmark currently available Groq models (`llama-3.3-70b-versatile` primary for tool calling + Tamil/Tanglish; `llama-3.1-8b-instant` fallback for simple tasks).
   - **Deterministic Pre-filter** (`app/ai/intent.py`): Handle trivial greetings, `STOP`/opt-out keywords, and sticker-only messages without LLM calls.
   - **Modular Prompt Builder** (`app/ai/prompts/`): Assemble `base_system.txt` + relevant module(s) (`greeting`, `language_detection`, `customer_qualification`, `property_discovery`, `comparison`, `objection_handling`, `site_visit`, `follow_up`, `human_handover`, `post_purchase`, `privacy_consent`, and `segment_specific/{residential,investor,nri,commercial}.txt`).
   - **Tool Executor** (`app/ai/tools/`): Implement tool schemas and handlers for property search, profile updates, shortlisting, comparison, appointments, handovers, and consent.
   - **Token & Error Logging**: Record `tokens_used` per turn; implement 3× exponential backoff retry and rate-limit handling.
4. **Files and Components to Implement**:
   - `app/ai/__init__.py`, `orchestrator.py`, `groq_client.py`, `intent.py`
   - `app/ai/prompts/*.txt` and `app/ai/prompts/segment_specific/*.txt`
   - `app/ai/tools/`: `__init__.py`, `property_tools.py`, `customer_tools.py`, `appointment_tools.py`, `lead_tools.py`, `handover_tools.py`
   - `tests/unit/test_intent.py`, `tests/unit/test_prompt_builder.py`, `tests/integration/test_orchestrator.py`
5. **Required Dependencies**:
   - `groq`
   - **Credential Check**: Request `GROQ_API_KEY` before running live orchestrator integration tests.
6. **Implementation Steps**:
   1. Implement `groq_client.py` with async calls, exponential backoff, and token usage extraction.
   2. Author modular prompt files enforcing Casagrand-only recommendations, non-fabrication of prices/availability, and transparent AI identity.
   3. Implement deterministic intent pre-filter and dynamic prompt selector.
   4. Implement tool definitions and bind them to `orchestrator.py` tool-execution loop (with max-iteration guard).
   5. Update `/health` to verify Groq API reachability.
7. **Testing Procedure**:
   - Unit test deterministic pre-filters and prompt assembly.
   - Run integration tests against Groq API with English, Tamil, and Tanglish prompts verifying tool selection, structured parameter extraction, and refusal to fabricate missing prices.
8. **Acceptance Criteria**:
   - Groq integration succeeds with verified model.
   - Intent and language (EN/Tamil/Tanglish) are detected accurately.
   - Tools execute and feed results back to the orchestrator.
   - Unsupported/missing data triggers honest fallback responses (no hallucinated prices or returns).
   - Token usage is logged per turn.
9. **Known Limitations**:
   - Appointment and handover tools initially operate against placeholder/simulated stubs until Phases 10 and 11.
10. **Next Phase Dependencies**:
    - Phases 6, 7, and 8 depend on Phase 5's orchestrator and tool loop.

---

## Phase 6 — Customer Memory

1. **Objective**: Implement persistent, isolated customer memory combining full message history, auto-updated structured profiles, compressed AI summaries, preference history, and semantic historical retrieval.
2. **Problem Being Solved**: Sending full chat history on every turn blows up token budgets, while stateless turns force returning customers to repeat requirements.
3. **Technical Design**:
   - **Context Assembly** (`app/ai/memory.py`): Assemble ~1,500 tokens per turn:
     - Structured `customer_profiles` JSON (~200 tokens)
     - Compressed `conversations.summary` (~300 tokens)
     - Last 5 messages (~500 tokens)
     - 0–3 semantically relevant past messages if returning after inactivity (~200 tokens)
     - Active `shortlists` + current `lead_stage` (~250 tokens)
   - **Preference Evolution**: When a customer changes budget or location, move old values into `previous_preferences` and update `current_preferences`.
   - **Background Summarization**: Periodically compress older messages into `conversations.summary` when message count exceeds threshold.
4. **Files and Components to Implement**:
   - `app/ai/memory.py`
   - `app/customers/__init__.py`, `app/customers/service.py`, `app/customers/schemas.py`
   - `tests/integration/test_customer_memory.py`
5. **Required Dependencies**:
   - Uses existing `asyncpg`, `groq`, and `sentence-transformers` from prior phases.
6. **Implementation Steps**:
   1. Implement `customers/service.py` for profile retrieval, creation by phone number, and preference history tracking.
   2. Implement `memory.py` context assembler with strict token-budget caps.
   3. Wire `update_customer_profile` and `get_customer_history` tools to `customers/service.py`.
   4. Add conversation summarization trigger after every N messages or session gap.
7. **Testing Procedure**:
   - Simulate multi-turn and multi-session (returning after gap) conversations for two different phone numbers.
   - Verify old preferences move to `previous_preferences`, shortlisted projects are recalled, and Customer A's memory never leaks to Customer B.
8. **Acceptance Criteria**:
   - Full conversation history and structured profiles persist across sessions.
   - Preference changes update active preferences while preserving history.
   - Returning customers receive contextualized, summary-backed responses within ~2,500 total input tokens.
   - Zero cross-customer memory leakage.
9. **Known Limitations**:
   - One WhatsApp phone number maps 1:1 to one customer record in MVP.
10. **Next Phase Dependencies**:
    - Phases 7 and 8 require customer memory and context assembly.

---

## Phase 7 — WhatsApp Integration

1. **Objective**: Integrate Meta WhatsApp Business Cloud API with webhook verification, signature validation, deduplication, 2–3s message batching, multimodal handling (voice, image, PDF), and outbound delivery — tested on an isolated dev/staging webhook without disrupting the existing production bot.
2. **Problem Being Solved**: Customers interact via WhatsApp, often sending rapid-fire multi-bubble messages, voice notes, images, or PDFs. The backend must acknowledge webhooks in <500ms and process asynchronously without losing or duplicating messages.
3. **Technical Design**:
   - **Webhook Endpoints** (`app/api/routes/webhook.py`):
     - `GET /webhook`: Hub challenge verification using `WHATSAPP_VERIFY_TOKEN`.
     - `POST /webhook`: Verify `X-Hub-Signature-256` (`META_APP_SECRET`), parse payload, check `wa_message_id` uniqueness, persist raw message, enqueue, and return `200 OK` immediately.
   - **Message Batching** (`app/whatsapp/message_handler.py`): Per-customer `asyncio.Lock` + 2–3s debounce window to merge rapid consecutive messages into one orchestrator call.
   - **Media Handling** (`app/whatsapp/media_handler.py`):
     - Voice notes → download via Meta Media API → transcribe via Groq Whisper (`whisper-large-v3` / `whisper-large-v3-turbo`).
     - PDFs → download → extract text locally via PyMuPDF (avoiding repeated processing via `uploaded_files` check).
     - Images → download → store metadata → invoke vision selectively only when relevant.
   - **Outbound Client** (`app/whatsapp/client.py`): Send text, media (with customer confirmation first), and template messages with 3× retry.
4. **Files and Components to Implement**:
   - `app/api/routes/webhook.py`
   - `app/whatsapp/__init__.py`, `webhook.py`, `client.py`, `message_handler.py`, `media_handler.py`, `templates.py`
   - `docs/api-setup.md`
   - `tests/unit/test_message_handler.py`, `tests/integration/test_webhook_pipeline.py`
5. **Required Dependencies**:
   - `httpx` (async Meta Graph API calls)
   - **Credential Check**: Request `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `META_APP_SECRET` (for isolated test setup / ngrok tunnel; **do not alter existing production webhook**).
6. **Implementation Steps**:
   1. Implement webhook `GET`/`POST` routes with HMAC-SHA256 verification and `wa_message_id` deduplication.
   2. Implement per-customer message batcher and async worker dispatch.
   3. Implement Meta Graph API client for outbound text/media/template messages.
   4. Implement voice transcription (Groq Whisper), local PDF extraction, and selective image handling.
   5. Test locally via `ngrok` against Meta test webhook.
7. **Testing Procedure**:
   - Send simulated Meta webhook payloads (duplicate IDs, rapid-fire 3-message bursts, malformed JSON) to `/webhook`.
   - Send real WhatsApp test messages (text, voice note, PDF, image) via test setup and verify DB persistence and delivered replies.
8. **Acceptance Criteria**:
   - Webhook responds `<500ms` with `200 OK`; duplicate `wa_message_id`s are ignored.
   - Rapid-fire messages are batched into a single LLM turn.
   - Voice notes transcribe and PDFs extract locally.
   - Outbound replies deliver reliably; existing production bot remains untouched.
9. **Known Limitations**:
   - Proactive messages outside the 24-hour customer service window require pre-approved Meta message templates.
10. **Next Phase Dependencies**:
    - Phases 9, 10, 11, and 12 depend on the WhatsApp messaging pipeline.

---

## Phase 8 — Lead Qualification and Customer Journey

1. **Objective**: Implement segment-specific qualification logic (Residential, Investor, NRI, Commercial), configurable lead scoring, the 10-stage lead lifecycle, shortlisting, property comparison, objection handling, and booking-interest registration.
2. **Problem Being Solved**: Treating all buyers identically leads to poor recommendations and missed qualification signals; sales teams also need explainable lead stages without premature human handover.
3. **Technical Design**:
   - **Configurable Scoring** (`app/ai/qualification.py`): Weighted rules (`budget_clarity: 20`, `location_preference: 20`, `config_preference: 15`, `timeline_clarity: 15`, `engagement_level: 15`, `visit_readiness: 15`; default threshold `60/100` stored in config).
   - **10-Stage Lifecycle** (`app/leads/service.py`): `New` → `Exploring` → `Interested` → `Qualified` → `Shortlisted` → `Site Visit Booked` → `Site Visit Completed` → `Negotiation` → `Converted` / `Lost`, logging every transition in `lead_stages`.
   - **Segment Logic**: Enforce investor guardrail (never guarantee ROI/appreciation), NRI time-zone awareness + legal escalation, and commercial qualification fields.
   - **Shortlist & Comparison**: Multi-project shortlisting, structured side-by-side comparison explaining trade-offs without deciding for the buyer, and booking-interest capture.
4. **Files and Components to Implement**:
   - `app/ai/qualification.py`
   - `app/leads/__init__.py`, `app/leads/service.py`, `app/leads/schemas.py`
   - `tests/unit/test_qualification.py`, `tests/integration/test_lead_journey.py`
5. **Required Dependencies**:
   - No new external dependencies.
6. **Implementation Steps**:
   1. Implement configurable qualification rules and scoring calculator.
   2. Implement `leads/service.py` state-machine transitions and audit logging.
   3. Wire shortlist, comparison, objection-handling, and booking-interest tools to DB repositories.
   4. Verify qualified leads do **not** automatically trigger human handover.
7. **Testing Procedure**:
   - Unit test scoring thresholds and state transitions.
   - Integration test all 5 customer segments (home buyer, family, investor, NRI, commercial), objection handling, shortlisting, and project comparisons.
8. **Acceptance Criteria**:
   - Lead stages transition accurately and are explainable via `lead_stages` audit records.
   - Shortlists, comparisons, and booking-interest records persist in PostgreSQL.
   - Segment-specific rules (e.g., no ROI guarantees for investors) are enforced.
9. **Known Limitations**:
   - Booking interest is recorded for future sales follow-up; no payment processing is included.
10. **Next Phase Dependencies**:
    - Phases 9, 10, and 11 depend on lead stages and qualification state.

---

## Phase 9 — Follow-up Engine

1. **Objective**: Build the automated, consent-aware, rule-driven follow-up scheduler with AI-personalized messaging, inactivity detection, and WhatsApp 24-hour window template compliance.
2. **Problem Being Solved**: Leads drop off between discovery, shortlisting, and site visits; manual follow-ups don't scale, while unthrottled automation risks spamming or violating WhatsApp policies.
3. **Technical Design**:
   - **Rule Engine** (`app/followups/rules.py`): Configurable delays per lead stage (48h Exploring, 72h Interested with empty shortlist, 5d Qualified without visit, timeline-based for long-term buyers, 30d+ reactivation).
   - **Guardrails**:
     - Check `consent_records` before scheduling or sending; immediately cancel pending follow-ups on opt-out.
     - Enforce max **2 proactive messages per week** per customer.
     - Respect NRI customer `timezone` for send windows.
     - Use approved WhatsApp templates when >24h since `customers.last_contact_at`.
   - **Background Worker** (`app/workers/followup_worker.py`): Poll `follow_ups WHERE status = 'pending' AND scheduled_at <= NOW()` and dispatch safely.
4. **Files and Components to Implement**:
   - `app/followups/__init__.py`, `service.py`, `rules.py`, `schemas.py`
   - `app/workers/followup_worker.py`
   - `tests/unit/test_followup_rules.py`, `tests/integration/test_followup_worker.py`
5. **Required Dependencies**:
   - `apscheduler` (or `asyncio` background loop integrated in FastAPI lifespan / worker process)
6. **Implementation Steps**:
   1. Implement follow-up rule definitions and scheduling service.
   2. Implement opt-out hook that immediately halts proactive follow-ups while keeping inbound replies functional.
   3. Implement `followup_worker.py` with duplicate-send prevention and 24-hour window template selection.
7. **Testing Procedure**:
   - Test follow-up creation across lead stages, weekly cap enforcement, opt-out exclusion, and template selection outside the 24h window.
8. **Acceptance Criteria**:
   - Follow-ups schedule and dispatch per configurable rules.
   - Opted-out customers never receive proactive messages.
   - Duplicate follow-ups are prevented; NRI time zones and 24h WhatsApp rules are respected.
9. **Known Limitations**:
   - Requires pre-approved Meta WhatsApp templates in Meta Business Manager for >24h outbound messages.
10. **Next Phase Dependencies**:
    - Phase 13 (End-to-End Testing) tests full follow-up and reactivation journeys.

---

## Phase 10 — Site-Visit Management

1. **Objective**: Implement the complete simulated site-visit workflow: availability checks, slot booking, simulated field-agent assignment, confirmation, 24-hour reminder, rescheduling, cancellation, and post-visit feedback collection.
2. **Problem Being Solved**: Coordinating property site visits is the primary conversion milestone in real estate sales and requires conflict-free scheduling, reminders, and post-visit follow-through.
3. **Technical Design**:
   - **Simulated Inventory & Agents**: Seed simulated `field_agents` (`is_simulated = true`) with location coverage, expertise, and workload (`scripts/seed_field_agents.py`).
   - **Booking Service** (`app/appointments/service.py`):
     - Check slot availability (prevent double-booking same slot/agent).
     - Suggest alternative slots if requested time is unavailable.
     - Assign best-fit simulated agent by location, availability, workload, and expertise.
     - Clearly disclose that MVP appointments/agents are simulated (never claim real operational booking).
     - Schedule one reminder 24 hours prior via `app/workers/reminder_worker.py`.
     - Support rescheduling, cancellation, and post-visit feedback (`feedback`, `feedback_rating`).
4. **Files and Components to Implement**:
   - `app/appointments/__init__.py`, `service.py`, `schemas.py`
   - `app/workers/reminder_worker.py`
   - `scripts/seed_field_agents.py`
   - `tests/integration/test_appointments.py`
5. **Required Dependencies**:
   - No new external dependencies.
6. **Implementation Steps**:
   1. Create seed script for simulated field agents across operating cities.
   2. Implement availability checker, conflict prevention, and agent assignment algorithm.
   3. Implement booking, rescheduling, cancellation, and post-visit feedback handlers.
   4. Implement `reminder_worker.py` for T-24h reminders (setting `reminder_sent_at` to prevent duplicates).
7. **Testing Procedure**:
   - Book, conflict-test, reschedule, and cancel appointments; verify reminder scheduling and post-visit feedback persistence.
8. **Acceptance Criteria**:
   - Conflicting slots are blocked and alternatives suggested.
   - Simulated field agents are assigned and clearly marked `is_simulated = true`.
   - Exactly one 24-hour reminder is scheduled per confirmed visit.
   - Rescheduling, cancellation, and post-visit feedback update DB and lead stage cleanly.
9. **Known Limitations**:
   - Uses simulated slots and simulated field agents (no live CRM/calendar integration in MVP).
10. **Next Phase Dependencies**:
    - Phase 11 (Human Handover) links site-visit coordination with handover records; Phase 13 tests end-to-end visit journeys.

---

## Phase 11 — Human Handover and Exceptions

1. **Objective**: Implement human handover triggers, simulated executive/agent assignment, callback request logging, context summary generation, complaint escalation, and basic verified post-purchase support.
2. **Problem Being Solved**: Complex negotiations, discounts, legal/NRI documentation, complaints, and explicit human requests cannot be autonomously finalized by AI and require seamless, honest escalation with preserved context.
3. **Technical Design**:
   - **Handover Triggers** (`app/handover/service.py`): Explicit user request, site-visit field-agent coordination, unresolved/serious complaint, discount/negotiation request, NRI legal/financial questions, or low-confidence resolution.
   - **Context Snapshot**: Persist `context_summary` and `customer_snapshot` JSONB in `handover_requests` (`is_simulated = true` in MVP).
   - **Honesty Guardrail**: Inform customer their request/callback is logged for a sales representative; never claim an actual human has joined the live chat.
   - **Post-Purchase Support**: Answer general documentation/milestone queries from verified data; escalate account-specific/payment matters.
4. **Files and Components to Implement**:
   - `app/handover/__init__.py`, `service.py`, `schemas.py`
   - `tests/integration/test_handover.py`
5. **Required Dependencies**:
   - No new external dependencies.
6. **Implementation Steps**:
   1. Implement `handover/service.py` to generate AI context summaries and persist `handover_requests`.
   2. Wire `request_human_handover` tool and complaint/negotiation prompt rules.
   3. Implement post-purchase enquiry handling and account-specific escalation.
7. **Testing Procedure**:
   - Trigger each handover condition (explicit request, discount demand, complaint, legal question) and verify `handover_requests` rows and honest customer responses.
8. **Acceptance Criteria**:
   - All handover triggers record structured context summaries in PostgreSQL.
   - Customer receives an honest acknowledgment without impersonating a live human.
   - Post-purchase account-specific requests escalate cleanly.
9. **Known Limitations**:
   - No executive/CRM dashboard in MVP; handovers are stored in PostgreSQL for future consumption.
10. **Next Phase Dependencies**:
    - Phase 13 (End-to-End Testing) verifies escalation and post-purchase flows.

---

## Phase 12 — Security and Reliability

1. **Objective**: Harden authentication, authorization, input validation, rate limiting, pending-message recovery, audit logging, data retention, and customer deletion workflows.
2. **Problem Being Solved**: Production WhatsApp bots face webhook spoofing, API rate limits, transient outages, concurrent customer bursts, and privacy compliance requirements.
3. **Technical Design**:
   - **Admin Auth** (`app/core/security.py`, `app/api/routes/admin.py`): Protect `/admin/*` endpoints with API key header verification.
   - **Rate Limiting**: Per-IP and per-customer throttling to prevent abuse.
   - **Failure Recovery**: Background recovery loop for `messages` stuck in `pending_retry` (e.g., during Groq/DB transient outages) + in-memory fallback buffer (up to 100 messages) if DB is briefly unreachable.
   - **Privacy & Compliance**: Implement privacy notice on first contact, consent withdrawal workflow, configurable data retention TTL, and cascade customer deletion script/endpoint.
   - **Audit Logging**: Log consent changes, handovers, admin actions, and deletions.
4. **Files and Components to Implement**:
   - `app/core/security.py`
   - `app/api/routes/admin.py`
   - `app/workers/recovery_worker.py`
   - `scripts/delete_customer_data.py`
   - `tests/integration/test_security_reliability.py`
5. **Required Dependencies**:
   - No new heavy dependencies (use FastAPI middleware / lightweight in-memory token-bucket rate limiter).
6. **Implementation Steps**:
   1. Implement admin API key auth and rate-limiting middleware.
   2. Implement `recovery_worker.py` to retry `pending_retry` messages after transient Groq/WhatsApp failures.
   3. Implement customer data deletion and retention cleanup workflows.
   4. Verify no secrets or PII leak into logs.
7. **Testing Procedure**:
   - Test invalid webhook signatures, unauthorized `/admin/*` calls, simulated Groq downtime + recovery, duplicate webhooks, and customer cascade deletion.
8. **Acceptance Criteria**:
   - Unauthorized admin requests return `401/403`; invalid webhook signatures are rejected.
   - Transient API failures queue and recover messages without silent loss.
   - Customer data deletion removes all associated records cleanly.
   - Concurrent customer requests remain isolated.
9. **Known Limitations**:
   - In-memory rate limiter/buffer is single-instance (sufficient for MVP Railway deployment with 5–10+ concurrent users).
10. **Next Phase Dependencies**:
    - Phase 13 (End-to-End Testing) validates all security and reliability scenarios.

---

## Phase 13 — End-to-End Testing

1. **Objective**: Validate the complete ecosystem end-to-end across all customer personas, multimodal inputs, edge cases, and failure scenarios.
2. **Problem Being Solved**: Unit and module integration tests do not guarantee that multi-turn, multi-week customer journeys work cohesively under realistic concurrency and failure conditions.
3. **Technical Design**:
   - Automate end-to-end scenario suites in `tests/end_to_end/` covering all 22 scenarios listed in Problem Statement §8 (Phase 13):
     - Personas: Residential, Family, Investor, NRI, Commercial, Undecided, Long-term buyer.
     - Journey mutations: Budget change, location change, multi-project comparison, site-visit booking/reschedule/cancel, opt-out, human handover, returning after months.
     - Multimodal: Voice notes, images, PDFs.
     - Resilience: API downtime, Groq rate limits, duplicate webhooks, 5–10 simultaneous customers.
4. **Files and Components to Implement**:
   - `tests/end_to_end/test_personas.py`
   - `tests/end_to_end/test_journey_mutations.py`
   - `tests/end_to_end/test_multimodal_and_resilience.py`
   - `tests/end_to_end/test_concurrency.py`
   - `docs/testing.md`
5. **Required Dependencies**:
   - `pytest`, `pytest-asyncio`, `httpx`
6. **Implementation Steps**:
   1. Build E2E test harness simulating full multi-turn conversations through the FastAPI app + Supabase.
   2. Execute all persona, mutation, multimodal, and resilience suites.
   3. Run concurrency test with 10 simultaneous simulated customers and verify zero context mixing.
   4. Fix any discovered bugs and re-run until 100% pass.
   5. Document test coverage and results in `docs/testing.md`.
7. **Testing Procedure**:
   - Run `pytest tests/` (unit + integration + end_to-end).
8. **Acceptance Criteria**:
   - All critical workflows pass end-to-end.
   - Zero cross-customer context mixing under 5–10 simultaneous customers.
   - All recommendations ground in stored Casagrand project data.
   - Simulated data is clearly identified; zero unhandled errors remain.
9. **Known Limitations**:
   - Live Meta delivery is verified in staging; full production switch waits for Phase 14 approval.
10. **Next Phase Dependencies**:
    - Phase 14 (Deployment) cannot proceed until Phase 13 passes.

---

## Phase 14 — Deployment

1. **Objective**: Deploy the FastAPI backend and background workers to Railway, connect to production Supabase PostgreSQL, validate the live webhook URL, and—only with explicit user approval—cut over the production WhatsApp webhook.
2. **Problem Being Solved**: Local `ngrok` setups cannot run reliably 24/7; production requires managed HTTPS, persistent background workers, health monitoring, and a zero-downtime webhook cutover plan.
3. **Technical Design**:
   - **Railway Configuration**: `Procfile` / `Dockerfile` running `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (with in-process lifespan workers or dedicated worker process within the ₹0–500/month budget).
   - **Environment Variables**: Configure all secrets in Railway dashboard (never committed to GitHub).
   - **Pre-Cutover Validation**: Verify `/health`, run scraper on production DB, verify `GET /webhook` challenge and test `POST /webhook` on Railway URL before touching the existing bot.
   - **Controlled Cutover**: Present validation report and request **explicit user approval** before updating the production Meta WhatsApp webhook URL.
4. **Files and Components to Implement**:
   - `Procfile`, `runtime.txt` (or `Dockerfile`)
   - `docs/deployment.md`
5. **Required Dependencies**:
   - Railway account/CLI (optional) and production environment variables.
   - **Approval Gate**: Explicit user approval required before switching the existing production WhatsApp webhook.
6. **Implementation Steps**:
   1. Add `Procfile` and `runtime.txt`; verify Railway build/start command locally.
   2. Deploy to Railway and configure Supabase + Groq + WhatsApp env vars.
   3. Run production DB migrations and initial property scrape.
   4. Verify `/health` and test webhook on the Railway HTTPS URL.
   5. Request explicit user approval, then switch the Meta WhatsApp webhook URL.
7. **Testing Procedure**:
   - Verify Railway `/health` returns `200 OK` with DB and Groq `healthy`.
   - Send live WhatsApp messages to the production number and verify end-to-end responses and DB persistence.
8. **Acceptance Criteria**:
   - Backend is live on Railway within budget (~₹420/mo).
   - Health checks pass; background workers run reliably.
   - Production WhatsApp webhook is switched only after explicit approval and verified live.
9. **Known Limitations**:
   - Railway Hobby plan memory/CPU limits apply; monitor usage for local embedding model footprint (consider `fastembed` / ONNX if RAM is tight).
10. **Next Phase Dependencies**:
    - Phase 15 (Final Delivery and Documentation) completes the project.

---

## Phase 15 — Final Delivery and Documentation

1. **Objective**: Finalize all technical documentation, verify the complete repository state, and conduct the live WhatsApp demonstration covering the full customer journey.
2. **Problem Being Solved**: Ensures the project is maintainable, reproducible, honest about simulated vs. verified boundaries, and ready to demonstrate to Casagrand stakeholders.
3. **Technical Design**:
   - Audit and finalize all required documentation: `README.md`, `docs/architecture.md`, `docs/database-schema.md`, `docs/api-setup.md`, `docs/deployment.md`, `docs/testing.md`, `docs/development-roadmap.md`, `docs/Implementation-plan.md`, `.env.example`, and `development_checklist.md`.
   - Run a final live WhatsApp demonstration script covering discovery, EN/Tamil/Tanglish, shortlisting, comparison, objection handling, site-visit booking (clearly marked simulated), and handover logging.
4. **Files and Components to Implement**:
   - Finalize `README.md`, `docs/development-roadmap.md`, `development_checklist.md`, and known-limitations summary.
5. **Required Dependencies**:
   - Deployed Phase 14 environment.
6. **Implementation Steps**:
   1. Audit repository to confirm zero committed secrets, clean structure, and up-to-date docs.
   2. Verify all 30 Final Acceptance Criteria from Problem Statement §12.
   3. Execute live WhatsApp demonstration walkthrough.
7. **Testing Procedure**:
   - Walk through all 30 Final Acceptance Criteria on the live deployed WhatsApp number.
8. **Acceptance Criteria**:
   - All 30 Final Acceptance Criteria from Problem Statement §12 are demonstrated and verified.
   - All documentation is complete, accurate, and matches the deployed codebase.
9. **Known Limitations**:
   - Unit-level real-time inventory, live CRM integration, payment processing, and executive dashboard are intentionally excluded from the MVP and documented for Phase 2+ roadmap.
10. **Next Phase Dependencies**:
    - None — MVP delivery complete.
