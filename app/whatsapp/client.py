"""Meta WhatsApp Business Cloud API Client for outbound messaging."""

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional
from uuid import uuid4
import httpx

from app.config import get_settings

logger = logging.getLogger("casagrand.whatsapp.client")


class WhatsAppClient:
    """Async client for Meta WhatsApp Business Cloud API (Graph API v21.0)."""

    def __init__(
        self,
        phone_number_id: Optional[str] = None,
        access_token: Optional[str] = None,
        api_version: str = "v21.0",
        max_retries: int = 3,
    ):
        settings = get_settings()
        self.phone_number_id = phone_number_id if phone_number_id is not None else settings.WHATSAPP_PHONE_NUMBER_ID
        self.access_token = access_token if access_token is not None else settings.WHATSAPP_ACCESS_TOKEN
        self.api_version = api_version
        self.max_retries = max_retries

        self.base_url = (
            f"https://graph.facebook.com/{self.api_version}/{self.phone_number_id}/messages"
            if self.phone_number_id
            else ""
        )

    @property
    def is_configured(self) -> bool:
        """Return True if Meta WhatsApp credentials are fully configured."""
        return bool(self.phone_number_id and self.access_token)

    @staticmethod
    def clean_phone_number(phone: str) -> str:
        """Normalize phone number to international digits-only format without leading '+'."""
        return re.sub(r"[^\d]", "", phone)

    async def send_text_message(
        self,
        to_phone: str,
        text: str,
        preview_url: bool = False,
    ) -> Dict[str, Any]:
        """Send outbound text message to a WhatsApp recipient."""
        clean_to = self.clean_phone_number(to_phone)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_to,
            "type": "text",
            "text": {
                "preview_url": preview_url,
                "body": text,
            },
        }
        return await self._post_message(payload)

    async def send_interactive_buttons(
        self,
        to_phone: str,
        body_text: str,
        buttons: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """Send quick-reply interactive buttons (up to 3 buttons supported by Meta)."""
        clean_to = self.clean_phone_number(to_phone)
        formatted_buttons = []
        for idx, btn in enumerate(buttons[:3]):
            btn_id = btn.get("id", f"btn_{idx}")
            title = btn.get("title", f"Option {idx + 1}")[:20]  # Meta 20 char limit
            formatted_buttons.append({
                "type": "reply",
                "reply": {
                    "id": btn_id,
                    "title": title,
                },
            })

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text},
                "action": {"buttons": formatted_buttons},
            },
        }
        return await self._post_message(payload)

    async def send_document(
        self,
        to_phone: str,
        document_url: str,
        filename: str,
        caption: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send brochure or document attachment via public URL."""
        clean_to = self.clean_phone_number(to_phone)
        doc_payload: Dict[str, Any] = {
            "link": document_url,
            "filename": filename,
        }
        if caption:
            doc_payload["caption"] = caption

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_to,
            "type": "document",
            "document": doc_payload,
        }
        return await self._post_message(payload)

    async def send_template(
        self,
        to_phone: str,
        template_name: str,
        language_code: str = "en",
        components: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send pre-approved Meta message template for re-engagement or notifications."""
        clean_to = self.clean_phone_number(to_phone)
        template_payload: Dict[str, Any] = {
            "name": template_name,
            "language": {"code": language_code},
        }
        if components:
            template_payload["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_to,
            "type": "template",
            "template": template_payload,
        }
        return await self._post_message(payload)

    async def _post_message(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Post message payload to Graph API with exponential backoff retry."""
        if not self.is_configured:
            simulated_id = f"wamid.simulated_{uuid4().hex[:16]}"
            logger.info(
                f"[Simulated WhatsApp Outbound] To: {payload.get('to')} | "
                f"Type: {payload.get('type')} | Simulated ID: {simulated_id}"
            )
            return {
                "messaging_product": "whatsapp",
                "contacts": [{"input": payload.get("to"), "wa_id": payload.get("to")}],
                "messages": [{"id": simulated_id}],
                "is_simulated": True,
            }

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

        delay = 1.0
        last_error = None

        async with httpx.AsyncClient(timeout=10.0) as client:
            for attempt in range(1, self.max_retries + 1):
                try:
                    response = await client.post(self.base_url, headers=headers, json=payload)
                    if response.status_code in [200, 201]:
                        data = response.json()
                        logger.info(f"WhatsApp message delivered successfully: {data}")
                        return data

                    logger.warning(
                        f"WhatsApp API HTTP {response.status_code} (attempt {attempt}/{self.max_retries}): {response.text}"
                    )
                    # Don't retry on client validation errors (400, 401, 403)
                    if response.status_code in [400, 401, 403]:
                        return response.json()

                except (httpx.RequestError, httpx.TimeoutException) as exc:
                    last_error = exc
                    logger.warning(f"Network error sending WhatsApp message (attempt {attempt}): {exc}")

                if attempt < self.max_retries:
                    await asyncio.sleep(delay)
                    delay *= 2

        logger.error(f"Failed to send WhatsApp message after {self.max_retries} attempts: {last_error}")
        return {"error": str(last_error) if last_error else "Max retries exceeded"}
