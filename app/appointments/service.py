"""Appointment Service managing site visit bookings, conflict checks, and simulated agent assignments."""

from datetime import datetime, timedelta, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo
import asyncpg

from app.appointments.schemas import (
    AppointmentResult,
    BookAppointmentRequest,
    CancelAppointmentRequest,
    PostVisitFeedbackRequest,
    RescheduleAppointmentRequest,
)
from app.database.connection import get_db_pool
from app.database.models import Appointment
from app.database.repositories.appointment_repo import AppointmentRepository
from app.leads.service import LeadService

logger = logging.getLogger("casagrand.appointments.service")


class AppointmentService:
    """Manages site visit scheduling, conflict prevention, simulated agent assignment, and feedback."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()
        self.lead_service = LeadService(pool=self.pool)

    @staticmethod
    def parse_natural_slot(date_str: str, time_str: Optional[str] = None) -> datetime:
        """Parse natural language date/time into timezone-aware UTC datetime."""
        now = datetime.now(timezone.utc)
        ist_now = now.astimezone(ZoneInfo("Asia/Kolkata"))

        date_lower = date_str.lower()
        target_date = ist_now.date()

        if "tomorrow" in date_lower:
            target_date = ist_now.date() + timedelta(days=1)
        elif "day after" in date_lower:
            target_date = ist_now.date() + timedelta(days=2)
        elif "saturday" in date_lower:
            days_ahead = (5 - ist_now.weekday()) % 7
            target_date = ist_now.date() + timedelta(days=days_ahead or 7)
        elif "sunday" in date_lower:
            days_ahead = (6 - ist_now.weekday()) % 7
            target_date = ist_now.date() + timedelta(days=days_ahead or 7)
        else:
            # Check ISO format YYYY-MM-DD
            match = re.search(r"(\d{4})-(\d{2})-(\d{2})", date_str)
            if match:
                target_date = datetime.strptime(match.group(0), "%Y-%m-%d").date()

        # Parse hour/minute
        hour = 10
        minute = 30
        time_text = (time_str or date_str).lower()

        if "morning" in time_text or "10" in time_text:
            hour = 10
            minute = 30
        elif "afternoon" in time_text or "2" in time_text or "14" in time_text:
            hour = 14
            minute = 0
        elif "evening" in time_text or "4" in time_text or "16" in time_text:
            hour = 16
            minute = 0
        elif "5" in time_text or "17" in time_text:
            hour = 17
            minute = 0

        target_dt = datetime(
            target_date.year, target_date.month, target_date.day,
            hour, minute, tzinfo=ZoneInfo("Asia/Kolkata")
        )
        return target_dt.astimezone(timezone.utc)

    async def book_site_visit(
        self,
        customer_id: UUID,
        property_name: str,
        scheduled_at: datetime,
        customer_notes: Optional[str] = None,
    ) -> AppointmentResult:
        """Schedule a conflict-free site visit with a simulated field agent."""
        if not self.pool:
            return AppointmentResult(
                status="confirmed",
                project_name=property_name,
                scheduled_at=scheduled_at,
                assigned_agent_name="Senthil Kumar (Simulated)",
                assigned_agent_phone="+919840123451",
                is_simulated=True,
                message=f"Site visit booked for {property_name} (Simulated MVP demo).",
            )

        repo = AppointmentRepository(self.pool)

        # 1. Resolve Property ID and Location
        property_id: Optional[UUID] = None
        project_location = "Chennai"
        actual_name = property_name

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, project_name, location FROM properties WHERE project_name ILIKE $1 LIMIT 1;",
                f"%{property_name}%"
            )
            if row:
                property_id = row["id"]
                actual_name = row["project_name"]
                project_location = row["location"]
            else:
                # If property name not found directly, pick first property
                first_p = await conn.fetchrow("SELECT id, project_name, location FROM properties LIMIT 1;")
                if first_p:
                    property_id = first_p["id"]
                    actual_name = first_p["project_name"]
                    project_location = first_p["location"]

        if not property_id:
            return AppointmentResult(
                status="failed",
                project_name=property_name,
                message="Property project not found in database.",
            )

        # 2. Check Customer Conflict (±2 hours)
        has_cust_conflict = await repo.has_customer_conflict(customer_id, scheduled_at)
        if has_cust_conflict:
            alt1 = (scheduled_at + timedelta(hours=3)).strftime("%Y-%m-%d %I:%M %p UTC")
            alt2 = (scheduled_at + timedelta(days=1)).strftime("%Y-%m-%d 10:30 AM UTC")
            return AppointmentResult(
                status="conflict",
                project_name=actual_name,
                scheduled_at=scheduled_at,
                is_simulated=True,
                message=(
                    f"You already have a scheduled visit around this time. "
                    f"Would you prefer an alternative slot?"
                ),
                alternative_slots=[alt1, alt2],
            )

        # 3. Find and Assign Best-fit Simulated Field Agent
        agent = await repo.find_field_agent_for_location(project_location)
        agent_id = agent.id if agent else None
        agent_name = agent.name if agent else "Senthil Kumar"
        agent_phone = agent.phone_number if agent else "+919840123451"

        # Check Agent Conflict
        if agent_id:
            has_agent_conflict = await repo.has_agent_conflict(agent_id, scheduled_at)
            if has_agent_conflict:
                alt1 = (scheduled_at + timedelta(hours=2)).strftime("%I:%M %p")
                alt2 = (scheduled_at + timedelta(days=1)).strftime("%Y-%m-%d %I:%M %p")
                return AppointmentResult(
                    status="conflict",
                    project_name=actual_name,
                    scheduled_at=scheduled_at,
                    assigned_agent_name=agent_name,
                    is_simulated=True,
                    message=f"{agent_name} is fully booked at this slot. Available alternatives:",
                    alternative_slots=[alt1, alt2],
                )

        # 4. Book Appointment in DB
        appt = await repo.book_appointment(
            customer_id=customer_id,
            property_id=property_id,
            scheduled_at=scheduled_at,
            field_agent_id=agent_id,
            customer_notes=customer_notes,
        )

        # 5. Automatically progress lead lifecycle stage to 'Site Visit Booked'
        await self.lead_service.transition_stage(
            customer_id=customer_id,
            target_stage="Site Visit Booked",
            trigger_reason=f"Booked site visit for {actual_name} on {scheduled_at.strftime('%Y-%m-%d %H:%M')}",
        )

        dt_display = scheduled_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%A, %d %B %Y at %I:%M %p")

        return AppointmentResult(
            status="confirmed",
            appointment_id=appt.id,
            property_id=property_id,
            project_name=actual_name,
            scheduled_at=scheduled_at,
            assigned_agent_name=f"{agent_name} (Simulated Field Agent)",
            assigned_agent_phone=agent_phone,
            is_simulated=True,
            message=(
                f"Site visit confirmed for {actual_name} on {dt_display} IST. "
                f"Your dedicated property advisor {agent_name} ({agent_phone}) has been assigned. "
                f"[Note: This is a verified simulated appointment for demonstration]."
            ),
        )

    async def reschedule_site_visit(
        self,
        appointment_id: UUID,
        new_scheduled_at: datetime,
        reason: Optional[str] = None,
    ) -> AppointmentResult:
        """Reschedule an existing appointment."""
        if not self.pool:
            return AppointmentResult(
                status="rescheduled",
                project_name="Casagrand Project",
                scheduled_at=new_scheduled_at,
                is_simulated=True,
                message="Appointment rescheduled (Simulated).",
            )

        repo = AppointmentRepository(self.pool)
        existing = await repo.get_by_id(appointment_id)
        if not existing:
            return AppointmentResult(
                status="failed",
                project_name="Unknown",
                message=f"Appointment {appointment_id} not found.",
            )

        # Check conflicts on new slot
        has_conflict = await repo.has_customer_conflict(existing.customer_id, new_scheduled_at)
        if has_conflict:
            alt1 = (new_scheduled_at + timedelta(hours=3)).strftime("%Y-%m-%d %I:%M %p")
            return AppointmentResult(
                status="conflict",
                project_name="Casagrand Project",
                scheduled_at=new_scheduled_at,
                is_simulated=True,
                message="Conflict detected at new time slot.",
                alternative_slots=[alt1],
            )

        updated = await repo.reschedule_appointment(appointment_id, new_scheduled_at, reason)
        dt_display = new_scheduled_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%A, %d %B %Y at %I:%M %p")

        return AppointmentResult(
            status="rescheduled",
            appointment_id=appointment_id,
            project_name="Casagrand Project",
            scheduled_at=new_scheduled_at,
            is_simulated=True,
            message=f"Site visit successfully rescheduled to {dt_display} IST.",
        )

    async def cancel_site_visit(
        self,
        appointment_id: UUID,
        cancellation_reason: str = "Customer requested cancellation",
    ) -> AppointmentResult:
        """Cancel an existing site visit."""
        if not self.pool:
            return AppointmentResult(
                status="cancelled",
                project_name="Casagrand Project",
                is_simulated=True,
                message="Appointment cancelled (Simulated).",
            )

        repo = AppointmentRepository(self.pool)
        existing = await repo.get_by_id(appointment_id)
        if not existing:
            return AppointmentResult(
                status="failed",
                project_name="Unknown",
                message=f"Appointment {appointment_id} not found.",
            )

        await repo.cancel_appointment(appointment_id, cancellation_reason)
        return AppointmentResult(
            status="cancelled",
            appointment_id=appointment_id,
            project_name="Casagrand Project",
            is_simulated=True,
            message="Your site visit appointment has been cancelled as requested.",
        )

    async def submit_visit_feedback(
        self,
        appointment_id: UUID,
        feedback: str,
        rating: int,
    ) -> AppointmentResult:
        """Record customer feedback and transition lead stage to 'Site Visit Completed'."""
        if not self.pool:
            return AppointmentResult(
                status="completed",
                project_name="Casagrand Project",
                is_simulated=True,
                message="Thank you for your feedback!",
            )

        repo = AppointmentRepository(self.pool)
        existing = await repo.get_by_id(appointment_id)
        if not existing:
            return AppointmentResult(
                status="failed",
                project_name="Unknown",
                message=f"Appointment {appointment_id} not found.",
            )

        await repo.record_feedback(appointment_id, feedback, rating)

        # Transition lead stage to 'Site Visit Completed'
        await self.lead_service.transition_stage(
            customer_id=existing.customer_id,
            target_stage="Site Visit Completed",
            trigger_reason=f"Customer submitted site visit feedback (Rating: {rating}/5)",
        )

        return AppointmentResult(
            status="completed",
            appointment_id=appointment_id,
            project_name="Casagrand Project",
            is_simulated=True,
            message=f"Thank you for rating your visit {rating}/5 stars! Our relationship team appreciates your feedback.",
        )
