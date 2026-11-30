"""Follow-up Dispatcher Worker polling pending jobs and sending compliant WhatsApp messages."""

import asyncio
from datetime import datetime, timezone
import logging
from typing import List, Optional
from uuid import uuid4
import asyncpg

from app.database.connection import get_db_pool
from app.database.models import FollowUp
from app.database.repositories.appointment_repo import FollowUpRepository
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.message_repo import MessageRepository
from app.followups.rules import (
    MAX_PROACTIVE_PER_WEEK,
    is_within_permitted_send_window,
)
from app.followups.schemas import FollowUpDispatchResult
from app.whatsapp.client import WhatsAppClient

logger = logging.getLogger("casagrand.workers.followup")


class FollowUpWorker:
    """Worker polling pending follow-up records and dispatching them with WhatsApp policy compliance."""

    def __init__(
        self,
        pool: Optional[asyncpg.Pool] = None,
        whatsapp_client: Optional[WhatsAppClient] = None,
    ):
        self.pool = pool or get_db_pool()
        self.client = whatsapp_client or WhatsAppClient()

    async def run_dispatch_cycle(self) -> List[FollowUpDispatchResult]:
        """Poll pending follow-ups ready to send and process them with safety guardrails."""
        if not self.pool:
            return []

        followup_repo = FollowUpRepository(self.pool)
        customer_repo = CustomerRepository(self.pool)
        message_repo = MessageRepository(self.pool)

        now_utc = datetime.now(timezone.utc)
        pending = await followup_repo.get_pending_follow_ups(before_time=now_utc, limit=50)

        results: List[FollowUpDispatchResult] = []

        for item in pending:
            customer = await customer_repo.get_by_id(item.customer_id)
            profile = await customer_repo.get_profile(item.customer_id)

            if not customer:
                logger.warning(f"Customer {item.customer_id} not found for follow-up {item.id}; skipping.")
                continue

            # 1. Opt-out / Consent Guardrail
            has_consent = await followup_repo.check_consent(item.customer_id)
            if not has_consent or (profile and profile.lead_stage == "Lost"):
                await followup_repo.cancel_pending_for_customer(item.customer_id)
                results.append(FollowUpDispatchResult(
                    follow_up_id=item.id,
                    customer_id=item.customer_id,
                    status="cancelled",
                    reason="Customer opted out or revoked consent",
                ))
                continue

            # 2. Weekly Message Quota Check (Max 2 proactive/week)
            sent_this_week = await followup_repo.count_sent_in_last_days(item.customer_id, days=7)
            if sent_this_week >= MAX_PROACTIVE_PER_WEEK:
                results.append(FollowUpDispatchResult(
                    follow_up_id=item.id,
                    customer_id=item.customer_id,
                    status="skipped",
                    reason=f"Weekly cap reached ({sent_this_week}/{MAX_PROACTIVE_PER_WEEK})",
                ))
                continue

            # 3. NRI Timezone Send Window Check
            cust_tz = getattr(profile, "timezone", "Asia/Kolkata") or "Asia/Kolkata"
            if not is_within_permitted_send_window(now_utc, customer_timezone=cust_tz):
                results.append(FollowUpDispatchResult(
                    follow_up_id=item.id,
                    customer_id=item.customer_id,
                    status="skipped",
                    reason=f"Outside permitted send window in {cust_tz}",
                ))
                continue

            # 4. WhatsApp 24-Hour Customer Service Window Evaluation
            last_contact = customer.last_contact_at
            if last_contact.tzinfo is None:
                last_contact = last_contact.replace(tzinfo=timezone.utc)

            time_since_contact = now_utc - last_contact
            is_outside_24h = time_since_contact.total_seconds() > (24 * 3600)

            send_success = False
            used_template = False

            if is_outside_24h and item.template_name:
                # Outside 24h: Must send Meta pre-approved WhatsApp Template
                logger.info(
                    f"Outside 24h window for {customer.phone_number} "
                    f"({time_since_contact.total_seconds() / 3600:.1f}h ago). Dispatching template '{item.template_name}'."
                )
                res = await self.client.send_template(
                    to_phone=customer.phone_number,
                    template_name=item.template_name,
                )
                send_success = not res.get("error")
                used_template = True
            else:
                # Within 24h: Conversational dynamic message
                content = item.message_content or "Vanakkam! Casagrand sales assistant checking in."
                res = await self.client.send_text_message(
                    to_phone=customer.phone_number,
                    text=content,
                )
                send_success = not res.get("error")

            if send_success:
                await followup_repo.mark_as_sent(item.id)
                # Record outbound message in message history
                await message_repo.save_message(
                    customer_id=customer.id,
                    wa_message_id=f"followup_{uuid4()}",
                    direction="outbound",
                    content=item.message_content or f"Template: {item.template_name}",
                    metadata={"follow_up_id": str(item.id), "is_template": used_template},
                )
                results.append(FollowUpDispatchResult(
                    follow_up_id=item.id,
                    customer_id=item.customer_id,
                    status="sent",
                    dispatched_at=now_utc,
                    is_template=used_template,
                ))
            else:
                results.append(FollowUpDispatchResult(
                    follow_up_id=item.id,
                    customer_id=item.customer_id,
                    status="failed",
                    reason=res.get("error", "Failed to deliver WhatsApp message"),
                ))

        return results

    async def start_worker_loop(self, poll_interval_seconds: int = 60, stop_event: Optional[asyncio.Event] = None):
        """Continuous async worker loop for background execution."""
        logger.info(f"Starting Follow-up Worker polling every {poll_interval_seconds}s...")
        while not (stop_event and stop_event.is_set()):
            try:
                results = await self.run_dispatch_cycle()
                if results:
                    sent_count = sum(1 for r in results if r.status == "sent")
                    logger.info(f"FollowUpWorker cycle: {len(results)} evaluated, {sent_count} dispatched.")
            except Exception as e:
                logger.error(f"Error in FollowUpWorker cycle: {e}")

            try:
                await asyncio.sleep(poll_interval_seconds)
            except asyncio.CancelledError:
                break
