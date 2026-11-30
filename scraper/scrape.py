"""Static and dynamic property page scraper for Casagrand listings."""

import logging
import re
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
import httpx
from scraper.normalize import normalize_property_record

logger = logging.getLogger("casagrand.scraper.extract")


class PropertyScraper:
    """Extracts project name, location, price, configurations, amenities, and brochures."""

    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }

    async def scrape_page(self, url: str, client: Optional[httpx.AsyncClient] = None) -> Optional[Dict[str, Any]]:
        """Fetch and extract structured data from a Casagrand project page."""
        owns_client = False
        if client is None:
            client = httpx.AsyncClient(headers=self.headers, follow_redirects=True, timeout=20.0)
            owns_client = True

        try:
            resp = await client.get(url)
            if resp.status_code != 200:
                logger.warning(f"Failed to fetch {url}: HTTP {resp.status_code}")
                return None

            return self.parse_html(resp.text, url)
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return None
        finally:
            if owns_client:
                await client.aclose()

    def parse_html(self, html: str, source_url: str) -> Dict[str, Any]:
        """Parse HTML string and extract raw fields without hallucination."""
        soup = BeautifulSoup(html, "html.parser")

        # 1. Project Name (Title / H1)
        project_name = ""
        h1 = soup.find("h1")
        if h1 and h1.text.strip():
            project_name = h1.text.strip()
        else:
            title = soup.find("title")
            if title:
                project_name = title.text.split("|")[0].split("-")[0].strip()

        # 2. Location & City
        city = "Chennai"
        location = ""
        loc_el = soup.find(class_=re.compile(r"location|address|sub-title", re.I))
        if loc_el:
            location = loc_el.text.strip()

        # Deduce city from URL or text
        for candidate_city in ["Chennai", "Bengaluru", "Hyderabad", "Coimbatore", "Pune"]:
            if candidate_city.lower() in source_url.lower() or candidate_city.lower() in (location or "").lower():
                city = candidate_city
                break

        # 3. Price
        price_text = None
        price_el = soup.find(text=re.compile(r"(?:₹|Rs\.?)\s*\d+|price on request|starting from", re.I))
        if price_el:
            price_text = price_el.strip()

        # 4. BHK Configurations
        configs = []
        bhk_matches = soup.find_all(text=re.compile(r"\b\d+(?:\.\d+)?\s*BHK\b", re.I))
        for m in bhk_matches:
            configs.append(m.strip())

        # 5. Description
        desc_el = soup.find(class_=re.compile(r"overview|description|about-project|project-details", re.I))
        description = desc_el.text.strip() if desc_el else None

        # 6. Amenities
        amenities = []
        amenity_section = soup.find(class_=re.compile(r"amenit", re.I))
        if amenity_section:
            for li in amenity_section.find_all(["li", "h4", "p"]):
                txt = li.text.strip()
                if txt and len(txt) < 80 and not any(k in txt.lower() for k in ["amenities", "view all"]):
                    amenities.append(txt)

        # 7. Media & Brochures
        media = []
        for img in soup.find_all("img", src=True):
            src = img["src"]
            if any(ext in src.lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]) and "casagrand" in src:
                media.append({"type": "image", "url": src})

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if ".pdf" in href.lower() and "brochure" in href.lower():
                media.append({"type": "brochure_pdf", "url": href})

        raw_record = {
            "project_name": project_name,
            "city": city,
            "location": location or city,
            "raw_price": price_text,
            "bhk_configs": configs,
            "description": description,
            "amenities": list(set(amenities)),
            "media": media,
            "source_url": source_url,
        }

        return normalize_property_record(raw_record)
