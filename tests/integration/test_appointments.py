"""Integration tests for Phase 10: Site Visit Management, Conflicts, and Reminders."""

from datetime import datetime, timedelta, timezone
import pytest
from uuid import uuid4
from app.appointments.service import AppointmentService
from app.customers.service import CustomerService
from app.database.connection import close_db_pool, init_db_pool
from app.database.repositories.appointment_repo import AppointmentRepository
from app.leads.service import LeadService
from app.workers.reminder_worker import ReminderWorker


@pytest.mark.asyncio
async def test_appointment_booking_and_lead_stage_progression():
    """Verify site visit booking assigns simulated agent and transitions stage to 'Site Visit Booked'."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        appt_service = AppointmentService(pool=pool)
        lead_service = LeadService(pool=pool)

        test_phone = f"+9177{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Saravanan")

        # Select a property from database
        async with pool.acquire() as conn:
            prop_row = await conn.fetchrow("SELECT project_name FROM properties LIMIT 1;")
            project_name = prop_row["project_name"] if prop_row else "Casagrand Amor"

        # Book slot for tomorrow 10:30 AM
        slot_time = datetime.now(timezone.utc) + timedelta(days=2)
        res = await appt_service.book_site_visit(
            customer_id=customer.id,
            property_name=project_name,
            scheduled_at=slot_time,
            customer_notes="Interested in 3BHK high floor with park view",
        )

        assert res.status == "confirmed"
        assert res.appointment_id is not None
        assert res.is_simulated is True
        assert res.assigned_agent_name is not None
        assert "Simulated" in res.assigned_agent_name

        # Verify lead stage was progressed to 'Site Visit Booked'
        current_stage = await lead_service.get_current_stage(customer.id)
        assert current_stage == "Site Visit Booked"
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_appointment_conflict_detection_and_alternative_slots():
    """Verify double-booking within ±2 hours is rejected and alternative slots are returned."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        appt_service = AppointmentService(pool=pool)

        test_phone = f"+9176{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Manikandan")

        slot1 = datetime.now(timezone.utc) + timedelta(days=3)
        res1 = await appt_service.book_site_visit(
            customer_id=customer.id,
            property_name="Casagrand Medavakkam",
            scheduled_at=slot1,
        )
        assert res1.status == "confirmed"

        # Try booking a conflicting slot for the same customer 30 minutes later
        slot_conflicting = slot1 + timedelta(minutes=30)
        res2 = await appt_service.book_site_visit(
            customer_id=customer.id,
            property_name="Casagrand Amor",
            scheduled_at=slot_conflicting,
        )

        assert res2.status == "conflict"
        assert len(res2.alternative_slots) >= 1
        assert "already have a scheduled visit" in res2.message
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_appointment_reschedule_and_cancel():
    """Verify appointment rescheduling and cancellation workflows."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        appt_service = AppointmentService(pool=pool)
        appt_repo = AppointmentRepository(pool=pool)

        test_phone = f"+9175{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Nandhini")

        # Book initial visit
        initial_slot = datetime.now(timezone.utc) + timedelta(days=4)
        booked = await appt_service.book_site_visit(
            customer_id=customer.id,
            property_name="Casagrand Amor",
            scheduled_at=initial_slot,
        )
        appt_id = booked.appointment_id

        # 1. Reschedule
        new_slot = initial_slot + timedelta(days=1)
        reschedule_res = await appt_service.reschedule_site_visit(
            appointment_id=appt_id,
            new_scheduled_at=new_slot,
            reason="Work meeting clash",
        )
        assert reschedule_res.status == "rescheduled"

        # Check DB state
        updated_appt = await appt_repo.get_by_id(appt_id)
        assert updated_appt.status == "rescheduled"
        assert updated_appt.reminder_sent_at is None

        # 2. Cancel
        cancel_res = await appt_service.cancel_site_visit(
            appointment_id=appt_id,
            cancellation_reason="Travelling out of town",
        )
        assert cancel_res.status == "cancelled"

        cancelled_appt = await appt_repo.get_by_id(appt_id)
        assert cancelled_appt.status == "cancelled"
        assert cancelled_appt.cancelled_at is not None
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_post_visit_feedback_and_completion():
    """Verify post-visit feedback advances lead stage to 'Site Visit Completed'."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        appt_service = AppointmentService(pool=pool)
        lead_service = LeadService(pool=pool)
        appt_repo = AppointmentRepository(pool=pool)

        test_phone = f"+9174{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Suresh")

        slot = datetime.now(timezone.utc) + timedelta(days=1)
        booked = await appt_service.book_site_visit(
            customer_id=customer.id,
            property_name="Casagrand Amor",
            scheduled_at=slot,
        )

        feedback_res = await appt_service.submit_visit_feedback(
            appointment_id=booked.appointment_id,
            feedback="Loved the community clubhouse and kid's play area.",
            rating=5,
        )
        assert feedback_res.status == "completed"

        # Verify DB updated
        completed_appt = await appt_repo.get_by_id(booked.appointment_id)
        assert completed_appt.status == "completed"
        assert completed_appt.feedback_rating == 5

        # Verify lead stage is 'Site Visit Completed'
        stage = await lead_service.get_current_stage(customer.id)
        assert stage == "Site Visit Completed"
    finally:
        await close_db_pool()


@pytest.mark.asyncio
async def test_24_hour_reminder_worker():
    """Verify ReminderWorker dispatches reminder for visit scheduled within 24h and prevents duplicate."""
    pool = await init_db_pool()
    try:
        cust_service = CustomerService(pool=pool)
        appt_repo = AppointmentRepository(pool=pool)

        test_phone = f"+9173{uuid4().hex[:8]}"
        customer = await cust_service.get_or_create_customer(phone_number=test_phone, name="Aravind")

        # Create appointment scheduled 12 hours from now
        slot_12h = datetime.now(timezone.utc) + timedelta(hours=12)
        async with pool.acquire() as conn:
            prop_row = await conn.fetchrow("SELECT id FROM properties LIMIT 1;")
            prop_id = prop_row["id"]

        appt = await appt_repo.book_appointment(
            customer_id=customer.id,
            property_id=prop_id,
            scheduled_at=slot_12h,
            customer_notes="Please arrange buggy car for elderly parents",
        )

        worker = ReminderWorker(pool=pool)
        dispatched = await worker.run_reminder_cycle()
        assert appt.id in dispatched

        # Verify reminder_sent_at is populated
        updated = await appt_repo.get_by_id(appt.id)
        assert updated.reminder_sent_at is not None

        # Second run immediately after should NOT duplicate send
        second_run = await worker.run_reminder_cycle()
        assert appt.id not in second_run
    finally:
        await close_db_pool()
