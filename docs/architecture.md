# Casagrand AI Sales Ecosystem — Detailed System Architecture

> [!NOTE]
> This document is the living technical blueprint for the Casagrand AI Sales Ecosystem. It maps every requirement from the [Problem Statement](file:///c:/Users/jagad/OneDrive/Desktop/Casagrand-Sale-Agnt/docs/Problem_Statement.txt) to concrete components, data flows, schemas, and deployment topology.

---

## 1. High-Level System Overview

```mermaid
flowchart LR
    subgraph Customer
        WA["WhatsApp User"]
    end

    subgraph Meta["Meta Cloud"]
        WAPI["WhatsApp Business Cloud API"]
    end

    subgraph Railway["Railway (Backend)"]
        FW["FastAPI Webhook Handler"]
        MQ["Message Queue (In-Memory + DB)"]
        BATCH["Message Batcher"]
        ORCH["AI Orchestrator"]
        TOOLS["Tool Executor"]
        FOLLOW["Follow-up Scheduler"]
        SCRAPE["Scraping Worker"]
    end

    subgraph Groq["Groq Cloud"]
        LLM["LLM (llama-3.3-70b-versatile)"]
    end

    subgraph Supabase["Supabase"]
        PG["PostgreSQL + pgvector"]
    end

    WA -->|message| WAPI
    WAPI -->|webhook POST| FW
    FW --> MQ --> BATCH --> ORCH
    ORCH -->|tool calls| TOOLS
    ORCH -->|LLM request| LLM
    TOOLS -->|SQL + vector| PG
    ORCH -->|reply| WAPI
    WAPI -->|reply| WA
    FOLLOW -->|template msg| WAPI
    SCRAPE -->|property data| PG
```

### Core Design Principles

| Principle | Implementation |
|---|---|
| **Single AI Orchestrator** | One central LLM call per customer turn, with modular system prompts and tool-calling — no independent sub-agents |
| **Cost-First** | Deterministic Python where possible; SQL before vectors; compact context; message batching; ₹0–500/month target |
| **Reliability-First** | Webhook ACK → async processing; DB-backed message queue; idempotent handlers; retry with exponential backoff |
| **Privacy by Design** | Customer data isolation via phone-number scoping; encryption in transit; no cross-customer leakage; consent tracking |
| **Honest AI** | Never fabricate prices/availability; clearly label simulated data; never impersonate a human |

---

## 2. Component Architecture

### 2.1 Request Lifecycle — Detailed Flow

```mermaid
sequenceDiagram
    participant C as Customer (WhatsApp)
    participant M as Meta Cloud API
    participant W as FastAPI Webhook
    participant Q as Message Queue
    participant B as Batcher
    participant O as AI Orchestrator
    participant T as Tool Executor
    participant G as Groq LLM
    participant DB as Supabase PostgreSQL

    C->>M: Send message
    M->>W: POST /webhook (JSON payload)
    W->>W: Verify signature & deduplicate
    W-->>M: 200 OK (immediate)
    W->>DB: Persist raw message
    W->>Q: Enqueue message_id

    Note over B: Waits 2-3s for rapid-fire messages
    Q->>B: Dequeue message(s)
    B->>DB: Load customer profile + recent context
    B->>O: Send batched messages + context

    O->>G: LLM request (system prompt + tools + context)
    G-->>O: Response with tool_calls / text

    loop Tool Execution
        O->>T: Execute tool (e.g., search_properties)
        T->>DB: Query / mutate
        DB-->>T: Results
        T-->>O: Tool result
        O->>G: Continue with tool results
        G-->>O: Next response
    end

    O->>DB: Update customer profile, lead stage, shortlist
    O->>M: Send reply message(s)
    M->>C: Deliver reply
    O->>DB: Log outbound message + token usage
```

### 2.2 Module Breakdown

```mermaid
flowchart TD
    subgraph app["app/"]
        main["main.py<br/>FastAPI entrypoint"]
        config["config.py<br/>Pydantic Settings"]

        subgraph api["api/"]
            routes["routes/<br/>health, webhook, admin"]
            deps["dependencies.py"]
        end

        subgraph core["core/"]
            security["security.py<br/>HMAC verification, auth"]
            logging_mod["logging.py<br/>Structured logging"]
            exceptions["exceptions.py<br/>Custom error hierarchy"]
        end

        subgraph whatsapp["whatsapp/"]
            webhook["webhook.py<br/>Payload parsing"]
            client["client.py<br/>Send text/media/template"]
            msg_handler["message_handler.py<br/>Dedup, batch, dispatch"]
            media_handler["media_handler.py<br/>Download, process media"]
        end

        subgraph ai["ai/"]
            orchestrator["orchestrator.py<br/>Central LLM orchestration"]
            prompts["prompts/<br/>Modular system instructions"]
            intent["intent.py<br/>Deterministic intent pre-filter"]
            qualification["qualification.py<br/>Lead scoring rules"]
            memory["memory.py<br/>Context assembly"]
            recommendations["recommendations.py<br/>Ranking engine"]
            tools_dir["tools/<br/>Tool definitions for LLM"]
        end

        subgraph domain["Domain Modules"]
            customers["customers/<br/>Profile CRUD"]
            properties["properties/<br/>Property service"]
            leads["leads/<br/>Lead lifecycle"]
            followups["followups/<br/>Follow-up engine"]
            appointments["appointments/<br/>Site-visit mgmt"]
            handover["handover/<br/>Escalation service"]
        end

        subgraph database["database/"]
            connection["connection.py<br/>asyncpg pool"]
            models["models.py<br/>Pydantic DB models"]
            repos["repositories/<br/>Per-table CRUD"]
            migrations["migrations/<br/>SQL migration files"]
        end

        workers["workers/<br/>Background tasks"]
        utils["utils/<br/>Shared helpers"]
    end

    subgraph scraper["scraper/"]
        discover["discover.py"]
        scrape["scrape.py"]
        extract_pdf["extract_pdf.py"]
        normalize["normalize.py"]
        deduplicate["deduplicate.py"]
        scheduler["scheduler.py"]
    end
```

---

## 3. Technology Stack — Detailed Choices

| Layer | Technology | Rationale |
|---|---|---|
| **Language** | Python 3.11+ | FastAPI compatibility, rich ML/scraping ecosystem |
| **Web Framework** | FastAPI + Uvicorn | Async-native, Pydantic validation, OpenAPI docs |
| **LLM Provider** | Groq API | Low latency, free tier, tool-calling support |
| **LLM Model** | `llama-3.3-70b-versatile` (primary) | Best reasoning + multilingual (EN/Tamil/Tanglish) + tool calling on Groq; fallback to `llama-3.1-8b-instant` for simple intents |
| **Database** | Supabase PostgreSQL | Managed Postgres, free tier, pgvector extension |
| **Vector Search** | pgvector (HNSW index) | No separate vector DB needed; lives in same Postgres |
| **Embeddings** | Groq `llama-3.3-70b-versatile` → embedding extraction OR a lightweight local model (e.g., `sentence-transformers/all-MiniLM-L6-v2` via Python) | Cost: local embeddings are free; Groq embeddings if quality demands it |
| **Scraping** | BeautifulSoup4, Playwright, PyMuPDF/pdfplumber | Static HTML, JS-rendered pages, PDF extraction |
| **Background Tasks** | `asyncio` tasks + APScheduler | Follow-ups, reminders, weekly scraping — no extra infra |
| **Deployment** | Railway | Simple Docker/Procfile deploy, free tier available |
| **Secret Management** | Environment variables via `.env` (local) / Railway dashboard (prod) | No secrets in code or git |

> [!IMPORTANT]
> The model selection (`llama-3.3-70b-versatile`) must be validated against Groq's current model catalog at development time. If unavailable, select the best available model with tool-calling + multilingual support and document the rationale.

---

## 4. Database Architecture

### 4.1 Entity-Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ CONVERSATIONS : has
    CUSTOMERS ||--o| CUSTOMER_PROFILES : has
    CUSTOMERS ||--o{ CONSENT_RECORDS : tracks
    CONVERSATIONS ||--o{ MESSAGES : contains
    CUSTOMERS ||--o{ SHORTLISTS : maintains
    SHORTLISTS }o--|| PROPERTIES : references
    CUSTOMERS ||--o{ LEAD_STAGES : progresses
    CUSTOMERS ||--o{ FOLLOW_UPS : receives
    CUSTOMERS ||--o{ APPOINTMENTS : books
    APPOINTMENTS }o--|| FIELD_AGENTS : assigned_to
    APPOINTMENTS }o--|| PROPERTIES : for_property
    CUSTOMERS ||--o{ HANDOVER_REQUESTS : triggers
    PROPERTIES ||--o{ PROPERTY_AMENITIES : has
    PROPERTIES ||--o{ PROPERTY_MEDIA : has
    PROPERTIES ||--o{ PROPERTY_SOURCES : tracked_from
    PROPERTIES ||--o{ PROPERTY_EMBEDDINGS : has
    CUSTOMERS ||--o{ UPLOADED_FILES : sends

    CUSTOMERS {
        uuid id PK
        varchar phone_number UK
        varchar name
        varchar preferred_language
        varchar customer_segment
        timestamp first_contact_at
        timestamp last_contact_at
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    CUSTOMER_PROFILES {
        uuid id PK
        uuid customer_id FK
        jsonb budget
        jsonb preferred_locations
        jsonb property_config
        varchar property_purpose
        jsonb lifestyle_requirements
        jsonb workplace_preferences
        varchar buying_timeline
        jsonb current_preferences
        jsonb previous_preferences
        jsonb objections
        varchar lead_stage
        text ai_summary
        varchar timezone
        timestamp updated_at
    }

    CONVERSATIONS {
        uuid id PK
        uuid customer_id FK
        timestamp started_at
        timestamp last_message_at
        text summary
        boolean is_active
    }

    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        uuid customer_id FK
        varchar wa_message_id UK
        varchar direction
        varchar message_type
        text content
        jsonb metadata
        varchar processing_status
        timestamp received_at
        timestamp processed_at
        integer tokens_used
    }

    PROPERTIES {
        uuid id PK
        varchar project_name
        varchar city
        varchar location
        varchar category
        varchar project_status
        jsonb bhk_configs
        text description
        jsonb pricing
        jsonb location_info
        boolean pricing_verified
        varchar source_url
        timestamp last_verified_at
        timestamp created_at
        timestamp updated_at
    }

    PROPERTY_EMBEDDINGS {
        uuid id PK
        uuid property_id FK
        vector embedding
        text embedded_text
        timestamp created_at
    }

    PROPERTY_AMENITIES {
        uuid id PK
        uuid property_id FK
        varchar amenity_name
        varchar amenity_category
    }

    PROPERTY_MEDIA {
        uuid id PK
        uuid property_id FK
        varchar media_type
        varchar media_url
        varchar caption
        timestamp uploaded_at
    }

    PROPERTY_SOURCES {
        uuid id PK
        uuid property_id FK
        varchar source_type
        varchar source_url
        timestamp last_scraped_at
        varchar scrape_status
        text raw_data_hash
    }

    SHORTLISTS {
        uuid id PK
        uuid customer_id FK
        uuid property_id FK
        text reason
        boolean is_active
        timestamp shortlisted_at
        text rejection_reason
        timestamp rejected_at
    }

    LEAD_STAGES {
        uuid id PK
        uuid customer_id FK
        varchar stage
        varchar previous_stage
        text trigger_reason
        jsonb qualification_scores
        timestamp changed_at
    }

    FOLLOW_UPS {
        uuid id PK
        uuid customer_id FK
        varchar follow_up_type
        varchar status
        timestamp scheduled_at
        timestamp sent_at
        text message_content
        varchar template_name
        integer attempt_count
        timestamp next_retry_at
    }

    APPOINTMENTS {
        uuid id PK
        uuid customer_id FK
        uuid property_id FK
        uuid field_agent_id FK
        timestamp scheduled_at
        varchar status
        text customer_notes
        text feedback
        integer feedback_rating
        timestamp confirmed_at
        timestamp reminder_sent_at
        timestamp cancelled_at
        text cancellation_reason
    }

    FIELD_AGENTS {
        uuid id PK
        varchar name
        varchar phone_number
        jsonb expertise_areas
        jsonb assigned_locations
        boolean is_available
        integer current_workload
        boolean is_simulated
    }

    HANDOVER_REQUESTS {
        uuid id PK
        uuid customer_id FK
        varchar handover_type
        varchar status
        text reason
        text context_summary
        jsonb customer_snapshot
        varchar assigned_executive
        boolean is_simulated
        timestamp created_at
        timestamp resolved_at
    }

    CONSENT_RECORDS {
        uuid id PK
        uuid customer_id FK
        varchar consent_type
        boolean is_granted
        timestamp granted_at
        timestamp revoked_at
        text revocation_reason
    }

    UPLOADED_FILES {
        uuid id PK
        uuid customer_id FK
        uuid message_id FK
        varchar file_type
        varchar wa_media_id
        varchar storage_path
        text extracted_text
        varchar processing_status
        timestamp uploaded_at
    }
```

### 4.2 Key Design Decisions

| Decision | Rationale |
|---|---|
| **Phone number as customer identity** | WhatsApp phone = unique customer in MVP (spec §4.3) |
| **Separate `customer_profiles` table** | Frequently updated JSON fields; avoids row-lock contention on `customers` |
| **`lead_stages` as audit log** | Every stage transition is recorded with timestamp + trigger reason for explainability |
| **`messages.wa_message_id` UNIQUE** | Idempotent webhook processing — reject duplicate message IDs |
| **`property_embeddings` table** | Pre-computed vectors; regenerated only when property data changes (cost saving) |
| **`is_simulated` flags** | Clearly marks MVP simulated data (field agents, handovers) per spec requirement |
| **JSONB for flexible fields** | Budget ranges, preferences, amenities — schema evolves without migrations |
| **pgvector HNSW index** | Approximate nearest-neighbor on `property_embeddings.embedding` for fast semantic search |

### 4.3 Indexing Strategy

```sql
-- Performance-critical indexes
CREATE INDEX idx_messages_customer_id ON messages(customer_id);
CREATE INDEX idx_messages_wa_message_id ON messages(wa_message_id);
CREATE INDEX idx_messages_conversation_id ON messages(conversation_id, received_at DESC);
CREATE INDEX idx_customers_phone ON customers(phone_number);
CREATE INDEX idx_properties_city_status ON properties(city, project_status);
CREATE INDEX idx_properties_category ON properties(category);
CREATE INDEX idx_shortlists_customer ON shortlists(customer_id, is_active);
CREATE INDEX idx_followups_scheduled ON follow_ups(status, scheduled_at) WHERE status = 'pending';
CREATE INDEX idx_appointments_scheduled ON appointments(scheduled_at, status);
CREATE INDEX idx_lead_stages_customer ON lead_stages(customer_id, changed_at DESC);

-- pgvector HNSW index for semantic search
CREATE INDEX idx_property_embeddings_hnsw ON property_embeddings
  USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
```

---

## 5. AI Orchestrator Architecture

### 5.1 Single-Orchestrator Design

```mermaid
flowchart TD
    INPUT["Batched Customer Message(s)"]
    CTX["Context Assembler"]
    PROMPT["Prompt Builder"]
    LLM["Groq LLM Call"]
    PARSE["Response Parser"]
    EXEC["Tool Executor"]
    REPLY["Reply Formatter"]

    INPUT --> CTX
    CTX -->|"customer profile<br/>recent messages<br/>shortlist<br/>lead stage<br/>relevant history"| PROMPT

    PROMPT -->|"system prompt<br/>+ tool definitions<br/>+ assembled context<br/>+ user message"| LLM

    LLM --> PARSE
    PARSE -->|tool_call| EXEC
    EXEC -->|result| LLM
    PARSE -->|text response| REPLY
    REPLY --> OUTPUT["WhatsApp Reply"]

    subgraph tools["Available Tools (LLM tool_calling)"]
        T1["search_properties(city, budget, bhk, ...)"]
        T2["get_property_details(property_id)"]
        T3["semantic_property_search(query)"]
        T4["update_customer_profile(fields)"]
        T5["shortlist_property(property_id, reason)"]
        T6["remove_from_shortlist(property_id, reason)"]
        T7["compare_properties(property_ids)"]
        T8["check_appointment_availability(property_id, date)"]
        T9["book_appointment(property_id, datetime)"]
        T10["reschedule_appointment(appointment_id, new_datetime)"]
        T11["cancel_appointment(appointment_id, reason)"]
        T12["request_human_handover(reason, context)"]
        T13["schedule_follow_up(type, datetime)"]
        T14["get_customer_history()"]
        T15["send_property_media(property_id, media_type)"]
        T16["update_lead_stage(new_stage, reason)"]
        T17["register_booking_interest(property_id, details)"]
        T18["record_consent(type, granted)"]
    end
```

### 5.2 Modular Prompt Architecture

The system prompt is assembled dynamically from modular components:

```
prompts/
├── base_system.txt           # Core identity, rules, honesty constraints
├── greeting.txt              # First-contact behavior
├── language_detection.txt    # EN / Tamil / Tanglish adaptation
├── customer_qualification.txt # How to collect requirements naturally
├── property_discovery.txt    # How to search + recommend properties
├── comparison.txt            # How to compare shortlisted properties
├── objection_handling.txt    # Response patterns for common objections
├── site_visit.txt            # Appointment booking workflow
├── follow_up.txt             # Follow-up context and rules
├── human_handover.txt        # When and how to escalate
├── post_purchase.txt         # Post-purchase support guidelines
├── privacy_consent.txt       # Consent and data handling rules
└── segment_specific/
    ├── residential.txt
    ├── investor.txt
    ├── nri.txt
    └── commercial.txt
```

**Prompt selection logic:** The orchestrator selects which prompt modules to include based on the customer's segment, lead stage, and detected intent — keeping the system prompt token count minimal.

### 5.3 Context Window Management (Cost Optimization)

```mermaid
flowchart LR
    subgraph context["Context Assembly Pipeline"]
        A["Customer Profile<br/>(structured JSON, ~200 tokens)"]
        B["AI Summary of History<br/>(compressed, ~300 tokens)"]
        C["Last 5 Messages<br/>(~500 tokens)"]
        D["Relevant Semantic Hits<br/>(0-3 past messages, ~200 tokens)"]
        E["Shortlisted Properties<br/>(names + key facts, ~200 tokens)"]
        F["Current Lead Stage<br/>(~50 tokens)"]
    end

    A --> COMBINED["~1,500 tokens context"]
    B --> COMBINED
    C --> COMBINED
    D --> COMBINED
    E --> COMBINED
    F --> COMBINED

    COMBINED --> TOTAL["System Prompt (~800) + Context (~1,500) + User (~200)<br/>= ~2,500 tokens per request"]
```

> [!TIP]
> Target: **~2,500 input tokens per LLM call** (vs. 8,000+ if sending full history). At Groq's free tier of 6,000 req/day, this supports ~200 customer interactions/day comfortably.

### 5.4 Cost Optimization Strategies

| Strategy | Savings |
|---|---|
| **Message batching** (2–3s window) | Reduces LLM calls by ~30–40% for rapid-fire messages |
| **Deterministic pre-filters** | Simple intents (greetings, opt-out, "hi") handled without LLM |
| **SQL-first filtering** | Narrow property candidates before any vector search |
| **Local embeddings** | `all-MiniLM-L6-v2` runs on Railway CPU — zero API cost |
| **Incremental embeddings** | Only regenerate when property data changes |
| **Compact context** | AI-generated summaries replace full conversation replay |
| **Smaller model fallback** | Use 8B model for simple/deterministic tasks |
| **Cached property queries** | In-memory TTL cache for repeated property lookups |

---

## 6. WhatsApp Integration Architecture

### 6.1 Webhook Processing Pipeline

```mermaid
stateDiagram-v2
    [*] --> WebhookReceived
    WebhookReceived --> SignatureCheck: POST /webhook
    SignatureCheck --> Rejected: Invalid
    SignatureCheck --> PayloadParse: Valid
    PayloadParse --> DuplicateCheck: Extract wa_message_id
    DuplicateCheck --> Dropped: Duplicate
    DuplicateCheck --> PersistRaw: New message
    PersistRaw --> Enqueue: Save to messages table
    Enqueue --> ACK: Add to processing queue
    ACK --> [*]: Return 200 OK

    Note right of ACK: Total webhook handling < 500ms

    state "Async Processing" as AsyncProc {
        Enqueue --> BatchWindow: Wait 2-3s
        BatchWindow --> LoadContext: Collect messages from same customer
        LoadContext --> Orchestrate: Customer profile + history
        Orchestrate --> ToolLoop: LLM + tools
        ToolLoop --> SendReply: Final response
        SendReply --> UpdateState: Profile, lead stage, etc.
    }
```

### 6.2 Message Type Handling

| Message Type | Handler | LLM Needed? |
|---|---|---|
| Text | Direct to orchestrator | Yes |
| Voice | Download → Groq Whisper transcription → orchestrator | Yes |
| Image | Download → store → pass to orchestrator if relevant | Selective |
| PDF/Document | Download → PyMuPDF text extraction → orchestrator | Selective |
| Location | Extract lat/lng → enrich nearby properties | Sometimes |
| Sticker/Reaction | Acknowledge, don't process | No |

### 6.3 Outbound Message Strategy

| Scenario | Method | Template Required? |
|---|---|---|
| Reply within 24h window | Free-form text via API | No |
| Follow-up after 24h | Pre-approved WhatsApp template | Yes |
| Appointment reminder | Pre-approved template | Yes |
| Re-engagement | Pre-approved template | Yes |

---

## 7. Property Data Pipeline

### 7.1 Scraping Architecture

```mermaid
flowchart TD
    DISC["Website Discovery<br/>(casagrand.co.in sitemap/listing pages)"]
    STATIC["Static HTML Scraper<br/>(BeautifulSoup4)"]
    JS["JS-Rendered Scraper<br/>(Playwright)"]
    PDF["PDF Extractor<br/>(PyMuPDF / pdfplumber)"]
    NORM["Data Normalizer<br/>(clean, standardize fields)"]
    DEDUP["Deduplicator<br/>(name + city + location hash)"]
    CHANGE["Change Detector<br/>(compare data hash)"]
    DB["PostgreSQL<br/>(properties + sources)"]
    EMB["Embedding Generator<br/>(sentence-transformers)"]
    VEC["pgvector<br/>(property_embeddings)"]

    DISC --> STATIC
    DISC --> JS
    DISC --> PDF
    STATIC --> NORM
    JS --> NORM
    PDF --> NORM
    NORM --> DEDUP
    DEDUP --> CHANGE
    CHANGE -->|new/changed| DB
    CHANGE -->|unchanged| SKIP["Skip (no DB write)"]
    DB --> EMB
    EMB --> VEC
```

### 7.2 Data Sources

| Source | Method | Data Extracted |
|---|---|---|
| casagrand.co.in project pages | BeautifulSoup + Playwright | Name, city, location, BHK, status, description, amenities, images |
| Project brochure PDFs | PyMuPDF / pdfplumber | Floor plans, pricing (if public), detailed specs |
| Third-party listings (99acres, MagicBricks) | BeautifulSoup | Cross-reference pricing, additional details |

### 7.3 Schedule

- **Weekly full scrape**: Sunday 2:00 AM IST via APScheduler
- **Change detection**: Hash comparison — only update/re-embed changed properties
- **Manual trigger**: Admin endpoint `POST /admin/scrape` for on-demand runs

---

## 8. Hybrid Property Retrieval

### 8.1 Search Pipeline

```mermaid
flowchart TD
    REQ["Customer Requirements"]
    STRUCT["Structured Filters<br/>(SQL WHERE clause)"]
    SEM["Semantic Query<br/>(vector similarity)"]

    REQ --> STRUCT
    REQ --> SEM

    STRUCT -->|"city = 'Chennai'<br/>budget <= 80L<br/>bhk = '2BHK'<br/>status = 'ongoing'"| SQL_RESULTS["SQL Candidates<br/>(max 50)"]

    SEM -->|"'family-friendly near<br/>schools with garden'"| VEC_RESULTS["Vector Candidates<br/>(top 10 by cosine)"]

    SQL_RESULTS --> MERGE["Merge + Deduplicate"]
    VEC_RESULTS --> MERGE

    MERGE --> RANK["Ranking Engine"]

    RANK -->|"budget_fit: 0.3<br/>location_fit: 0.25<br/>config_fit: 0.2<br/>amenity_fit: 0.15<br/>lifestyle_fit: 0.1"| TOP["Top 3-5 Recommendations"]
```

### 8.2 Ranking Weights (Configurable)

| Factor | Default Weight | Description |
|---|---|---|
| Budget Fit | 0.30 | How well price matches customer budget range |
| Location Fit | 0.25 | Match to preferred city/area/workplace proximity |
| Configuration Fit | 0.20 | BHK, property type match |
| Amenity Fit | 0.15 | Overlap with requested amenities |
| Lifestyle Fit | 0.10 | Semantic match to lifestyle description |

Weights are stored in config and adjustable per customer segment (investors weight ROI potential higher, families weight schools/parks).

---

## 9. Lead Qualification Engine

### 9.1 Lead Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> New: First message
    New --> Exploring: Asks about properties
    Exploring --> Interested: Provides budget/location
    Interested --> Qualified: Meets scoring threshold
    Qualified --> Shortlisted: Adds property to shortlist
    Shortlisted --> SiteVisitBooked: Books appointment
    SiteVisitBooked --> SiteVisitCompleted: Visit happens
    SiteVisitCompleted --> Negotiation: Expresses purchase intent
    Negotiation --> Converted: Booking interest registered
    
    Exploring --> Lost: Opts out / 90 days inactive
    Interested --> Lost: Opts out / 60 days inactive
    Qualified --> Lost: Opts out / 45 days inactive

    Lost --> Exploring: Returns and re-engages
```

### 9.2 Qualification Scoring

```python
# Configurable scoring rules (not hardcoded thresholds)
QUALIFICATION_RULES = {
    "budget_clarity":     {"weight": 20, "condition": "budget range provided"},
    "location_preference":{"weight": 20, "condition": "city/area specified"},
    "config_preference":  {"weight": 15, "condition": "BHK or property type specified"},
    "timeline_clarity":   {"weight": 15, "condition": "buying timeline stated"},
    "engagement_level":   {"weight": 15, "condition": "3+ meaningful interactions"},
    "visit_readiness":    {"weight": 15, "condition": "expressed interest in visiting"},
}
# Qualification threshold: 60/100 (configurable)
```

---

## 10. Follow-Up Engine

### 10.1 Follow-Up Decision Matrix

| Lead Stage | Trigger | Delay | Message Type | Template? |
|---|---|---|---|---|
| Exploring | No response 48h | 48h | "Still looking? Here's what matches…" | Yes (if >24h) |
| Interested | Shortlist empty 72h | 72h | "Based on your preferences, consider…" | Yes |
| Qualified | No site visit 5d | 5d | "Ready to visit [Property]?" | Yes |
| Site Visit Booked | 24h before visit | T-24h | Reminder with details | Yes |
| Site Visit Completed | 2h after visit | 2h | "How was your visit?" | No (within 24h) |
| Long-term Buyer | Timeline-based | Per timeline | "Market update for your area" | Yes |
| Inactive 30d+ | Inactivity | 30d | "We have new projects in [area]" | Yes |

### 10.2 Consent & Rate Limiting

- Maximum **2 proactive messages per week** per customer
- Immediate stop on opt-out (`STOP`, `unsubscribe`, explicit request)
- Consent status checked before every outbound proactive message
- WhatsApp 24-hour window enforced — template messages only outside window

---

## 11. Security Architecture

```mermaid
flowchart TD
    subgraph Perimeter["Perimeter Security"]
        HMAC["Webhook HMAC-SHA256<br/>Signature Verification"]
        RATE["Rate Limiting<br/>(per IP, per customer)"]
        INPUT["Input Validation<br/>(Pydantic models)"]
    end

    subgraph DataSecurity["Data Security"]
        TLS["TLS in Transit<br/>(Railway HTTPS)"]
        DBSSL["DB SSL Connection<br/>(Supabase enforced)"]
        SECRETS["Env-var Secrets<br/>(never in code/logs)"]
        ISO["Customer Isolation<br/>(phone_number scoping)"]
    end

    subgraph Privacy["Privacy & Consent"]
        CONSENT["Consent Tracking<br/>(opt-in/opt-out records)"]
        RETENTION["Data Retention<br/>(configurable TTL)"]
        DELETION["Customer Deletion<br/>(cascade delete workflow)"]
        AUDIT["Audit Log<br/>(important actions logged)"]
    end
```

---

## 12. Deployment Architecture

```mermaid
flowchart LR
    subgraph Dev["Development"]
        LOCAL["Local FastAPI<br/>(uvicorn)"]
        NGROK["ngrok tunnel<br/>(for webhook testing)"]
    end

    subgraph Prod["Production (Railway)"]
        RAILWAY_WEB["Web Service<br/>(FastAPI + Uvicorn)"]
        RAILWAY_WORKER["Worker Process<br/>(Follow-ups, Scraping)"]
    end

    subgraph External["External Services"]
        SUPA["Supabase PostgreSQL<br/>(Free tier)"]
        META["Meta WhatsApp API<br/>(Existing setup)"]
        GROQ["Groq API<br/>(Free tier)"]
    end

    LOCAL --> NGROK --> META
    RAILWAY_WEB --> SUPA
    RAILWAY_WEB --> GROQ
    RAILWAY_WEB --> META
    RAILWAY_WORKER --> SUPA
    RAILWAY_WORKER --> GROQ
    RAILWAY_WORKER --> META
```

### 12.1 Cost Estimate

| Service | Plan | Monthly Cost |
|---|---|---|
| Railway | Hobby plan | ~\$5 (~₹420) |
| Supabase | Free tier (500MB, 50K rows) | ₹0 |
| Groq API | Free tier (6K req/day) | ₹0 |
| Meta WhatsApp | Business API (1,000 free conversations/month) | ₹0 |
| **Total** | | **~₹420/month** ✅ |

> [!IMPORTANT]
> Within the ₹0–500/month target. If Groq free tier is insufficient, the first paid upgrade is Groq's developer tier. Supabase Pro (\$25/mo) is needed only beyond 500MB.

---

## 13. Project Directory Structure

```
casagrand-ai-sales/
│
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app factory, lifespan events
│   ├── config.py                  # Pydantic BaseSettings (env vars)
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── dependencies.py        # Shared deps (DB pool, auth)
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── health.py          # GET /health
│   │       ├── webhook.py         # GET/POST /webhook (WhatsApp)
│   │       └── admin.py           # POST /admin/scrape, diagnostics
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── security.py            # HMAC verification, API key auth
│   │   ├── logging.py             # Structured JSON logging
│   │   └── exceptions.py          # AppError hierarchy + handlers
│   │
│   ├── whatsapp/
│   │   ├── __init__.py
│   │   ├── webhook.py             # Parse Meta webhook payloads
│   │   ├── client.py              # Send messages via WhatsApp API
│   │   ├── message_handler.py     # Dedup, batch, dispatch pipeline
│   │   ├── media_handler.py       # Download/process media files
│   │   └── templates.py           # Template message definitions
│   │
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── orchestrator.py        # Central LLM orchestration loop
│   │   ├── groq_client.py         # Groq API wrapper with retry
│   │   ├── intent.py              # Deterministic intent pre-filter
│   │   ├── qualification.py       # Rule-based lead scoring
│   │   ├── memory.py              # Context assembly from DB
│   │   ├── recommendations.py     # Ranking engine
│   │   ├── prompts/               # Modular .txt prompt files
│   │   │   ├── base_system.txt
│   │   │   ├── greeting.txt
│   │   │   ├── language_detection.txt
│   │   │   ├── customer_qualification.txt
│   │   │   ├── property_discovery.txt
│   │   │   ├── comparison.txt
│   │   │   ├── objection_handling.txt
│   │   │   ├── site_visit.txt
│   │   │   ├── follow_up.txt
│   │   │   ├── human_handover.txt
│   │   │   ├── post_purchase.txt
│   │   │   └── privacy_consent.txt
│   │   └── tools/                 # Tool definitions for LLM
│   │       ├── __init__.py
│   │       ├── property_tools.py
│   │       ├── customer_tools.py
│   │       ├── appointment_tools.py
│   │       ├── lead_tools.py
│   │       └── handover_tools.py
│   │
│   ├── customers/
│   │   ├── __init__.py
│   │   ├── service.py             # Customer business logic
│   │   └── schemas.py             # Pydantic models
│   │
│   ├── properties/
│   │   ├── __init__.py
│   │   ├── service.py             # Property search + retrieval
│   │   └── schemas.py
│   │
│   ├── leads/
│   │   ├── __init__.py
│   │   ├── service.py             # Lead lifecycle management
│   │   └── schemas.py
│   │
│   ├── followups/
│   │   ├── __init__.py
│   │   ├── service.py             # Follow-up scheduling + execution
│   │   ├── rules.py               # Configurable follow-up rules
│   │   └── schemas.py
│   │
│   ├── appointments/
│   │   ├── __init__.py
│   │   ├── service.py             # Site-visit booking logic
│   │   └── schemas.py
│   │
│   ├── handover/
│   │   ├── __init__.py
│   │   ├── service.py             # Human handover workflow
│   │   └── schemas.py
│   │
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py          # asyncpg connection pool
│   │   ├── models.py              # Shared DB model types
│   │   ├── repositories/          # Per-table async CRUD
│   │   │   ├── __init__.py
│   │   │   ├── customer_repo.py
│   │   │   ├── message_repo.py
│   │   │   ├── property_repo.py
│   │   │   ├── shortlist_repo.py
│   │   │   ├── lead_repo.py
│   │   │   ├── followup_repo.py
│   │   │   ├── appointment_repo.py
│   │   │   ├── agent_repo.py
│   │   │   ├── handover_repo.py
│   │   │   └── consent_repo.py
│   │   └── migrations/
│   │       ├── 001_initial_schema.sql
│   │       ├── 002_pgvector_setup.sql
│   │       └── ...
│   │
│   ├── workers/
│   │   ├── __init__.py
│   │   ├── followup_worker.py     # Periodic follow-up dispatcher
│   │   ├── reminder_worker.py     # Appointment reminders
│   │   └── scrape_worker.py       # Weekly scraping trigger
│   │
│   └── utils/
│       ├── __init__.py
│       ├── phone.py               # Phone number normalization
│       ├── text.py                # Text cleaning utilities
│       └── cache.py               # Simple TTL cache
│
├── scraper/
│   ├── __init__.py
│   ├── discover.py                # Find Casagrand project URLs
│   ├── scrape.py                  # HTML + JS scraping
│   ├── extract_pdf.py             # PDF text/table extraction
│   ├── normalize.py               # Data cleaning + standardization
│   ├── deduplicate.py             # Dedup by composite key
│   └── scheduler.py               # APScheduler weekly job
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                # Shared fixtures
│   ├── unit/
│   │   ├── test_intent.py
│   │   ├── test_qualification.py
│   │   ├── test_ranking.py
│   │   ├── test_message_handler.py
│   │   └── ...
│   ├── integration/
│   │   ├── test_db_operations.py
│   │   ├── test_property_search.py
│   │   ├── test_webhook_pipeline.py
│   │   └── ...
│   └── end_to_end/
│       ├── test_residential_journey.py
│       ├── test_investor_journey.py
│       ├── test_nri_journey.py
│       └── ...
│
├── scripts/
│   ├── seed_field_agents.py       # Seed simulated agents
│   ├── seed_sample_data.py        # Dev/test sample data
│   └── run_scraper.py             # Manual scrape trigger
│
├── docs/
│   ├── Problem_Statement.txt
│   ├── architecture.md
│   ├── database-schema.md
│   ├── api-setup.md
│   ├── deployment.md
│   ├── testing.md
│   └── development-roadmap.md
│
├── .env.example
├── .gitignore
├── requirements.txt
├── Procfile                       # Railway process definitions
├── runtime.txt                    # Python version for Railway
├── README.md
└── development_checklist.md
```

---

## 14. Development Phases — Dependency Graph

```mermaid
flowchart TD
    P1["Phase 1<br/>Project Foundation<br/>(FastAPI, config, logging)"]
    P2["Phase 2<br/>Database Architecture<br/>(Schemas, migrations, CRUD)"]
    P3["Phase 3<br/>Property Scraping<br/>(BS4, Playwright, PDF)"]
    P4["Phase 4<br/>Property Retrieval<br/>(SQL + pgvector hybrid)"]
    P5["Phase 5<br/>AI Orchestrator<br/>(Groq, tools, prompts)"]
    P6["Phase 6<br/>Customer Memory<br/>(Profile, history, context)"]
    P7["Phase 7<br/>WhatsApp Integration<br/>(Webhook, send, media)"]
    P8["Phase 8<br/>Lead Qualification<br/>(Scoring, lifecycle)"]
    P9["Phase 9<br/>Follow-up Engine<br/>(Scheduling, templates)"]
    P10["Phase 10<br/>Site-Visit Management<br/>(Booking, reminders)"]
    P11["Phase 11<br/>Human Handover<br/>(Escalation, context)"]
    P12["Phase 12<br/>Security & Reliability<br/>(Auth, retry, audit)"]
    P13["Phase 13<br/>End-to-End Testing<br/>(All customer journeys)"]
    P14["Phase 14<br/>Deployment<br/>(Railway, Supabase, prod)"]
    P15["Phase 15<br/>Documentation & Demo<br/>(Final delivery)"]

    P1 --> P2
    P2 --> P3
    P2 --> P4
    P3 --> P4
    P2 --> P5
    P4 --> P5
    P2 --> P6
    P5 --> P6
    P1 --> P7
    P5 --> P7
    P6 --> P7
    P5 --> P8
    P6 --> P8
    P8 --> P9
    P7 --> P9
    P8 --> P10
    P7 --> P10
    P8 --> P11
    P7 --> P11
    P1 --> P12
    P7 --> P12
    P12 --> P13
    P9 --> P13
    P10 --> P13
    P11 --> P13
    P13 --> P14
    P14 --> P15

    style P1 fill:#4CAF50,color:#fff
    style P13 fill:#FF9800,color:#fff
    style P14 fill:#F44336,color:#fff
    style P15 fill:#2196F3,color:#fff
```

---

## 15. Key API Endpoints

| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/health` | Health check | None |
| `GET` | `/webhook` | WhatsApp verification challenge | Token verification |
| `POST` | `/webhook` | Incoming WhatsApp messages | HMAC-SHA256 |
| `POST` | `/admin/scrape` | Trigger manual property scrape | API key |
| `GET` | `/admin/stats` | System statistics | API key |
| `GET` | `/admin/customer/{phone}` | Customer profile lookup | API key |

> [!CAUTION]
> Admin endpoints must be protected with API key authentication. Never expose customer data without authorization.

---

## 16. Error Handling & Resilience

| Failure Scenario | Handling Strategy |
|---|---|
| **Groq API down** | Retry 3× with exponential backoff (1s, 2s, 4s); then send fallback message: "I'm having a brief issue. I'll get back to you shortly." Mark message as `pending_retry` in DB. |
| **Groq rate limit** | Queue message; retry after `Retry-After` header; use 8B model as fallback |
| **Supabase down** | In-memory queue for up to 100 messages; retry DB writes on reconnection |
| **WhatsApp send failure** | Retry 3×; log failure; mark message as `delivery_failed` |
| **Duplicate webhook** | Reject based on `wa_message_id` UNIQUE constraint |
| **Malformed webhook** | Log + return 200 (don't trigger Meta retries for bad payloads) |
| **Scraping failure** | Log error per URL; continue with other URLs; flag property as `scrape_failed` |
| **Concurrent customer messages** | Per-customer asyncio lock prevents race conditions |

---

## 17. Monitoring & Observability

| What | How |
|---|---|
| **Request logging** | Structured JSON logs (customer_id, intent, response_time, tokens_used) |
| **Token usage tracking** | Per-message token count stored in `messages.tokens_used`; daily aggregation query |
| **Error tracking** | Log level ERROR with full context; Railway log aggregation |
| **Health monitoring** | `/health` endpoint returns DB connectivity + Groq reachability |
| **Property freshness** | `properties.last_verified_at` — alert if oldest is > 14 days |

---

> [!NOTE]
> This architecture is designed to be built incrementally across 15 phases. Each phase has clear acceptance criteria defined in the [Problem Statement](file:///c:/Users/jagad/OneDrive/Desktop/Casagrand-Sale-Agnt/docs/Problem_Statement.txt). The next step is to begin **Phase 1 — Project Foundation**.
