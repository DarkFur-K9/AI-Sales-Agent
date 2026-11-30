"""Deduplication and change detection module.

Computes unique fingerprints to merge duplicate sources and avoid
redundant database updates and re-embeddings.
"""

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple


def generate_property_key(project_name: str, city: str, location: str) -> str:
    """Generate normalized composite key (project_name, city, location)."""
    norm_name = "".join(e for e in project_name.lower() if e.isalnum())
    norm_city = "".join(e for e in city.lower() if e.isalnum())
    norm_loc = "".join(e for e in location.lower() if e.isalnum())
    return f"{norm_name}:{norm_city}:{norm_loc}"


def compute_data_hash(data: Dict[str, Any]) -> str:
    """Compute SHA-256 fingerprint of property data payload."""
    serialized = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def deduplicate_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate records by composite key, merging amenities and media."""
    indexed: Dict[str, Dict[str, Any]] = {}

    for record in records:
        name = record.get("project_name", "")
        city = record.get("city", "")
        loc = record.get("location", "")
        if not name:
            continue

        key = generate_property_key(name, city, loc)
        if key not in indexed:
            indexed[key] = record
        else:
            # Merge amenities and media
            existing = indexed[key]
            existing_amenities = set(existing.get("amenities", []))
            new_amenities = set(record.get("amenities", []))
            existing["amenities"] = sorted(list(existing_amenities.union(new_amenities)))

            # If existing has unverified price but new has verified price, prefer verified
            if not existing.get("pricing_verified") and record.get("pricing_verified"):
                existing["pricing"] = record.get("pricing")
                existing["pricing_verified"] = True

            # Merge description if existing is shorter
            if len(record.get("description") or "") > len(existing.get("description") or ""):
                existing["description"] = record.get("description")

    return list(indexed.values())
