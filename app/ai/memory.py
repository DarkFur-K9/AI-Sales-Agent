"""Customer Memory & Context Assembly Manager.

Implements spec §4.3 & §6:
Assembles compact context (~1,500 tokens) combining structured customer profile,
compressed conversation summary, last 5 messages, and active shortlists.
Prevents sending complete chat histories on every turn.
"""

import json
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg

from app.customers.schemas import CustomerContext
from app.customers.service import CustomerService
from app.database.connection import get_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.message_repo import MessageRepository

logger = logging.getLogger("casagrand.ai.memory")


class ContextAssembler:
    """Assembles isolated, compact customer memory for the AI Orchestrator."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()
        self.customer_service = CustomerService(pool=self.pool)

    async def assemble_context(
        self,
        customer_id: UUID,
        phone_number: str,
        name: Optional[str] = None,
        max_recent_messages: int = 5,
    ) -> CustomerContext:
        """Assemble structured context strictly isolated to the customer_id."""
        if not self.pool:
            return CustomerContext(
                customer_id=customer_id,
                phone_number=phone_number,
                name=name,
            )

        customer_repo = CustomerRepository(self.pool)
        message_repo = MessageRepository(self.pool)

        # 1. Fetch Customer & Profile
        customer = await customer_repo.get_by_id(customer_id)
        profile = await customer_repo.get_profile(customer_id)

        # 2. Fetch Recent Messages (last N turns)
        messages = await message_repo.get_recent_messages(customer_id, limit=max_recent_messages)
        formatted_messages = []
        for m in messages:
            role = "user" if m.direction == "inbound" else "assistant"
            if m.content:
                formatted_messages.append({"role": role, "content": m.content})

        # 3. Fetch Active Shortlist
        shortlist_names = await self.customer_service.get_active_shortlist_names(customer_id)

        # 4. Assemble Compact Context
        bhk_pref = None
        if profile and profile.property_config:
            bhk_pref = profile.property_config.get("bhk")

        return CustomerContext(
            customer_id=customer_id,
            phone_number=phone_number,
            name=customer.name if customer else name,
            preferred_language=customer.preferred_language if customer else "English",
            customer_segment=customer.customer_segment if customer else "Residential",
            lead_stage=profile.lead_stage if profile else "New",
            budget=profile.budget if profile else None,
            preferred_locations=profile.preferred_locations if profile else [],
            bhk_preference=bhk_pref,
            property_purpose=profile.property_purpose if profile else None,
            buying_timeline=profile.buying_timeline if profile else None,
            active_shortlist=shortlist_names,
            previous_preferences=profile.previous_preferences if profile else [],
            ai_summary=profile.ai_summary if profile else None,
            recent_messages=formatted_messages,
        )

    @staticmethod
    def format_context_for_prompt(context: CustomerContext) -> str:
        """Format CustomerContext into a structured text snippet for the system prompt."""
        lines = [
            "### Known Customer Context (Persistent Memory):",
            f"- Customer Phone: {context.phone_number}",
        ]
        if context.name:
            lines.append(f"- Customer Name: {context.name}")
        lines.append(f"- Preferred Language: {context.preferred_language}")
        lines.append(f"- Lead Stage: {context.lead_stage}")
        lines.append(f"- Customer Segment: {context.customer_segment}")

        if context.budget:
            min_b = context.budget.get("min")
            max_b = context.budget.get("max")
            if min_b or max_b:
                lines.append(f"- Budget Range: ₹{min_b or 'Any'}L to ₹{max_b or 'Any'}L")

        if context.preferred_locations:
            lines.append(f"- Preferred Locations: {', '.join(context.preferred_locations)}")

        if context.bhk_preference:
            lines.append(f"- Desired Configuration: {context.bhk_preference}")

        if context.buying_timeline:
            lines.append(f"- Purchase Timeline: {context.buying_timeline}")

        if context.active_shortlist:
            lines.append(f"- Currently Shortlisted: {', '.join(context.active_shortlist)}")

        if context.previous_preferences:
            lines.append(f"- Previous (Old) Preferences: {json.dumps(context.previous_preferences)}")

        if context.ai_summary:
            lines.append(f"- Summary of Past Conversations: {context.ai_summary}")

        lines.append(
            "- Memory Instruction: Acknowledge and build on this context without asking the customer to re-state what is already known."
        )

        return "\n".join(lines)
