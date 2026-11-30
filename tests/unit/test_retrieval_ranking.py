"""Unit and integration tests for Phase 4: Local embeddings, TTL cache, and ranking engine."""

import time
import pytest
from uuid import uuid4
from app.ai.embeddings import generate_embedding, build_property_embedding_text
from app.ai.recommendations import RankingEngine
from app.properties.schemas import PropertyFilterRequest
from app.properties.service import PropertyService
from app.utils.cache import TTLCache


def test_ttl_cache_expiration():
    """Verify in-memory TTL cache stores and expires items correctly."""
    cache = TTLCache(default_ttl_seconds=1)
    cache.set("key1", "value1", ttl_seconds=1)
    assert cache.get("key1") == "value1"
    time.sleep(1.1)
    assert cache.get("key1") is None


def test_fastembed_local_embeddings():
    """Verify local FastEmbed ONNX model produces 384-dimensional dense vectors."""
    text = "Casagrand Eden luxury 2BHK and 3BHK apartments in OMR Chennai with clubhouse"
    vector = generate_embedding(text)
    assert isinstance(vector, list)
    assert len(vector) == 384
    assert all(isinstance(v, float) for v in vector)


def test_ranking_engine_budget_and_location():
    """Verify ranking engine scores budget, location, configuration, and trade-offs correctly."""
    prop_in_budget = {
        "project_name": "Casagrand Eden",
        "city": "Chennai",
        "location": "Perumbakkam",
        "category": "Residential",
        "bhk_configs": ["2BHK", "3BHK"],
        "pricing": {"starting_price_lakhs": 55.0},
        "amenities": ["Swimming Pool", "Gym"],
    }

    score_match = RankingEngine.rank_property(
        prop=prop_in_budget,
        req_city="Chennai",
        max_budget_lakhs=60.0,
        req_bhk="2BHK",
        req_amenities=["Gym"],
        vector_similarity=0.85,
        customer_segment="Residential",
    )

    assert score_match.budget_fit == 1.0
    assert score_match.location_fit == 1.0
    assert score_match.config_fit == 1.0
    assert score_match.total_score > 0.8
    assert len(score_match.trade_offs) == 0

    # Test out of budget property
    prop_over_budget = {
        "project_name": "Casagrand Luxus",
        "city": "Chennai",
        "location": "Anna Nagar",
        "category": "Residential",
        "bhk_configs": ["4BHK"],
        "pricing": {"starting_price_lakhs": 150.0},
        "amenities": ["Gym"],
    }
    score_over = RankingEngine.rank_property(
        prop=prop_over_budget,
        req_city="Chennai",
        max_budget_lakhs=60.0,
        req_bhk="2BHK",
        vector_similarity=0.4,
        customer_segment="Residential",
    )
    assert score_over.budget_fit < 0.5
    assert score_over.config_fit < 0.5
    assert any("exceeds" in t.lower() or "higher" in t.lower() for t in score_over.trade_offs)
