"""Follow-up and Appointment repositories with customer isolation."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg
from app.database.models import Appointment, FieldAgent, FollowUp
from app.database.repositories.base import BaseRepository


class FollowUpRepository(BaseRepository):
    """Repository managing follow-ups."""

    async def schedule_follow_up(
        self,
        customer_id: UUID,
        follow_up_type: str,
        scheduled_at: datetime,
        message_content: Optional[str] = None,
        template_name: Optional[str] = None,
    ) -> FollowUp:
        """Schedule a follow-up for a customer."""
        query = """
            INSERT INTO follow_ups (
                customer_id, follow_up_type, scheduled_at, message_content, template_name
            ) VALUES ($1, $2, $3, $4, $5)
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                query, customer_id, follow_up_type, scheduled_at, message_content, template_name
            )
            return FollowUp.model_validate(dict(row))

    async def get_pending_follow_ups(self, before_time: datetime, limit: int = 50) -> List[FollowUp]:
        """Fetch pending follow-ups ready for dispatch."""
        query = """
            SELECT * FROM follow_ups
            WHERE status = 'pending' AND scheduled_at <= $1
            ORDER BY scheduled_at ASC
            LIMIT $2;
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, before_time, limit)
            return [FollowUp.model_validate(dict(r)) for r in rows]

    async def mark_as_sent(self, follow_up_id: UUID) -> Optional[FollowUp]:
        """Mark a follow-up record as successfully dispatched."""
        query = """
            UPDATE follow_ups
            SET status = 'sent', sent_at = NOW(), attempt_count = attempt_count + 1
            WHERE id = $1
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, follow_up_id)
            return FollowUp.model_validate(dict(row)) if row else None

    async def cancel_pending_for_customer(self, customer_id: UUID) -> int:
        """Cancel all pending follow-ups for a customer (e.g. upon opt-out or stage change)."""
        query = """
            UPDATE follow_ups
            SET status = 'cancelled'
            WHERE customer_id = $1 AND status = 'pending';
        """
        async with self.pool.acquire() as conn:
            res = await conn.execute(query, customer_id)
            # res format: 'UPDATE N'
            try:
                return int(res.split(" ")[1])
            except Exception:
                return 0

    async def count_sent_in_last_days(self, customer_id: UUID, days: int = 7) -> int:
        """Count how many proactive follow-up messages were sent in the last N days."""
        query = """
            SELECT COUNT(*) FROM follow_ups
            WHERE customer_id = $1 AND status = 'sent' AND sent_at >= NOW() - ($2 || ' days')::INTERVAL;
        """
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(query, customer_id, str(days))
            return int(count or 0)

    async def check_consent(self, customer_id: UUID, consent_type: str = "marketing") -> bool:
        """Check whether customer has granted consent for proactive communications."""
        query = """
            SELECT is_granted FROM consent_records
            WHERE customer_id = $1 AND consent_type = $2
            ORDER BY granted_at DESC
            LIMIT 1;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, customer_id, consent_type)
            # Default to True if no record exists yet, False if explicitly revoked
            if row is not None:
                return bool(row["is_granted"])
            return True

    async def set_consent(
        self,
        customer_id: UUID,
        is_granted: bool,
        consent_type: str = "marketing",
        revocation_reason: Optional[str] = None,
    ) -> None:
        """Record or update consent status for a customer."""
        query = """
            INSERT INTO consent_records (
                id, customer_id, consent_type, is_granted, granted_at, revoked_at, revocation_reason
            ) VALUES (
                gen_random_uuid(), $1, $2, $3, NOW(),
                CASE WHEN $3 = FALSE THEN NOW() ELSE NULL END,
                $4
            );
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, customer_id, consent_type, is_granted, revocation_reason)


class AppointmentRepository(BaseRepository):
    """Repository managing site visit appointments, conflict checks, and field agent assignment."""

    async def find_field_agent_for_location(self, location: str) -> Optional[FieldAgent]:
        """Find best-fit available field agent matching location by lowest current workload."""
        async with self.pool.acquire() as conn:
            # First try matching assigned locations
            rows = await conn.fetch(
                """
                SELECT * FROM field_agents
                WHERE is_available = TRUE
                ORDER BY current_workload ASC;
                """
            )
            if not rows:
                return None

            # Look for exact or partial location match in assigned_locations jsonb array
            loc_lower = location.lower()
            for r in rows:
                data = dict(r)
                assigned = self.parse_jsonb(data.get("assigned_locations")) or []
                if any(loc_lower in str(a).lower() for a in assigned):
                    data["expertise_areas"] = self.parse_jsonb(data.get("expertise_areas"))
                    data["assigned_locations"] = assigned
                    return FieldAgent.model_validate(data)

            # Fallback to agent with lowest workload
            data = dict(rows[0])
            data["expertise_areas"] = self.parse_jsonb(data.get("expertise_areas"))
            data["assigned_locations"] = self.parse_jsonb(data.get("assigned_locations"))
            return FieldAgent.model_validate(data)

    async def has_customer_conflict(self, customer_id: UUID, scheduled_at: datetime) -> bool:
        """Check if customer already has a confirmed/scheduled appointment within ±2 hours."""
        from datetime import timedelta
        start_window = scheduled_at - timedelta(hours=2)
        end_window = scheduled_at + timedelta(hours=2)
        query = """
            SELECT COUNT(*) FROM appointments
            WHERE customer_id = $1
              AND status IN ('confirmed', 'scheduled')
              AND scheduled_at >= $2
              AND scheduled_at <= $3;
        """
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(query, customer_id, start_window, end_window)
            return int(count or 0) > 0

    async def has_agent_conflict(self, agent_id: UUID, scheduled_at: datetime) -> bool:
        """Check if agent already has an appointment within ±2 hours."""
        from datetime import timedelta
        start_window = scheduled_at - timedelta(hours=2)
        end_window = scheduled_at + timedelta(hours=2)
        query = """
            SELECT COUNT(*) FROM appointments
            WHERE field_agent_id = $1
              AND status IN ('confirmed', 'scheduled')
              AND scheduled_at >= $2
              AND scheduled_at <= $3;
        """
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(query, agent_id, start_window, end_window)
            return int(count or 0) > 0

    async def book_appointment(
        self,
        customer_id: UUID,
        property_id: UUID,
        scheduled_at: datetime,
        field_agent_id: Optional[UUID] = None,
        customer_notes: Optional[str] = None,
    ) -> Appointment:
        """Book a site visit appointment."""
        query = """
            INSERT INTO appointments (
                customer_id, property_id, field_agent_id, scheduled_at, customer_notes, status, confirmed_at
            ) VALUES ($1, $2, $3, $4, $5, 'confirmed', NOW())
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                query, customer_id, property_id, field_agent_id, scheduled_at, customer_notes
            )
            if field_agent_id:
                # Increment agent workload
                await conn.execute(
                    "UPDATE field_agents SET current_workload = current_workload + 1 WHERE id = $1;",
                    field_agent_id
                )
            return Appointment.model_validate(dict(row))

    async def get_by_id(self, appointment_id: UUID) -> Optional[Appointment]:
        """Fetch appointment by ID."""
        query = "SELECT * FROM appointments WHERE id = $1;"
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, appointment_id)
            return Appointment.model_validate(dict(row)) if row else None

    async def reschedule_appointment(
        self,
        appointment_id: UUID,
        new_scheduled_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[Appointment]:
        """Reschedule existing appointment and reset reminder flag."""
        query = """
            UPDATE appointments
            SET scheduled_at = $2, status = 'rescheduled', reminder_sent_at = NULL, customer_notes = COALESCE($3, customer_notes)
            WHERE id = $1
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, appointment_id, new_scheduled_at, reason)
            return Appointment.model_validate(dict(row)) if row else None

    async def cancel_appointment(
        self,
        appointment_id: UUID,
        cancellation_reason: str,
    ) -> Optional[Appointment]:
        """Cancel an appointment."""
        query = """
            UPDATE appointments
            SET status = 'cancelled', cancelled_at = NOW(), cancellation_reason = $2
            WHERE id = $1
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, appointment_id, cancellation_reason)
            return Appointment.model_validate(dict(row)) if row else None

    async def record_feedback(
        self,
        appointment_id: UUID,
        feedback: str,
        rating: int,
    ) -> Optional[Appointment]:
        """Record post-visit feedback and rating, completing the appointment."""
        query = """
            UPDATE appointments
            SET feedback = $2, feedback_rating = $3, status = 'completed'
            WHERE id = $1
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, appointment_id, feedback, rating)
            return Appointment.model_validate(dict(row)) if row else None

    async def get_due_reminders(self, before_time: datetime) -> List[Appointment]:
        """Fetch confirmed appointments occurring within next 24 hours needing reminders."""
        query = """
            SELECT * FROM appointments
            WHERE status IN ('confirmed', 'scheduled')
              AND reminder_sent_at IS NULL
              AND scheduled_at <= $1
              AND scheduled_at >= NOW()
            ORDER BY scheduled_at ASC;
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, before_time)
            return [Appointment.model_validate(dict(r)) for r in rows]

    async def mark_reminder_sent(self, appointment_id: UUID) -> None:
        """Mark reminder as sent to avoid duplicate reminders."""
        query = "UPDATE appointments SET reminder_sent_at = NOW() WHERE id = $1;"
        async with self.pool.acquire() as conn:
            await conn.execute(query, appointment_id)

    async def get_customer_appointments(self, customer_id: UUID) -> List[Appointment]:
        """Fetch appointments strictly scoped to customer_id."""
        query = "SELECT * FROM appointments WHERE customer_id = $1 ORDER BY scheduled_at DESC;"
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, customer_id)
            return [Appointment.model_validate(dict(r)) for r in rows]
