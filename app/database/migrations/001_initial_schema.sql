-- Migration 001: Initial Schema for Casagrand AI Sales Ecosystem
-- All 16 core relational tables with foreign keys and constraints

-- 1. Customers
CREATE TABLE IF NOT EXISTS customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_number VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(255),
    preferred_language VARCHAR(32) DEFAULT 'English',
    customer_segment VARCHAR(64) DEFAULT 'Residential',
    first_contact_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_contact_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Customer Profiles
CREATE TABLE IF NOT EXISTS customer_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE UNIQUE,
    budget JSONB DEFAULT '{}'::jsonb,
    preferred_locations JSONB DEFAULT '[]'::jsonb,
    property_config JSONB DEFAULT '{}'::jsonb,
    property_purpose VARCHAR(64),
    lifestyle_requirements JSONB DEFAULT '[]'::jsonb,
    workplace_preferences JSONB DEFAULT '{}'::jsonb,
    buying_timeline VARCHAR(64),
    current_preferences JSONB DEFAULT '{}'::jsonb,
    previous_preferences JSONB DEFAULT '[]'::jsonb,
    objections JSONB DEFAULT '[]'::jsonb,
    lead_stage VARCHAR(64) NOT NULL DEFAULT 'New',
    ai_summary TEXT,
    timezone VARCHAR(64) DEFAULT 'Asia/Kolkata',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Conversations
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    summary TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 4. Messages
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    wa_message_id VARCHAR(128) NOT NULL UNIQUE,
    direction VARCHAR(16) NOT NULL, -- 'inbound' or 'outbound'
    message_type VARCHAR(32) NOT NULL DEFAULT 'text', -- 'text', 'voice', 'image', 'document', 'location'
    content TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    processing_status VARCHAR(32) NOT NULL DEFAULT 'received', -- 'received', 'batched', 'processed', 'delivered', 'failed', 'pending_retry'
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    tokens_used INTEGER DEFAULT 0
);

-- 5. Properties (Casagrand projects catalog)
CREATE TABLE IF NOT EXISTS properties (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_name VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    location VARCHAR(255) NOT NULL,
    category VARCHAR(64) NOT NULL DEFAULT 'Residential', -- 'Residential', 'Commercial', 'Plot/Villa'
    project_status VARCHAR(64) NOT NULL DEFAULT 'ongoing', -- 'ongoing', 'upcoming', 'completed', 'delisted'
    bhk_configs JSONB DEFAULT '[]'::jsonb,
    description TEXT,
    pricing JSONB DEFAULT '{}'::jsonb,
    location_info JSONB DEFAULT '{}'::jsonb,
    pricing_verified BOOLEAN NOT NULL DEFAULT FALSE,
    source_url VARCHAR(512),
    last_verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_property_name_city_loc UNIQUE (project_name, city, location)
);

-- 6. Property Amenities
CREATE TABLE IF NOT EXISTS property_amenities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    amenity_name VARCHAR(128) NOT NULL,
    amenity_category VARCHAR(64) DEFAULT 'General'
);

-- 7. Property Media
CREATE TABLE IF NOT EXISTS property_media (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    media_type VARCHAR(32) NOT NULL, -- 'image', 'brochure_pdf', 'floor_plan', 'location_map'
    media_url VARCHAR(512) NOT NULL,
    caption TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. Property Sources
CREATE TABLE IF NOT EXISTS property_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    source_type VARCHAR(64) NOT NULL, -- 'official_website', 'brochure', 'listing'
    source_url VARCHAR(512) NOT NULL,
    last_scraped_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    scrape_status VARCHAR(32) NOT NULL DEFAULT 'success', -- 'success', 'failed', 'extraction_failed'
    raw_data_hash VARCHAR(64)
);

-- 9. Shortlists
CREATE TABLE IF NOT EXISTS shortlists (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    reason TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    shortlisted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    rejection_reason TEXT,
    rejected_at TIMESTAMPTZ,
    CONSTRAINT uq_customer_property_shortlist UNIQUE (customer_id, property_id)
);

-- 10. Lead Stages (Audit log for lifecycle transitions)
CREATE TABLE IF NOT EXISTS lead_stages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    stage VARCHAR(64) NOT NULL,
    previous_stage VARCHAR(64),
    trigger_reason TEXT,
    qualification_scores JSONB DEFAULT '{}'::jsonb,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Follow-ups
CREATE TABLE IF NOT EXISTS follow_ups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    follow_up_type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending', -- 'pending', 'sent', 'cancelled', 'failed'
    scheduled_at TIMESTAMPTZ NOT NULL,
    sent_at TIMESTAMPTZ,
    message_content TEXT,
    template_name VARCHAR(128),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_retry_at TIMESTAMPTZ
);

-- 12. Field Agents (Simulated in MVP)
CREATE TABLE IF NOT EXISTS field_agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    phone_number VARCHAR(32),
    expertise_areas JSONB DEFAULT '[]'::jsonb,
    assigned_locations JSONB DEFAULT '[]'::jsonb,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    current_workload INTEGER NOT NULL DEFAULT 0,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE
);

-- 13. Appointments (Site Visits)
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    field_agent_id UUID REFERENCES field_agents(id) ON DELETE SET NULL,
    scheduled_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'scheduled', -- 'scheduled', 'confirmed', 'completed', 'rescheduled', 'cancelled'
    customer_notes TEXT,
    feedback TEXT,
    feedback_rating INTEGER,
    confirmed_at TIMESTAMPTZ,
    reminder_sent_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    cancellation_reason TEXT
);

-- 14. Handover Requests
CREATE TABLE IF NOT EXISTS handover_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    handover_type VARCHAR(64) NOT NULL, -- 'human_request', 'negotiation', 'complaint', 'legal_nri', 'site_visit'
    status VARCHAR(32) NOT NULL DEFAULT 'pending', -- 'pending', 'assigned', 'resolved'
    reason TEXT,
    context_summary TEXT,
    customer_snapshot JSONB DEFAULT '{}'::jsonb,
    assigned_executive VARCHAR(255),
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

-- 15. Consent Records
CREATE TABLE IF NOT EXISTS consent_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    consent_type VARCHAR(64) NOT NULL, -- 'data_processing', 'proactive_followup', 'marketing'
    is_granted BOOLEAN NOT NULL DEFAULT TRUE,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    revocation_reason TEXT
);

-- 16. Uploaded Files
CREATE TABLE IF NOT EXISTS uploaded_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    message_id UUID REFERENCES messages(id) ON DELETE SET NULL,
    file_type VARCHAR(32) NOT NULL, -- 'audio', 'image', 'pdf', 'document'
    wa_media_id VARCHAR(128),
    storage_path VARCHAR(512),
    extracted_text TEXT,
    processing_status VARCHAR(32) NOT NULL DEFAULT 'pending', -- 'pending', 'processed', 'failed'
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
