"""Multi-factor property ranking engine.

Computes weighted scores across budget, location, configuration, amenities,
and lifestyle semantic fit. Configurable weights adapt by customer segment.
"""

from typing import Any, Dict, List, Optional
from app.properties.schemas import PropertyMatchScore


# Default ranking weights (spec §8.2)
DEFAULT_WEIGHTS = {
    "Residential": {
        "budget_fit": 0.30,
        "location_fit": 0.25,
        "config_fit": 0.20,
        "amenity_fit": 0.15,
        "lifestyle_fit": 0.10,
    },
    "Investor": {
        "budget_fit": 0.35,
        "location_fit": 0.30,
        "config_fit": 0.15,
        "amenity_fit": 0.10,
        "lifestyle_fit": 0.10,
    },
    "Family": {
        "budget_fit": 0.25,
        "location_fit": 0.20,
        "config_fit": 0.25,
        "amenity_fit": 0.20,
        "lifestyle_fit": 0.10,
    },
}


class RankingEngine:
    """Ranks property candidates according to explicit customer constraints and semantic fit."""

    @classmethod
    def rank_property(
        cls,
        prop: Dict[str, Any],
        req_city: Optional[str] = None,
        min_budget_lakhs: Optional[float] = None,
        max_budget_lakhs: Optional[float] = None,
        req_bhk: Optional[str] = None,
        req_amenities: Optional[List[str]] = None,
        vector_similarity: float = 0.5,
        customer_segment: str = "Residential",
    ) -> PropertyMatchScore:
        """Compute multi-factor score and explanation for a property."""
        weights = DEFAULT_WEIGHTS.get(customer_segment, DEFAULT_WEIGHTS["Residential"])
        reasons = []
        trade_offs = []

        # 1. Budget Fit Score
        budget_score = 0.8  # baseline for unstated budget
        starting_price = prop.get("pricing", {}).get("starting_price_lakhs")

        if starting_price is not None:
            if max_budget_lakhs:
                if starting_price <= max_budget_lakhs:
                    budget_score = 1.0
                    reasons.append(f"Within your budget limit of ₹{max_budget_lakhs}L (starts at ₹{starting_price}L)")
                elif starting_price <= max_budget_lakhs * 1.15:
                    budget_score = 0.6
                    trade_offs.append(f"Starting price ₹{starting_price}L slightly exceeds your preferred ₹{max_budget_lakhs}L")
                else:
                    budget_score = 0.2
                    trade_offs.append(f"Priced higher at ₹{starting_price}L vs target ₹{max_budget_lakhs}L")
            else:
                budget_score = 1.0
        else:
            reasons.append("Official pricing on request from sales")

        # 2. Location Fit Score
        location_score = 0.7
        prop_city = prop.get("city", "")
        if req_city:
            if req_city.lower() in prop_city.lower():
                location_score = 1.0
                reasons.append(f"Located in your preferred city ({prop_city})")
            else:
                location_score = 0.1
                trade_offs.append(f"Located in {prop_city} instead of {req_city}")

        # 3. Configuration Fit Score (BHK)
        config_score = 0.7
        configs = prop.get("bhk_configs", [])
        if req_bhk:
            if req_bhk in configs:
                config_score = 1.0
                reasons.append(f"Offers your desired {req_bhk} configuration")
            else:
                config_score = 0.3
                trade_offs.append(f"Available configurations: {', '.join(configs)} (no direct {req_bhk})")

        # 4. Amenity Fit Score
        amenity_score = 0.8
        prop_amenities = [a.lower() for a in prop.get("amenities", [])]
        if req_amenities:
            matched = [a for a in req_amenities if any(a.lower() in pa for pa in prop_amenities)]
            if matched:
                amenity_score = min(1.0, len(matched) / len(req_amenities))
                reasons.append(f"Includes requested amenities: {', '.join(matched)}")
            else:
                amenity_score = 0.4
                trade_offs.append("Does not explicitly list all requested amenities")

        # 5. Lifestyle Fit (Vector Cosine Similarity, normalized to [0, 1])
        lifestyle_score = max(0.0, min(1.0, vector_similarity))
        if lifestyle_score > 0.75:
            reasons.append("High match for your lifestyle and community preferences")

        total = (
            budget_score * weights["budget_fit"]
            + location_score * weights["location_fit"]
            + config_score * weights["config_fit"]
            + amenity_score * weights["amenity_fit"]
            + lifestyle_score * weights["lifestyle_fit"]
        )

        return PropertyMatchScore(
            total_score=round(total, 3),
            budget_fit=round(budget_score, 2),
            location_fit=round(location_score, 2),
            config_fit=round(config_score, 2),
            amenity_fit=round(amenity_score, 2),
            lifestyle_fit=round(lifestyle_score, 2),
            match_reasons=reasons,
            trade_offs=trade_offs,
        )
