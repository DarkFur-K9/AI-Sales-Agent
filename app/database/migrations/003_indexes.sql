-- Migration 003: Performance-Critical & Isolation Indexes

-- Performance & Isolation Indexes
CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers(phone_number);
CREATE INDEX IF NOT EXISTS idx_customer_profiles_customer ON customer_profiles(customer_id);

CREATE INDEX IF NOT EXISTS idx_conversations_customer ON conversations(customer_id, last_message_at DESC);

CREATE INDEX IF NOT EXISTS idx_messages_customer_id ON messages(customer_id);
CREATE INDEX IF NOT EXISTS idx_messages_wa_message_id ON messages(wa_message_id);
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_status ON messages(processing_status) WHERE processing_status = 'pending_retry';

CREATE INDEX IF NOT EXISTS idx_properties_city_status ON properties(city, project_status);
CREATE INDEX IF NOT EXISTS idx_properties_category ON properties(category);

CREATE INDEX IF NOT EXISTS idx_property_amenities_prop ON property_amenities(property_id);
CREATE INDEX IF NOT EXISTS idx_property_media_prop ON property_media(property_id);
CREATE INDEX IF NOT EXISTS idx_property_sources_prop ON property_sources(property_id);

CREATE INDEX IF NOT EXISTS idx_shortlists_customer ON shortlists(customer_id, is_active);
CREATE INDEX IF NOT EXISTS idx_lead_stages_customer ON lead_stages(customer_id, changed_at DESC);

CREATE INDEX IF NOT EXISTS idx_followups_scheduled ON follow_ups(status, scheduled_at) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_appointments_scheduled ON appointments(scheduled_at, status);
CREATE INDEX IF NOT EXISTS idx_appointments_agent ON appointments(field_agent_id, scheduled_at);

CREATE INDEX IF NOT EXISTS idx_handover_status ON handover_requests(status) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_consent_customer ON consent_records(customer_id, consent_type);
CREATE INDEX IF NOT EXISTS idx_uploaded_files_customer ON uploaded_files(customer_id);

-- HNSW Vector Index on embeddings (cosine similarity)
CREATE INDEX IF NOT EXISTS idx_property_embeddings_hnsw ON property_embeddings
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
