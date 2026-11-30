"""Integration tests for Phase 9: Follow-up Scheduling, Opt-Out Enforcement, and Worker Dispatch."""

from datetime import datetime, timedelta, timezone
import pytest
from uuid import uuid4
from app.customers.service import CustomerService
from app.database.connection import close_db_pool, init_db_pool
from app.database.repositories.appointment_repo import FollowUpRepository
from app.database.repositories.customer_repo import CustomerRepository
from app.followups.service import FollowUpService
from app.leads.service import LeadService
from app.workers.followup_worker import FollowUpWorker


@pytest.mark.asyncio
async def test_followup_scheduling_and_opt_out_cancellation():
    """Verify follow-up is scheduled according to lead stage and immediately halted on opt-out."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        lead_service = LeadService(pool=pool)
        followup_service = FollowUpService(pool=pool)
        followup_repo = FollowUpRepository(pool=pool)

        test_phone = f"+9187{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Pradeep")

        # Set stage to Exploring
        await lead_service.transition_stage(customer.id, "Exploring", "Started browsing")

        # Schedule follow-up
        followup = await followup_service.evaluate_and_schedule_followup(customer.id)
        assert followup is not None
        assert followup.customer_id == customer.id
        assert followup.status == "pending"
        assert followup.follow_up_type == "exploring_discovery_nurture"

        # Simulate customer replying 'STOP' -> Opt-out
        cancelled_count = await followup_service.handle_opt_out(customer.id, reason="User sent STOP")
        assert cancelled_count >= 1

        # Consent should be revoked
        consent = await followup_repo.check_consent(customer.id)
        assert consent is False

        # Lead stage must be Lost
        stage = await lead_service.get_current_stage(customer.id)
        assert stage == "Lost"

        # Subsequent scheduling attempt must be rejected
        new_followup = await followup_service.evaluate_and_schedule_followup(customer.id)
        assert new_followup is None
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_followup_worker_dispatch_cycle():
    """Verify FollowUpWorker polls due records, respects 24h window, and marks them sent."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        followup_repo = FollowUpRepository(pool=pool)
        customer_repo = CustomerRepository(pool=pool)

        test_phone = f"+9186{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Kavitha")

        # Ensure customer profile is in active stage and consent is granted
        await customer_repo.update_profile(customer.id, {"lead_stage": "Interested", "timezone": "Asia/Kolkata"})
        await followup_repo.set_consent(customer.id, is_granted=True)

        # Insert a due pending follow-up (scheduled 5 minutes ago)
        due_time = datetime.now(timezone.utc) - timedelta(minutes=5)
        item = await followup_repo.schedule_follow_up(
            customer_id=customer.id,
            follow_up_type="interested_inventory_check",
            scheduled_at=due_time,
            message_content="Vanakkam Kavitha! Casagrand pricing update for OMR homes.",
            template_name="casagrand_inventory_check_v1",
        )

        worker = FollowUpWorker(pool=pool)
        results = await worker.run_dispatch_cycle()

        # Find our dispatched item
        matching = [r for r in results if r.follow_up_id == item.id]
        assert len(matching) == 1
        assert matching[0].status == "sent"

        # Verify record in DB is now 'sent'
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT status, sent_at FROM follow_ups WHERE id = $1;", item.id)
            assert row["status"] == "sent"
            assert row["sent_at"] is not None
    finally:
        await close_db_pool()
