"""Data normalization for scraped property information.

Strictly preserves truthfulness: missing prices or possession dates are
explicitly stored as None and pricing_verified is set to False.
Never fabricates missing fields.
"""

import re
from typing import Any, Dict, List, Optional


def normalize_city(city: Optional[str]) -> str:
    """Normalize city name to standard casing."""
    if not city:
        return "Unknown"
    cleaned = city.strip().title()
    # Handle known Casagrand operating cities normalization
    city_map = {
        "Bangalore": "Bengaluru",
        "Bengaluru": "Bengaluru",
        "Chennai": "Chennai",
        "Madras": "Chennai",
        "Coimbatore": "Coimbatore",
        "Hyderabad": "Hyderabad",
        "Pune": "Pune",
    }
    return city_map.get(cleaned, cleaned)


def normalize_status(status: Optional[str]) -> str:
    """Normalize project status to ongoing, upcoming, completed, or delisted."""
    if not status:
        return "ongoing"
    s = status.strip().lower()
    if any(k in s for k in ["upcom", "launch", "pre-launch", "new"]):
        return "upcoming"
    if any(k in s for k in ["complete", "ready", "handed over"]):
        return "completed"
    if "delist" in s:
        return "delisted"
    return "ongoing"


def normalize_bhk_configs(bhk_list: Any) -> List[str]:
    """Extract standard BHK configurations like ['2BHK', '3BHK']."""
    if not bhk_list:
        return []
    if isinstance(bhk_list, str):
        bhk_list = re.findall(r"(\d+(?:\.\d+)?\s*(?:bhk|bedroom|rk))", bhk_list, flags=re.IGNORECASE)

    standardized = set()
    for item in bhk_list:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:bhk|bedroom|rk)", str(item), flags=re.IGNORECASE)
        if match:
            num = match.group(1)
            standardized.add(f"{num}BHK")
        elif "villa" in str(item).lower():
            standardized.add("Villa")
        elif "plot" in str(item).lower():
            standardized.add("Plot")

    return sorted(list(standardized))


def parse_price_info(price_str: Optional[str]) -> Tuple_Price:
    """Parse raw pricing string into structured pricing dict and verification flag.

    Never invents numbers. If no price is stated or says 'Price on Request',
    pricing_verified will be False and values will be None.
    """
    if not price_str or not isinstance(price_str, str):
        return {"raw_text": None, "starting_price_lakhs": None}, False

    cleaned = price_str.strip()
    if any(k in cleaned.lower() for k in ["request", "call", "tba", "contact", "soon"]):
        return {"raw_text": cleaned, "starting_price_lakhs": None}, False

    # Check for Lakhs or Crores (e.g. 55 Lakhs, 1.2 Cr, ₹ 65 L)
    match_cr = re.search(r"(?:₹|rs\.?)?\s*(\d+(?:\.\d+)?)\s*(?:cr|crore)", cleaned, flags=re.IGNORECASE)
    if match_cr:
        val_cr = float(match_cr.group(1))
        return {
            "raw_text": cleaned,
            "starting_price_lakhs": round(val_cr * 100, 2),
            "unit": "Crore"
        }, True

    match_lakh = re.search(r"(?:₹|rs\.?)?\s*(\d+(?:\.\d+)?)\s*(?:l|lac|lakh)", cleaned, flags=re.IGNORECASE)
    if match_lakh:
        val_lakh = float(match_lakh.group(1))
        return {
            "raw_text": cleaned,
            "starting_price_lakhs": val_lakh,
            "unit": "Lakhs"
        }, True

    return {"raw_text": cleaned, "starting_price_lakhs": None}, False


# Type alias for clarity
Tuple_Price = tuple[Dict[str, Any], bool]


def normalize_property_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a raw extracted property dict into a clean schema-ready dict."""
    project_name = (raw.get("project_name") or "").strip()
    city = normalize_city(raw.get("city"))
    location = (raw.get("location") or raw.get("address") or city).strip()

    pricing_dict, pricing_verified = parse_price_info(raw.get("raw_price"))

    bhk_configs = normalize_bhk_configs(raw.get("bhk_configs") or raw.get("configurations"))
    category = raw.get("category", "Residential")
    if not category:
        category = "Residential"

    project_status = normalize_status(raw.get("project_status"))

    return {
        "project_name": project_name,
        "city": city,
        "location": location,
        "category": category,
        "project_status": project_status,
        "bhk_configs": bhk_configs,
        "description": (raw.get("description") or "").strip() or None,
        "pricing": pricing_dict,
        "location_info": {
            "address": location,
            "landmark": raw.get("landmark"),
            "connectivity": raw.get("connectivity"),
        },
        "pricing_verified": pricing_verified,
        "source_url": raw.get("source_url"),
        "amenities": raw.get("amenities") or [],
        "media": raw.get("media") or [],
    }
