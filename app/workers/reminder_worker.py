"""Site Visit 24-Hour Reminder Worker."""

import asyncio
from datetime import datetime, timedelta, timezone
import logging
from typing import List, Optional
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
import asyncpg

from app.database.connection import get_db_pool
from app.database.models import Appointment
from app.database.repositories.appointment_repo import AppointmentRepository
from app.database.repositories.customer_repo import CustomerRepository
from app.database.repositories.message_repo import MessageRepository
from app.whatsapp.client import WhatsAppClient

logger = logging.getLogger("casagrand.workers.reminder")


class ReminderWorker:
    """Worker polling upcoming site visits and sending 24-hour reminders with duplicate prevention."""

    def __init__(
        self,
        pool: Optional[asyncpg.Pool] = None,
        whatsapp_client: Optional[WhatsAppClient] = None,
    ):
        self.pool = pool or get_db_pool()
        self.client = whatsapp_client or WhatsAppClient()

    async def run_reminder_cycle(self) -> List[UUID]:
        """Poll appointments occurring within the next 24 hours and dispatch reminders."""
        if not self.pool:
            return []

        repo = AppointmentRepository(self.pool)
        customer_repo = CustomerRepository(self.pool)
        message_repo = MessageRepository(self.pool)

        cutoff = datetime.now(timezone.utc) + timedelta(hours=24)
        due_appointments = await repo.get_due_reminders(before_time=cutoff)

        dispatched: List[UUID] = []

        async with self.pool.acquire() as conn:
            for appt in due_appointments:
                customer = await customer_repo.get_by_id(appt.customer_id)
                if not customer:
                    continue

                # Fetch property name
                prop_row = await conn.fetchrow("SELECT project_name FROM properties WHERE id = $1;", appt.property_id)
                project_name = prop_row["project_name"] if prop_row else "Casagrand Project"

                # Format local time
                dt_local = appt.scheduled_at.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%I:%M %p on %A (%d %b)")

                reminder_text = (
                    f"Vanakkam {customer.name or ''}! This is a friendly reminder for your upcoming Casagrand site visit "
                    f"to {project_name} scheduled for {dt_local}. "
                    f"Our relationship manager will be waiting at the site welcome lounge to guide you through sample units. "
                    f"Reply 'RESCHEDULE' or 'CANCEL' if you need to adjust your visit."
                )

                # Send outbound message
                res = await self.client.send_text_message(
                    to_phone=customer.phone_number,
                    text=reminder_text,
                )

                if not res.get("error"):
                    # Mark reminder sent immediately in DB
                    await repo.mark_reminder_sent(appt.id)
                    dispatched.append(appt.id)

                    # Persist reminder in message audit history
                    await message_repo.save_message(
                        customer_id=customer.id,
                        wa_message_id=f"reminder_{uuid4()}",
                        direction="outbound",
                        content=reminder_text,
                        metadata={"appointment_id": str(appt.id), "type": "visit_reminder_24h"},
                    )
                    logger.info(f"Dispatched 24h visit reminder for appointment {appt.id} to {customer.phone_number}")

        return dispatched
