# Casagrand AI Sales Ecosystem — Development Roadmap & Future Architecture

This document outlines the phased evolutionary roadmap for the Casagrand AI Sales Ecosystem, detailing completed MVP capabilities and Phase 2+ enterprise horizons.

---

## 1. MVP Delivery Overview (Phases 1–15 Completed)

The Minimum Viable Product (MVP) establishes a complete autonomous WhatsApp sales assistant adhering to regulatory, technical, and operational boundaries:

```mermaid
flowchart TD
    Customer["Customer on WhatsApp"] <--> Meta["Meta Cloud API"]
    Meta <--> FastAPI["FastAPI Webhook Service"]
    FastAPI <--> Dedup["Sliding Window Deduplication & Rate Limiter"]
    FastAPI <--> Orchestrator["AI Orchestrator (Single Unified Turn Engine)"]
    Orchestrator <--> Context["Context Assembler & Isolated Memory"]
    Orchestrator <--> DB[("Supabase PostgreSQL + pgvector")]
    Orchestrator <--> Groq["Groq / Gemini LLM Engine"]
    Orchestrator <--> Tools["Tool Execution Layer"]
    Tools --> Props["Property Hybrid Search"]
    Tools --> Appts["Simulated Site Visit Manager"]
    Tools --> Leads["Lead Scoring & Qualification"]
    Tools --> Handover["Simulated Executive Handover"]
    DB <--> Workers["Background Recovery & Followup Workers"]
```

### Key Milestone Achievements
- **25 Verified Properties**: Crawled, extracted from official brochures, normalized, deduplicated, and embedded with `pgvector` across Chennai, Bengaluru, Hyderabad, and Coimbatore.
- **Natural Real Estate Consultant Voice**: Eliminated robotic markdown tables, generic menus, and repetitive project dumps. Converses naturally in English, Tamil, and Tanglish.
- **100% Strict Anti-Hallucination & Compliance**: Refuses to fabricate price points, possession dates, or guaranteed investment appreciation.
- **Enterprise Security & Reliability**: In-memory rate limiting, sliding window deduplication, constant-time API key auth, automated background recovery worker, and DPDP/GDPR-compliant cascade deletion.
- **Simulated Boundaries**: Honest operational demarcation (`is_simulated = True`) for field agents and sales executive callbacks.

---

## 2. Phase 2 Enterprise Roadmap

| Area | Feature Description | Enterprise Value | Target Architecture |
| :--- | :--- | :--- | :--- |
| **Real-time Inventory** | Unit-level inventory integration (Tower / Floor / Unit Number availability and locking) | Prevents overlapping enquiries on booked units | Casagrand ERP / SAP webhook sync with Redis distributed locks |
| **Live CRM Integration** | Bidirectional Salesforce / LeadSquared integration | Real-time lead pipeline ingestion for human sales teams | Celery / RabbitMQ background sync queue |
| **Sales Executive Dashboard** | Live multi-tenant web console for human relationship managers | Seamless live agent takeover and callback status tracking | Next.js 14 + Tailwind + Supabase Realtime WebSockets |
| **Automated Payment Gateway** | Token / expression of interest (EOI) booking payment collection | Direct online conversion from WhatsApp | Razorpay / Stripe WhatsApp Pay integration |
| **Voice Call Integration** | AI inbound/outbound voice qualification on dedicated telephone lines | Omni-channel automated qualification | Twilio / Exotel SIP trunking + Livekit WebRTC |

---

## 3. Known Limitations & Technical Boundaries (MVP)

1. **Unit-Level Inventory**: The database tracks project-level configurations, starting prices, and possession timelines; individual unit numbers (e.g. "Flat 402, Block B") require Phase 2 ERP integration.
2. **Simulated Executive Handover**: The assistant flags escalations and records structured context summaries in PostgreSQL; actual human executives are simulated with mock IDs until the CRM integration goes live.
3. **Regulatory Safeguards**: The assistant strictly never promises investment appreciation rates (e.g. 15% YoY) and directs legal/FEMA compliance questions to human relationship managers.
