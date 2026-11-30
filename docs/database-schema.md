# Casagrand AI Sales Ecosystem — Database Schema Documentation

This document describes the 16+ PostgreSQL tables, schemas, relations, and indexes implemented in Phase 2.

---

## Entity Relationship Overview

```mermaid
erDiagram
    customers ||--o{ conversations : has
    customers ||--o| customer_profiles : has
    customers ||--o{ consent_records : tracks
    conversations ||--o{ messages : contains
    customers ||--o{ shortlists : maintains
    shortlists }o--|| properties : references
    customers ||--o{ lead_stages : progresses
    customers ||--o{ follow_ups : receives
    customers ||--o{ appointments : books
    appointments }o--|| field_agents : assigned_to
    appointments }o--|| properties : for_property
    customers ||--o{ handover_requests : triggers
    properties ||--o{ property_amenities : has
    properties ||--o{ property_media : has
    properties ||--o{ property_sources : tracked_from
    properties ||--o{ property_embeddings : has
    customers ||--o{ uploaded_files : sends
```

---

## Tables Specification

### 1. `customers`
Primary identity for every customer.
- `id` (UUID, PK)
- `phone_number` (VARCHAR, Unique, Indexed) — Primary key for WhatsApp integration
- `name` (VARCHAR)
- `preferred_language` (VARCHAR, default 'English')
- `customer_segment` (VARCHAR, default 'Residential')
- `first_contact_at` / `last_contact_at` (TIMESTAMPTZ)
- `is_active` (BOOLEAN)

### 2. `customer_profiles`
Structured customer preference profile and AI memory summary.
- `id` (UUID, PK)
- `customer_id` (UUID, FK -> `customers.id`, Unique)
- `budget` (JSONB)
- `preferred_locations` (JSONB)
- `property_config` (JSONB)
- `property_purpose` (VARCHAR)
- `lifestyle_requirements` (JSONB)
- `workplace_preferences` (JSONB)
- `buying_timeline` (VARCHAR)
- `current_preferences` (JSONB)
- `previous_preferences` (JSONB)
- `objections` (JSONB)
- `lead_stage` (VARCHAR, default 'New')
- `ai_summary` (TEXT)
- `timezone` (VARCHAR, default 'Asia/Kolkata')

### 3. `conversations`
Top-level chat sessions.
- `id` (UUID, PK)
- `customer_id` (UUID, FK -> `customers.id`)
- `started_at` / `last_message_at` (TIMESTAMPTZ)
- `summary` (TEXT)
- `is_active` (BOOLEAN)

### 4. `messages`
Full message history with idempotency guard.
- `id` (UUID, PK)
- `conversation_id` (UUID, FK -> `conversations.id`)
- `customer_id` (UUID, FK -> `customers.id`)
- `wa_message_id` (VARCHAR, Unique) — Prevents duplicate processing from Meta webhooks
- `direction` (VARCHAR: 'inbound' | 'outbound')
- `message_type` (VARCHAR: 'text' | 'voice' | 'image' | 'document')
- `content` (TEXT)
- `metadata` (JSONB)
- `processing_status` (VARCHAR: 'received' | 'batched' | 'processed' | 'pending_retry' | 'failed')
- `tokens_used` (INTEGER)

### 5. `properties`
Casagrand project catalog across operating cities.
- `id` (UUID, PK)
- `project_name` (VARCHAR)
- `city` (VARCHAR)
- `location` (VARCHAR)
- `category` (VARCHAR: 'Residential' | 'Commercial' | 'Plot/Villa')
- `project_status` (VARCHAR: 'ongoing' | 'upcoming' | 'completed' | 'delisted')
- `bhk_configs` (JSONB)
- `description` (TEXT)
- `pricing` (JSONB)
- `location_info` (JSONB)
- `pricing_verified` (BOOLEAN, default FALSE)
- `source_url` (VARCHAR)
- `last_verified_at` (TIMESTAMPTZ)
- *Constraint*: `UNIQUE(project_name, city, location)`

### 6. `property_embeddings`
Vector store for semantic search via `pgvector`.
- `id` (UUID, PK)
- `property_id` (UUID, FK -> `properties.id`, Unique)
- `embedding` (vector(384))
- `embedded_text` (TEXT)
- *Index*: HNSW index with cosine distance (`vector_cosine_ops`)

### 7–16. Supporting Tables
- `property_amenities`: Tagged amenities per project
- `property_media`: Verified photos, brochures, and maps
- `property_sources`: Audit URLs and data hashes
- `shortlists`: Active and historical shortlisted projects per customer
- `lead_stages`: Audit log of lead qualification transitions
- `follow_ups`: Scheduled and dispatched follow-up queue
- `field_agents`: Simulated agent availability and workload
- `appointments`: Site visits with confirmation and feedback
- `handover_requests`: Human escalation requests with customer snapshots
- `consent_records`: Consent granting and revocation audit
- `uploaded_files`: Customer-uploaded files and extracted texts

---

## Migration Files
- `001_initial_schema.sql`: Core 16 tables and foreign key constraints
- `002_pgvector_setup.sql`: `vector` extension and `property_embeddings`
- `003_indexes.sql`: B-tree, partial, and HNSW indexes
