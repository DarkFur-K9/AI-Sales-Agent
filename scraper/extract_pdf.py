"""PDF text and table extraction for public property brochures."""

import io
import logging
from typing import Any, Dict, Optional
import httpx
import fitz  # PyMuPDF

logger = logging.getLogger("casagrand.scraper.pdf")


class BrochureExtractor:
    """Extracts raw text and specifications from publicly accessible PDF brochures."""

    @staticmethod
    def extract_text_from_bytes(pdf_bytes: bytes) -> str:
        """Extract clean text content from PDF bytes using PyMuPDF."""
        extracted_text = []
        try:
            with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
                for page_num in range(len(doc)):
                    page = doc.load_page(page_num)
                    text = page.get_text("text")
                    if text and text.strip():
                        extracted_text.append(f"--- Page {page_num + 1} ---\n{text.strip()}")
        except Exception as e:
            logger.error(f"Failed to parse PDF bytes: {e}")
            return ""

        return "\n\n".join(extracted_text)

    async def download_and_extract(self, pdf_url: str, client: Optional[httpx.AsyncClient] = None) -> Optional[str]:
        """Download remote PDF brochure and extract text."""
        owns_client = False
        if client is None:
            client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
            owns_client = True

        try:
            resp = await client.get(pdf_url)
            if resp.status_code == 200:
                return self.extract_text_from_bytes(resp.content)
            logger.warning(f"Failed to download brochure from {pdf_url}: HTTP {resp.status_code}")
            return None
        except Exception as e:
            logger.error(f"Error downloading PDF from {pdf_url}: {e}")
            return None
        finally:
            if owns_client:
                await client.aclose()
