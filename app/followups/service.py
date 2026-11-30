"""Follow-up Service managing scheduling, opt-out enforcement, and weekly quota limits."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID
import asyncpg

from app.database.connection import get_db_pool
from app.database.models import FollowUp
from app.database.repositories.appointment_repo import FollowUpRepository
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.lead_repo import ShortlistRepository
from app.followups.rules import (
    MAX_PROACTIVE_PER_WEEK,
    STAGE_FOLLOWUP_RULES,
    compute_scheduled_send_time,
)

logger = logging.getLogger("casagrand.followups.service")


class FollowUpService:
    """Manages rule-based follow-up scheduling, consent checks, and throttling."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()

    async def evaluate_and_schedule_followup(
        self,
        customer_id: UUID,
    ) -> Optional[FollowUp]:
        """Evaluate customer stage, check consent & quota, and schedule next follow-up."""
        if not self.pool:
            return None

        followup_repo = FollowUpRepository(self.pool)
        customer_repo = CustomerRepository(self.pool)
        shortlist_repo = ShortlistRepository(self.pool)

        # 1. Consent Check (opt-out compliance)
        has_consent = await followup_repo.check_consent(customer_id)
        if not has_consent:
            logger.info(f"Skipping follow-up for customer {customer_id}: Consent not granted or revoked.")
            return None

        # 2. Lead stage & Profile Check
        profile = await customer_repo.get_profile(customer_id)
        if not profile or profile.lead_stage in ["Lost", "Converted", "Negotiation"]:
            logger.info(f"No automated follow-up for stage '{profile.lead_stage if profile else 'Unknown'}'.")
            return None

        # 3. Weekly Limit Check (Max 2 proactive messages/week)
        sent_this_week = await followup_repo.count_sent_in_last_days(customer_id, days=7)
        if sent_this_week >= MAX_PROACTIVE_PER_WEEK:
            logger.info(f"Customer {customer_id} reached weekly proactive message limit ({sent_this_week}/{MAX_PROACTIVE_PER_WEEK}).")
            return None

        rule = STAGE_FOLLOWUP_RULES.get(profile.lead_stage)
        if not rule:
            return None

        # 4. Cancel any pre-existing pending follow-ups for this customer
        await followup_repo.cancel_pending_for_customer(customer_id)

        # 5. Compute scheduled send time respecting NRI/customer timezone window
        customer_tz = getattr(profile, "timezone", "Asia/Kolkata") or "Asia/Kolkata"
        scheduled_at = compute_scheduled_send_time(
            delay_hours=rule.delay_hours,
            customer_timezone=customer_tz,
        )

        # 6. Personalize message content based on profile & shortlists
        shortlists = await shortlist_repo.get_customer_shortlist(customer_id, active_only=True)
        locations = profile.preferred_locations or ["Chennai"]
        primary_location = locations[0] if locations else "Chennai"

        if rule.stage == "Shortlisted" and shortlists:
            message_content = (
                f"Vanakkam! Hope you are doing well. We noticed you shortlisted your favorite Casagrand home. "
                f"Would you like us to share the latest floor plans or schedule a personalized walkthrough?"
            )
        elif rule.stage == "Qualified":
            message_content = (
                f"Vanakkam! New weekend site visit slots are available for our premium projects in {primary_location}. "
                f"Can we reserve a priority slot for you this Saturday or Sunday?"
            )
        elif rule.stage == "Interested":
            message_content = (
                f"Vanakkam! Sharing an update on Casagrand homes in {primary_location} matching your requirements. "
                f"Would you like to review the complete pricing breakdown?"
            )
        else:
            message_content = (
                f"Vanakkam! We're here to assist with your property search in {primary_location}. "
                f"Would you like to explore our newly launched communities?"
            )

        logger.info(f"Scheduling '{rule.rule_name}' for customer {customer_id} at {scheduled_at} UTC.")
        return await followup_repo.schedule_follow_up(
            customer_id=customer_id,
            follow_up_type=rule.rule_name,
            scheduled_at=scheduled_at,
            message_content=message_content,
            template_name=rule.template_name,
        )

    async def handle_opt_out(self, customer_id: UUID, reason: str = "Customer requested STOP") -> int:
        """Handle customer opt-out: revoke consent, cancel pending follow-ups, and mark lead Lost."""
        if not self.pool:
            return 0

        followup_repo = FollowUpRepository(self.pool)
        customer_repo = CustomerRepository(self.pool)

        # 1. Revoke consent in consent_records
        await followup_repo.set_consent(
            customer_id=customer_id,
            is_granted=False,
            revocation_reason=reason,
        )

        # 2. Cancel all pending follow-ups
        cancelled_count = await followup_repo.cancel_pending_for_customer(customer_id)

        # 3. Update customer profile to Lost
        await customer_repo.update_profile(customer_id, {"lead_stage": "Lost"})
        logger.info(f"Opt-out processed for customer {customer_id}: cancelled {cancelled_count} pending follow-up(s).")
        return cancelled_count

    async def handle_opt_in(self, customer_id: UUID) -> None:
        """Restore customer consent."""
        if not self.pool:
            return
        followup_repo = FollowUpRepository(self.pool)
        await followup_repo.set_consent(customer_id=customer_id, is_granted=True)
        logger.info(f"Consent restored for customer {customer_id}.")
