"""Handover and Exception Escalation Service.

Follows Specification §4.12, §4.13, §8 Phase 11, and Edge Cases §12:
1. Detects & categorizes handover triggers (explicit request, negotiation, complaint, legal/NRI, site visit, post-purchase, low-confidence).
2. Prevents duplicate active handover spam (Edge Case 12.3).
3. Generates structured context summaries and snapshots of customer state.
4. Assigns simulated sales executives honestly (Edge Case 12.4).
5. Ensures customer responses are polite, professional, and NEVER impersonate live humans.
"""

import json
import logging
import random
from typing import Any, Dict, List, Optional
from uuid import UUID

import asyncpg

from app.database.connection import get_db_pool
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.handover_repo import HandoverRepository
from app.handover.schemas import (
    HandoverCreate,
    HandoverResponse,
    HandoverType,
)

logger = logging.getLogger("casagrand.handover.service")

# Simulated Senior Sales Representatives across Casagrand regions
SIMULATED_EXECUTIVES = [
    {"name": "Karthik Subramanian", "role": "Senior Relationship Manager", "region": "Chennai"},
    {"name": "Priya Venkatesh", "role": "Senior Sales Specialist", "region": "Chennai"},
    {"name": "Anand Kulkarni", "role": "Property Advisor", "region": "Bengaluru"},
    {"name": "Rohit Varma", "role": "Investment & Portfolio Consultant", "region": "Hyderabad"},
    {"name": "Senthil Kumar", "role": "Regional Sales Executive", "region": "Coimbatore"},
]


class HandoverService:
    """Service orchestrating customer escalation, callback logging, and post-purchase support."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()
        self.handover_repo = HandoverRepository(self.pool) if self.pool else None
        self.customer_repo = CustomerRepository(self.pool) if self.pool else None

    def detect_handover_trigger(self, message: str) -> Optional[HandoverType]:
        """Classify message intent into a HandoverType trigger if escalation is needed."""
        msg_lower = message.lower().strip()

        # 1. Hostile / Urgent complaints (Edge Case 12.5)
        complaint_keywords = [
            "complaint", "fraud", "cheat", "scam", "sue", "legal action",
            "consumer court", "worst service", "terrible", "harassment",
            "unacceptable", "cheated", "police", "lawyer"
        ]
        if any(kw in msg_lower for kw in complaint_keywords):
            return HandoverType.COMPLAINT

        # 2. Explicit human/call requests (Edge Case 12.1)
        human_keywords = [
            "speak to human", "talk to human", "real person", "call me",
            "sales representative", "agent call", "executive call",
            "speak with executive", "talk to an agent", "human please",
            "customer care number", "connect me to a person", "speak to someone"
        ]
        if any(kw in msg_lower for kw in human_keywords):
            return HandoverType.HUMAN_REQUEST

        # 3. Commercial negotiations / Discount demands (Edge Case 12.2)
        negotiation_keywords = [
            "discount", "negotiate", "best price", "final offer", "reduce price",
            "price cut", "concession", "special rate", "% off", "percent off",
            "waiver", "registration free"
        ]
        if any(kw in msg_lower for kw in negotiation_keywords):
            return HandoverType.NEGOTIATION

        # 4. NRI Legal / FEMA / Taxation advisory (Edge Case 12.6)
        legal_keywords = [
            "fema", "nri taxation", "repatriation", "nre account", "nro account",
            "poa", "power of attorney", "rbi approval", "tds on property"
        ]
        if any(kw in msg_lower for kw in legal_keywords):
            return HandoverType.LEGAL_NRI

        # 5. Post-purchase account-specific questions (Edge Case 12.7, Spec §4.13)
        post_purchase_keywords = [
            "my allotment", "my booking id", "my payment receipt", "my demand note",
            "my account statement", "refund my token", "cancel my booking"
        ]
        if any(kw in msg_lower for kw in post_purchase_keywords):
            return HandoverType.POST_PURCHASE

        return None

    async def assemble_context_snapshot(self, customer_id: UUID) -> Dict[str, Any]:
        """Build structured customer snapshot for handover context."""
        snapshot: Dict[str, Any] = {
            "customer_id": str(customer_id),
            "profile": {},
            "lead_stage": "Unknown",
            "shortlists": [],
        }

        if not self.pool:
            return snapshot

        try:
            # 1. Profile
            if self.customer_repo:
                profile_row = await self.customer_repo.get_profile(customer_id)
                if profile_row:
                    snapshot["profile"] = {
                        "budget": getattr(profile_row, "budget", None),
                        "locations": getattr(profile_row, "preferred_locations", None),
                        "config": getattr(profile_row, "property_config", None),
                        "summary": getattr(profile_row, "ai_summary", None),
                    }

            # 2. Latest Lead Stage
            async with self.pool.acquire() as conn:
                stage_row = await conn.fetchrow(
                    "SELECT current_stage FROM lead_stages WHERE customer_id = $1 ORDER BY changed_at DESC LIMIT 1;",
                    customer_id,
                )
                if stage_row:
                    snapshot["lead_stage"] = stage_row["current_stage"]

                # 3. Active shortlists
                shortlist_rows = await conn.fetch(
                    """
                    SELECT p.project_name, p.city, p.location
                    FROM shortlists s
                    JOIN properties p ON s.property_id = p.id
                    WHERE s.customer_id = $1 AND s.is_active = TRUE
                    LIMIT 5;
                    """,
                    customer_id,
                )
                snapshot["shortlists"] = [
                    f"{r['project_name']} ({r['location']}, {r['city']})"
                    for r in shortlist_rows
                ]
        except Exception as e:
            logger.warning("Error assembling customer snapshot for handover: %s", e)

        return snapshot

    async def process_handover(
        self,
        customer_id: UUID,
        handover_type: HandoverType,
        reason: Optional[str] = None,
        urgency: str = "medium",
        additional_notes: Optional[str] = None,
    ) -> HandoverResponse:
        """Process customer handover request with duplicate protection and honest notification."""
        # 1. Edge Case 12.3: Check if an active (pending/assigned) handover already exists
        if self.handover_repo:
            existing = await self.handover_repo.get_active_handover(customer_id, handover_type.value)
            if existing:
                logger.info(
                    "Customer %s already has active %s handover request %s",
                    customer_id,
                    handover_type.value,
                    existing["id"],
                )
                return HandoverResponse(
                    success=True,
                    handover_id=existing["id"],
                    status=existing["status"],
                    is_simulated=existing["is_simulated"],
                    is_duplicate=True,
                    assigned_executive=existing.get("assigned_executive"),
                    message=(
                        "Your request has already been recorded and is currently in our queue. "
                        "A Casagrand property consultant will connect with you soon. "
                        "Thank you for your patience!"
                    ),
                )

        # 2. Select simulated executive
        exec_choice = random.choice(SIMULATED_EXECUTIVES)
        assigned_exec = f"{exec_choice['name']} ({exec_choice['role']} - {exec_choice['region']})"

        # 3. Assemble customer context snapshot
        snapshot = await self.assemble_context_snapshot(customer_id)
        context_summary = (
            f"Handover Type: {handover_type.value.upper()} | Urgency: {urgency.upper()}\n"
            f"Reason: {reason or 'General customer enquiry'}\n"
            f"Notes: {additional_notes or 'None'}\n"
            f"Current Lead Stage: {snapshot.get('lead_stage')}\n"
            f"Shortlisted Projects: {', '.join(snapshot.get('shortlists', [])) or 'None'}\n"
            f"AI Memory Profile: {snapshot.get('profile', {}).get('summary') or 'New conversation'}"
        )

        handover_id = None
        if self.handover_repo:
            try:
                record = await self.handover_repo.create_handover(
                    customer_id=customer_id,
                    handover_type=handover_type.value,
                    reason=reason or handover_type.value,
                    context_summary=context_summary,
                    customer_snapshot=snapshot,
                    assigned_executive=assigned_exec,
                    is_simulated=True,
                )
                handover_id = record["id"]
            except Exception as e:
                logger.error("Failed to store handover request in database: %s", e)

        # 4. Craft honest response based on handover type (Edge Cases 12.1, 12.2, 12.4, 12.5, 12.6, 12.7)
        if handover_type == HandoverType.COMPLAINT:
            user_msg = (
                "I understand your concern and sincerely apologize for the inconvenience. "
                "I have escalated this issue directly to our customer relationship team. "
                "A senior representative has been assigned to review your conversation and assist you."
            )
        elif handover_type == HandoverType.NEGOTIATION:
            user_msg = (
                "Commercial pricing and special discount discussions are handled directly by our sales management team. "
                "I have logged your request and interest. "
                "A Casagrand sales consultant will connect with you to discuss the best possible options."
            )
        elif handover_type == HandoverType.LEGAL_NRI:
            user_msg = (
                "For specialized NRI guidelines, FEMA regulations, and legal property documentation, "
                "our dedicated NRI property advisory desk will be pleased to assist you. "
                "I have registered your enquiry for a consultation."
            )
        elif handover_type == HandoverType.POST_PURCHASE:
            user_msg = (
                "For account-specific information such as payment milestones, demand notes, and formal booking files, "
                "our post-sales customer care desk can assist you with your registered booking credentials. "
                "I have noted your request for our support team."
            )
        else:
            # General human callback request (Edge Case 12.1 & 12.4)
            user_msg = (
                "I have logged your request for a call back. "
                "A Casagrand sales consultant will review your property requirements and connect with you shortly. "
                "Please let me know if you would like to explore any other projects in the meantime!"
            )

        return HandoverResponse(
            success=True,
            handover_id=handover_id,
            status="pending",
            is_simulated=True,
            message=user_msg,
            assigned_executive=assigned_exec,
            is_duplicate=False,
        )
