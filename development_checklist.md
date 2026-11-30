# Casagrand AI Sales Ecosystem — Development Checklist

This checklist tracks development progress phase-by-phase across context resets.

---

## Phase Checklist

### Phase 1 — Project Foundation
- [x] Repository structure initialized
- [x] Python virtual environment configured
- [x] Dependencies pinned in `requirements.txt`
- [x] `.env.example` and `.gitignore` created (no secrets tracked)
- [x] Pydantic Settings configuration (`app/config.py`)
- [x] Structured JSON logger with secret redaction (`app/core/logging.py`)
- [x] Exception hierarchy and error handlers (`app/core/exceptions.py`)
- [x] Health check endpoint (`GET /health`)
- [x] App factory and lifespan management (`app/main.py`)
- [x] Automated unit tests (`tests/unit/`) passing
- [x] Setup and run documentation in `README.md`

### Phase 2 — Database Architecture
- [x] Database connection pool (`app/database/connection.py`) with SSL support
- [x] SQL migration files (`app/database/migrations/001-003`) for 16 tables + pgvector + HNSW indexes
- [x] Database migration runner (`app/database/migrator.py`)
- [x] Pydantic DB models (`app/database/models.py`)
- [x] Async repository layer with strict customer isolation (`app/database/repositories/`)
- [x] Schema documentation in `docs/database-schema.md`
- [x] Unit tests for DB models and schema constraints passing
- [x] Live connection to Supabase PostgreSQL verified (all 17 tables created)

### Phase 3 — Property Data Collection
- [x] Discovery crawler for Casagrand project URLs (`scraper/discover.py`) across operating cities
- [x] Static HTML scraper (`scraper/scrape.py`) with source context preservation
- [x] Brochure PDF text extractor (`scraper/extract_pdf.py`) using PyMuPDF
- [x] Normalizer (`scraper/normalize.py`) ensuring non-fabrication of prices and dates
- [x] Deduplicator (`scraper/deduplicate.py`) with composite key hashing and record merging
- [x] Weekly scraping scheduler (`scraper/scheduler.py`) via APScheduler
- [x] CLI pipeline orchestrator (`scripts/run_scraper.py`)
- [x] Real Casagrand properties scraped and stored live in Supabase PostgreSQL
- [x] Automated test suite verifying normalization, pricing safeguards, and deduplication (15/15 tests passing)

### Phase 4 — Property Knowledge and Retrieval
- [x] Local zero-cost embedding pipeline using FastEmbed ONNX (`sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions)
- [x] Rich property embedding text builder (`app/ai/embeddings.py`)
- [x] Incremental property embedding generator script (`scripts/generate_embeddings.py`)
- [x] Live pgvector embeddings generated and stored in Supabase (`property_embeddings` table)
- [x] Structured SQL filtering (city, budget, BHK, category, status) in `app/properties/service.py`
- [x] pgvector cosine similarity search integration verified live against Supabase
- [x] Multi-factor ranking engine with configurable segment weights (`app/ai/recommendations.py`)
- [x] In-memory thread-safe TTL cache (`app/utils/cache.py`) for property lookups and queries
- [x] Unit and integration tests for embeddings, caching, and ranking passing (15/15 test suite)

### Phase 5 — AI Orchestrator
- [x] Groq client wrapper (`app/ai/groq_client.py`) with exponential backoff & token tracking
- [x] Deterministic intent pre-filter (`app/ai/intent.py`) for zero-token greetings, opt-out, and help
- [x] Modular prompt architecture (`app/ai/prompts/` and `app/ai/prompt_builder.py`)
- [x] Tool definitions (`app/ai/tools/definitions.py`) matching OpenAI/Groq tool format
- [x] Tool executor loop (`app/ai/tools/executor.py`) wired to PropertyService and customer profile updates
- [x] Central AI Orchestrator (`app/ai/orchestrator.py`) with multi-turn loop and anti-hallucination guardrails
- [x] Unit test suite for orchestrator, prompts, and tools (21/21 full test suite passing)
- [x] Live Groq API integration test verified (`openai/gpt-oss-120b` with tool-calling and Tamil/Tanglish fluency)

### Phase 6 — Customer Memory
- [x] Structured customer profile management (`app/customers/service.py`)
- [x] Compact context assembler (~2,500 token budget) (`app/ai/memory.py`)
- [x] Preference evolution tracking (active vs previous in `previous_preferences`)
- [x] Long-term conversation summarization (`app/ai/summarizer.py`)
- [x] Full customer memory & isolation integration tests passing (26/26 full test suite)

### Phase 7 — WhatsApp Integration
- [x] Webhook verification challenge (`GET /webhook`) with hub.challenge verification
- [x] Webhook signature verification (`POST /webhook`) via HMAC-SHA256 (`app/core/security.py`)
- [x] Idempotent deduplication (`wa_message_id`) with in-memory LRU tracking and DB isolation
- [x] 2–3s debounce message batching with per-customer lock (`app/whatsapp/message_handler.py`)
- [x] Voice note transcription (Groq Whisper) & PyMuPDF PDF extraction (`app/whatsapp/media_handler.py`)
- [x] Outbound message delivery (`app/whatsapp/client.py`) with 3x retry and simulated fallback
- [x] Full WhatsApp webhook test suite passing (37/37 tests across application)
- [x] Developer setup documentation created (`docs/api-setup.md`)

### Phase 8 — Lead Qualification & Customer Journey
- [x] Segment-specific qualification (`app/ai/qualification.py`) with strict investor ROI guardrails
- [x] 10-stage lead lifecycle state machine (`app/leads/service.py`) with atomic audit history in `lead_stages`
- [x] Shortlisting, side-by-side comparison (`compare_properties`), and objection handling
- [x] Booking interest registration (`register_booking_interest`) transitioning leads to Negotiation

### Phase 9 — Follow-up Engine
- [x] Configurable follow-up rule engine (`app/followups/rules.py`) with stage-based delays
- [x] Opt-out compliance (`handle_opt_out`), consent revocation, and weekly limits (max 2/wk)
- [x] NRI timezone-aware send windows (10:00 AM – 7:00 PM local time roll-forward)
- [x] Background dispatcher (`app/workers/followup_worker.py`) with Meta WhatsApp 24h template compliance
- [x] Full Phase 8 & 9 test suite passing (47/47 tests across application)

### Phase 10 — Site-Visit Management
- [x] Simulated field agent seeding and assignment
- [x] Slot availability and conflict prevention
- [x] Booking, rescheduling, and cancellation workflow
- [x] 24-hour reminder worker and post-visit feedback

### Phase 11 — Human Handover and Exceptions
- [x] Handover trigger rules and context summary generation
- [x] Simulated sales executive assignment & callback logging
- [x] Complaint and negotiation escalation
- [x] Post-purchase support routing

### Phase 12 — Security and Reliability
- [x] Admin API key authentication
- [x] Rate limiting middleware
- [x] Background message recovery worker
- [x] Customer data retention and cascade deletion script

### Phase 13 — End-to-End Testing
- [x] Full persona test suite (`tests/end_to_end/test_personas.py`)
- [x] Journey mutations and lifecycle (`tests/end_to_end/test_journey_mutations.py`)
- [x] Resilience & batching (`tests/end_to_end/test_multimodal_and_resilience.py`)
- [x] Multi-tenant concurrency test (`tests/end_to_end/test_concurrency.py`)
- [x] Comprehensive testing guide (`docs/testing.md`)

### Phase 14 — Deployment
- [x] Railway Procfile, runtime.txt, Dockerfile & railway.json configuration
- [x] Production Supabase migration & initial scrape verified (25 live properties)
- [x] Webhook URL validation & pre-cutover testing protocol documented (`docs/deployment.md`)
- [ ] Explicit user approval obtained before production webhook switch

### Phase 15 — Final Delivery and Documentation
- [x] Verify all 30 Acceptance Criteria from master problem statement
- [x] Comprehensive documentation review (architecture, schema, api, deployment, testing, roadmap)
- [x] Live WhatsApp demonstration walkthrough script ready
- [x] Production deployment artifacts and container configuration verified
