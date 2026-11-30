"""Customer Service managing customer identification, profile updates, and preference evolution."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg

from app.database.connection import get_db_pool
from app.database.models import Customer, CustomerProfile
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.lead_repo import ShortlistRepository

logger = logging.getLogger("casagrand.customers.service")


class CustomerService:
    """Business service for customer profiles and persistent memory."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()

    async def get_or_create_customer(self, phone_number: str, name: Optional[str] = None) -> Customer:
        """Retrieve customer by unique WhatsApp phone number or create a new profile."""
        if not self.pool:
            raise RuntimeError("Database connection pool is not available.")
        repo = CustomerRepository(self.pool)
        return await repo.get_or_create_by_phone(phone_number=phone_number, name=name)

    async def get_profile(self, customer_id: UUID) -> Optional[CustomerProfile]:
        """Fetch customer profile with strict customer isolation."""
        if not self.pool:
            return None
        repo = CustomerRepository(self.pool)
        return await repo.get_profile(customer_id)

    async def update_preferences_with_evolution(
        self,
        customer_id: UUID,
        new_preferences: Dict[str, Any],
    ) -> Optional[CustomerProfile]:
        """Update customer preferences and track historical changes in previous_preferences.

        If a customer previously requested 2BHK and now asks for 3BHK, or changes
        budget from 50L to 80L, previous preferences are archived.
        """
        if not self.pool:
            return None

        repo = CustomerRepository(self.pool)
        current_profile = await repo.get_profile(customer_id)
        if not current_profile:
            return None

        # Detect changes to track in previous_preferences
        updates: Dict[str, Any] = {}
        previous_prefs = list(current_profile.previous_preferences or [])

        # Budget evolution
        if "budget_min_lakhs" in new_preferences or "budget_max_lakhs" in new_preferences:
            old_budget = current_profile.budget or {}
            new_budget = {
                "min": new_preferences.get("budget_min_lakhs", old_budget.get("min")),
                "max": new_preferences.get("budget_max_lakhs", old_budget.get("max")),
            }
            if old_budget and old_budget != new_budget:
                previous_prefs.append({
                    "field": "budget",
                    "old_value": old_budget,
                    "updated_at": str(current_profile.updated_at),
                })
            updates["budget"] = new_budget

        # Locations evolution
        if "preferred_locations" in new_preferences:
            old_locs = current_profile.preferred_locations or []
            new_locs = new_preferences["preferred_locations"]
            if old_locs and set(old_locs) != set(new_locs):
                previous_prefs.append({
                    "field": "preferred_locations",
                    "old_value": old_locs,
                    "updated_at": str(current_profile.updated_at),
                })
            updates["preferred_locations"] = new_locs

        # BHK configuration evolution
        if "bhk_preference" in new_preferences:
            old_cfg = current_profile.property_config or {}
            new_cfg = {"bhk": new_preferences["bhk_preference"]}
            if old_cfg and old_cfg.get("bhk") != new_preferences["bhk_preference"]:
                previous_prefs.append({
                    "field": "bhk_preference",
                    "old_value": old_cfg.get("bhk"),
                    "updated_at": str(current_profile.updated_at),
                })
            updates["property_config"] = new_cfg

        # Simple attributes
        if "property_purpose" in new_preferences:
            updates["property_purpose"] = new_preferences["property_purpose"]
        if "buying_timeline" in new_preferences:
            updates["buying_timeline"] = new_preferences["buying_timeline"]
        if "lead_stage" in new_preferences:
            updates["lead_stage"] = new_preferences["lead_stage"]
        if "ai_summary" in new_preferences:
            updates["ai_summary"] = new_preferences["ai_summary"]

        # Keep current_preferences synchronized
        current_prefs = dict(current_profile.current_preferences or {})
        for k, v in new_preferences.items():
            if v is not None:
                current_prefs[k] = v
        updates["current_preferences"] = current_prefs

        updates["previous_preferences"] = previous_prefs[-10:]  # keep last 10 snapshots

        return await repo.update_profile(customer_id, updates)

    async def get_active_shortlist_names(self, customer_id: UUID) -> List[str]:
        """Fetch names of currently shortlisted properties for customer."""
        if not self.pool:
            return []
        repo = ShortlistRepository(self.pool)
        shortlists = await repo.get_customer_shortlist(customer_id, active_only=True)
        if not shortlists:
            return []

        # Resolve project names
        property_ids = [s.property_id for s in shortlists]
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT project_name FROM properties WHERE id = ANY($1);",
                property_ids
            )
            return [r["project_name"] for r in rows]

    async def add_property_to_shortlist(
        self, customer_id: UUID, property_id: UUID, reason: Optional[str] = None
    ):
        """Add property to customer's active shortlist."""
        if not self.pool:
            return None
        repo = ShortlistRepository(self.pool)
        return await repo.add_to_shortlist(customer_id, property_id, reason=reason)
