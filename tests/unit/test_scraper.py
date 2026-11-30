"""Unit tests for property scraping normalization, price parsing, and deduplication."""

import pytest
from scraper.normalize import (
    normalize_city,
    normalize_status,
    normalize_bhk_configs,
    parse_price_info,
    normalize_property_record,
)
from scraper.deduplicate import deduplicate_records, generate_property_key, compute_data_hash


def test_normalize_city():
    """Verify city names are standardized across operating regions."""
    assert normalize_city("bangalore") == "Bengaluru"
    assert normalize_city("chennai") == "Chennai"
    assert normalize_city("madras") == "Chennai"
    assert normalize_city("coimbatore") == "Coimbatore"
    assert normalize_city("hyderabad") == "Hyderabad"
    assert normalize_city(None) == "Unknown"


def test_normalize_status():
    """Verify project status categorization."""
    assert normalize_status("Under Construction") == "ongoing"
    assert normalize_status("Pre-Launch") == "upcoming"
    assert normalize_status("Ready to Occupy") == "completed"
    assert normalize_status("Delisted") == "delisted"


def test_normalize_bhk_configs():
    """Verify BHK configuration extraction."""
    raw = ["2 BHK", "3 BHK Luxury", "2.5 Bedroom", "Villa"]
    configs = normalize_bhk_configs(raw)
    assert "2BHK" in configs
    assert "3BHK" in configs
    assert "Villa" in configs


def test_parse_price_info_verified_vs_unverified():
    """Verify price parser never hallucinates and flags verification accurately."""
    # Verified Lakhs
    price_dict, verified = parse_price_info("Starts from ₹ 65 Lakhs*")
    assert verified is True
    assert price_dict["starting_price_lakhs"] == 65.0

    # Verified Crores
    price_dict, verified = parse_price_info("₹ 1.25 Cr onwards")
    assert verified is True
    assert price_dict["starting_price_lakhs"] == 125.0

    # Unverified / Call for Price
    price_dict, verified = parse_price_info("Price on Request")
    assert verified is False
    assert price_dict["starting_price_lakhs"] is None

    # Empty
    price_dict, verified = parse_price_info(None)
    assert verified is False
    assert price_dict["starting_price_lakhs"] is None


def test_deduplicate_records():
    """Verify duplicate project records are merged accurately without creating dupes."""
    record1 = {
        "project_name": "Casagrand Eden",
        "city": "Chennai",
        "location": "Perumbakkam",
        "pricing": {"starting_price_lakhs": None},
        "pricing_verified": False,
        "amenities": ["Swimming Pool", "Gym"],
        "description": "Short desc",
    }
    record2 = {
        "project_name": "Casagrand Eden",
        "city": "Chennai",
        "location": "Perumbakkam",
        "pricing": {"starting_price_lakhs": 55.0},
        "pricing_verified": True,
        "amenities": ["Clubhouse", "Gym"],
        "description": "Longer and more detailed description of Casagrand Eden",
    }

    merged = deduplicate_records([record1, record2])
    assert len(merged) == 1
    m = merged[0]
    assert m["pricing_verified"] is True
    assert m["pricing"]["starting_price_lakhs"] == 55.0
    assert set(m["amenities"]) == {"Swimming Pool", "Gym", "Clubhouse"}
    assert "Longer and more detailed" in m["description"]
