"""WhatsApp Message Handler implementing deduplication, 2-3s debounce batching, and AI turn dispatch."""

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Set
from uuid import UUID
import asyncpg

from app.ai.orchestrator import AIOrchestrator
from app.customers.service import CustomerService
from app.database.connection import get_db_pool
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.media_handler import MediaHandler
from app.whatsapp.schemas import WhatsAppIncomingMessage

logger = logging.getLogger("casagrand.whatsapp.handler")


def _utc_now():
    return datetime.now(timezone.utc)


@dataclass
class BufferedMessage:
    wa_message_id: str
    phone_number: str
    sender_name: Optional[str]
    content: str
    message_type: str = "text"
    received_at: datetime = field(default_factory=_utc_now)


class WhatsAppMessageHandler:
    """Manages idempotent message processing, 2-3s debounce batching, and outbound dispatch."""

    def __init__(
        self,
        pool: Optional[asyncpg.Pool] = None,
        orchestrator: Optional[AIOrchestrator] = None,
        client: Optional[WhatsAppClient] = None,
        media_handler: Optional[MediaHandler] = None,
        debounce_seconds: float = 2.5,
    ):
        self.pool = pool or get_db_pool()
        self.orchestrator = orchestrator or AIOrchestrator(pool=self.pool)
        self.client = client or WhatsAppClient()
        self.media_handler = media_handler or MediaHandler(pool=self.pool)
        self.customer_service = CustomerService(pool=self.pool)
        self.debounce_seconds = debounce_seconds

        # In-memory customer debounce buffers and timers: {phone_number: [BufferedMessage]}
        self._buffers: Dict[str, List[BufferedMessage]] = {}
        self._timers: Dict[str, asyncio.Task] = {}
        self._locks: Dict[str, asyncio.Lock] = {}

        # Cache of recently processed wa_message_ids to prevent duplicate execution
        self._processed_ids: OrderedDict[str, float] = OrderedDict()
        self._max_id_cache_size = 5000

    def is_duplicate(self, wa_message_id: str) -> bool:
        """Check if message ID was already received recently."""
        if wa_message_id in self._processed_ids:
            return True
        self._processed_ids[wa_message_id] = _utc_now().timestamp()
        if len(self._processed_ids) > self._max_id_cache_size:
            self._processed_ids.popitem(last=False)
        return False

    async def ingest_message(
        self,
        message: WhatsAppIncomingMessage,
        sender_name: Optional[str] = None,
    ) -> bool:
        """Process incoming WhatsApp message, handle media, and buffer for debounced batching."""
        wa_id = message.id
        phone_number = message.from_phone

        # 1. Deduplication check
        if self.is_duplicate(wa_id):
            logger.info(f"Duplicate wa_message_id {wa_id} ignored.")
            return False

        # 2. Extract content based on message type
        content = ""
        msg_type = message.type

        if msg_type == "text" and message.text:
            content = message.text.body.strip()
        elif msg_type in ["audio", "voice"] and (message.audio or message.voice):
            media_item = message.audio or message.voice
            if media_item:
                transcription = await self.media_handler.transcribe_voice_note(media_item.id)
                content = transcription.get("text", "[Voice message]")
        elif msg_type == "document" and message.document:
            extracted = await self.media_handler.extract_pdf_document(
                media_id=message.document.id,
                filename=message.document.filename,
            )
            content = f"[Document: {message.document.filename or 'PDF'}]\n{extracted.get('text', '')}"
        elif msg_type == "interactive" and message.interactive:
            if message.interactive.button_reply:
                content = message.interactive.button_reply.title.strip()
        else:
            content = f"[{msg_type} message received]"

        if not content:
            logger.warning(f"Message {wa_id} had empty content; ignored.")
            return False

        # 3. Buffer message and debounce
        buffered = BufferedMessage(
            wa_message_id=wa_id,
            phone_number=phone_number,
            sender_name=sender_name,
            content=content,
            message_type=msg_type,
        )

        if phone_number not in self._locks:
            self._locks[phone_number] = asyncio.Lock()

        async with self._locks[phone_number]:
            if phone_number not in self._buffers:
                self._buffers[phone_number] = []
            self._buffers[phone_number].append(buffered)

            # Cancel existing debounce timer if customer is actively sending more messages
            if phone_number in self._timers and not self._timers[phone_number].done():
                self._timers[phone_number].cancel()

            # Schedule new flush after debounce window
            self._timers[phone_number] = asyncio.create_task(
                self._debounced_flush(phone_number)
            )

        return True

    async def _debounced_flush(self, phone_number: str) -> None:
        """Wait for debounce window to lapse, then flush all batched messages to AI."""
        try:
            await asyncio.sleep(self.debounce_seconds)
            await self._flush_buffer_now(phone_number)
        except asyncio.CancelledError:
            # Another message arrived before timer expired; intentionally cancelled
            pass
        except Exception as e:
            logger.error(f"Error in debounced flush for {phone_number}: {e}")

    async def _flush_buffer_now(self, phone_number: str) -> None:
        """Collect all buffered messages for this customer and run single AI turn."""
        lock = self._locks.get(phone_number)
        if not lock:
            return

        messages_to_process: List[BufferedMessage] = []
        async with lock:
            messages_to_process = self._buffers.pop(phone_number, [])
            self._timers.pop(phone_number, None)

        if not messages_to_process:
            return

        # Combine multi-bubble messages into a coherent prompt
        combined_text = "\n".join(m.content for m in messages_to_process if m.content).strip()
        sender_name = next((m.sender_name for m in messages_to_process if m.sender_name), None)
        primary_msg_id = messages_to_process[-1].wa_message_id

        logger.info(
            f"Processing batched turn for {phone_number} ({len(messages_to_process)} messages): "
            f"'{combined_text[:60]}...'"
        )

        # Retrieve or create customer record in DB
        customer_id: Optional[UUID] = None
        if self.pool:
            try:
                customer = await self.customer_service.get_or_create_customer(
                    phone_number=phone_number,
                    name=sender_name,
                )
                customer_id = customer.id
            except Exception as e:
                logger.error(f"Failed to get/create customer record for {phone_number}: {e}")

        # Execute AI Orchestrator
        try:
            result = await self.orchestrator.handle_turn(
                incoming_message=combined_text,
                customer_id=customer_id,
                phone_number=phone_number,
                wa_message_id=primary_msg_id,
            )
            reply = result.get("reply", "")
            if reply:
                # Deliver outbound reply via WhatsApp Client
                await self.client.send_text_message(
                    to_phone=phone_number,
                    text=reply,
                )
                logger.info(f"Delivered AI reply to {phone_number} successfully.")
        except Exception as e:
            logger.error(f"Error handling turn for {phone_number}: {e}")
            fallback_reply = (
                "Vanakkam! Thank you for contacting Casagrand. Our property advisors are currently reviewing "
                "your requirements and will assist you shortly."
            )
            await self.client.send_text_message(
                to_phone=phone_number,
                text=fallback_reply,
            )
