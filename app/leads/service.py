"""Lead Lifecycle Service managing the 10-stage state machine and transitions."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg

from app.database.connection import get_db_pool
from app.database.models import CustomerProfile, LeadStage
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.lead_repo import LeadRepository, ShortlistRepository
from app.leads.schemas import QualificationScores

logger = logging.getLogger("casagrand.leads.service")


class LeadService:
    """Manages 10-stage lead lifecycle transitions and qualification state."""

    LIFECYCLE_STAGES: List[str] = [
        "New",
        "Exploring",
        "Interested",
        "Qualified",
        "Shortlisted",
        "Site Visit Booked",
        "Site Visit Completed",
        "Negotiation",
        "Converted",
        "Lost",
    ]

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()

    async def get_current_stage(self, customer_id: UUID) -> str:
        """Fetch current lead stage for customer profile."""
        if not self.pool:
            return "New"
        repo = CustomerRepository(self.pool)
        profile = await repo.get_profile(customer_id)
        return profile.lead_stage if profile else "New"

    async def transition_stage(
        self,
        customer_id: UUID,
        target_stage: str,
        trigger_reason: str,
        qualification_scores: Optional[Dict[str, Any]] = None,
    ) -> Optional[LeadStage]:
        """Atomically transition customer to target stage and append to audit history."""
        if not self.pool:
            return None

        if target_stage not in self.LIFECYCLE_STAGES:
            logger.warning(f"Unknown lead stage '{target_stage}', skipping transition.")
            return None

        lead_repo = LeadRepository(self.pool)
        current_stage = await self.get_current_stage(customer_id)

        if current_stage == target_stage:
            return None  # No change needed

        logger.info(
            f"Transitioning customer {customer_id}: {current_stage} -> {target_stage} "
            f"(Trigger: {trigger_reason})"
        )

        return await lead_repo.record_stage_transition(
            customer_id=customer_id,
            stage=target_stage,
            previous_stage=current_stage,
            trigger_reason=trigger_reason,
            qualification_scores=qualification_scores or {},
        )

    async def evaluate_and_progress_lead(
        self,
        customer_id: UUID,
        incoming_message: str,
        message_count: int = 1,
    ) -> Tuple[str, QualificationScores]:
        """Evaluate customer context, calculate score, and transition to appropriate stage."""
        from app.ai.qualification import LeadQualifier

        if not self.pool:
            scores = LeadQualifier.evaluate_lead(None)
            return "New", scores

        customer_repo = CustomerRepository(self.pool)
        shortlist_repo = ShortlistRepository(self.pool)

        profile = await customer_repo.get_profile(customer_id)
        shortlists = await shortlist_repo.get_customer_shortlist(customer_id, active_only=True)

        current_stage = profile.lead_stage if profile else "New"
        scores = LeadQualifier.evaluate_lead(
            profile=profile,
            message_count=message_count,
            recent_messages=[incoming_message],
        )

        target_stage = current_stage
        reason = "Continuing in current stage"

        msg_lower = incoming_message.lower()

        # Check terminal opt-out
        if any(term in msg_lower for term in ["stop", "unsubscribe", "don't message", "not interested", "dont message"]):
            target_stage = "Lost"
            reason = "Customer explicitly requested to stop / not interested"

        # Check booking / negotiation intent
        elif any(term in msg_lower for term in ["book flat", "booking amount", "token advance", "ready to buy"]):
            target_stage = "Negotiation"
            reason = "Customer discussed booking advance or unit allotment"

        # Check site visit booked
        elif current_stage == "Site Visit Booked":
            target_stage = "Site Visit Booked"

        # Check shortlists
        elif len(shortlists) > 0 and current_stage in ["New", "Exploring", "Interested", "Qualified"]:
            target_stage = "Shortlisted"
            reason = f"Customer has {len(shortlists)} active shortlisted project(s)"

        # Check qualification score
        elif scores.is_qualified and current_stage in ["New", "Exploring", "Interested"]:
            target_stage = "Qualified"
            reason = f"Lead qualification score {scores.total_score}/100 meets threshold"

        # Check interest
        elif any(term in msg_lower for term in ["price", "brochure", "cost", "possession", "amenities", "floor plan"]):
            if current_stage in ["New", "Exploring"]:
                target_stage = "Interested"
                reason = "Customer asked specific project pricing, floor plan, or amenity details"

        elif current_stage == "New":
            target_stage = "Exploring"
            reason = "Customer engaged in property discovery exploration"

        # If a stage transition is warranted, record it
        if target_stage != current_stage:
            await self.transition_stage(
                customer_id=customer_id,
                target_stage=target_stage,
                trigger_reason=reason,
                qualification_scores=scores.model_dump(),
            )

        return target_stage, scores
