"""WhatsApp Media Handler for Voice Transcription, PDF Extraction, and Media Storage."""

import hashlib
import io
import logging
from typing import Any, Dict, Optional
from uuid import UUID, uuid4
import asyncpg
import httpx
from groq import AsyncGroq

from app.config import get_settings
from app.database.connection import get_db_pool

logger = logging.getLogger("casagrand.whatsapp.media")


class MediaHandler:
    """Handles downloading and processing media from WhatsApp Cloud API."""

    def __init__(
        self,
        pool: Optional[asyncpg.Pool] = None,
        access_token: Optional[str] = None,
        groq_api_key: Optional[str] = None,
    ):
        settings = get_settings()
        self.pool = pool or get_db_pool()
        self.access_token = access_token or settings.WHATSAPP_ACCESS_TOKEN
        self.groq_api_key = groq_api_key or settings.GROQ_API_KEY
        self.groq_client = AsyncGroq(api_key=self.groq_api_key) if self.groq_api_key else None

    async def get_media_url(self, media_id: str) -> Optional[str]:
        """Fetch temporary download URL from Meta Graph API for a given media_id."""
        if not self.access_token:
            logger.warning("WHATSAPP_ACCESS_TOKEN not set; cannot fetch media URL.")
            return None

        url = f"https://graph.facebook.com/v21.0/{media_id}"
        headers = {"Authorization": f"Bearer {self.access_token}"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url, headers=headers)
                if res.status_code == 200:
                    data = res.json()
                    return data.get("url")
                logger.error(f"Failed to fetch media metadata for {media_id}: {res.text}")
        except Exception as e:
            logger.error(f"Error requesting media URL for {media_id}: {e}")

        return None

    async def download_media_bytes(self, media_url: str) -> Optional[bytes]:
        """Download raw binary media content from Meta CDN."""
        if not self.access_token:
            return None

        headers = {"Authorization": f"Bearer {self.access_token}"}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                res = await client.get(media_url, headers=headers)
                if res.status_code == 200:
                    return res.content
                logger.error(f"Failed to download media bytes: HTTP {res.status_code}")
        except Exception as e:
            logger.error(f"Error downloading media from {media_url}: {e}")

        return None

    async def transcribe_voice_note(self, media_id: str) -> Dict[str, Any]:
        """Download voice note and transcribe to text using Groq Whisper."""
        if not self.groq_client:
            return {
                "transcribed": False,
                "text": "[Voice note received - Audio transcription service unavailable]",
                "language": "en",
            }

        media_url = await self.get_media_url(media_id)
        if not media_url:
            return {
                "transcribed": False,
                "text": "[Voice note could not be retrieved from WhatsApp]",
                "language": "en",
            }

        audio_bytes = await self.download_media_bytes(media_url)
        if not audio_bytes:
            return {
                "transcribed": False,
                "text": "[Voice note could not be downloaded]",
                "language": "en",
            }

        try:
            # Send in-memory buffer to Groq Whisper
            audio_file = ("voice_note.ogg", audio_bytes, "audio/ogg")
            transcription = await self.groq_client.audio.transcriptions.create(
                file=audio_file,
                model="whisper-large-v3",
                response_format="verbose_json",
            )
            text = transcription.text if hasattr(transcription, "text") else str(transcription)
            language = getattr(transcription, "language", "en")
            logger.info(f"Transcribed voice note ({media_id}): {text[:50]}...")
            return {
                "transcribed": True,
                "text": text.strip(),
                "language": language,
            }
        except Exception as e:
            logger.error(f"Error during Whisper voice transcription: {e}")
            return {
                "transcribed": False,
                "text": "[Voice note transcription failed]",
                "error": str(e),
            }

    async def extract_pdf_document(
        self,
        media_id: str,
        filename: Optional[str] = None,
        customer_id: Optional[UUID] = None,
    ) -> Dict[str, Any]:
        """Download PDF and extract text locally using PyMuPDF, tracking in uploaded_files."""
        media_url = await self.get_media_url(media_id)
        if not media_url:
            return {"extracted": False, "text": "[PDF document could not be retrieved]"}

        pdf_bytes = await self.download_media_bytes(media_url)
        if not pdf_bytes:
            return {"extracted": False, "text": "[PDF document could not be downloaded]"}

        # Compute SHA256 checksum
        checksum = hashlib.sha256(pdf_bytes).hexdigest()

        # Check deduplication in uploaded_files
        if self.pool and customer_id:
            async with self.pool.acquire() as conn:
                existing = await conn.fetchrow(
                    "SELECT extracted_text FROM uploaded_files WHERE checksum = $1 AND customer_id = $2;",
                    checksum, customer_id
                )
                if existing and existing["extracted_text"]:
                    logger.info(f"Re-using cached PDF text for checksum {checksum[:8]}")
                    return {"extracted": True, "text": existing["extracted_text"], "cached": True}

        # Extract text locally using PyMuPDF (fitz)
        try:
            import fitz
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            extracted_pages = []
            for page in doc:
                extracted_pages.append(page.get_text())
            full_text = "\n".join(extracted_pages).strip()

            # Store in uploaded_files table
            if self.pool and customer_id:
                async with self.pool.acquire() as conn:
                    await conn.execute(
                        """
                        INSERT INTO uploaded_files (
                            id, customer_id, file_name, file_type, file_size_bytes,
                            checksum, processing_status, extracted_text
                        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                        ON CONFLICT DO NOTHING;
                        """,
                        uuid4(),
                        customer_id,
                        filename or f"document_{media_id}.pdf",
                        "application/pdf",
                        len(pdf_bytes),
                        checksum,
                        "processed",
                        full_text[:10000],  # store first 10k chars
                    )

            return {
                "extracted": True,
                "text": full_text[:4000],  # return first 4k chars to prompt context
                "total_pages": len(doc),
            }
        except Exception as e:
            logger.error(f"Error extracting text from PDF {media_id}: {e}")
            return {"extracted": False, "text": "[Failed to extract text from PDF]", "error": str(e)}
