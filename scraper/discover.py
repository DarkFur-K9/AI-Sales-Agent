"""Discovery crawler for Casagrand project URLs across all operating cities."""

import logging
import re
from typing import List, Set
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger("casagrand.scraper.discover")

CASAGRAND_BASE_URL = "https://www.casagrand.co.in"
DEFAULT_CITIES = ["chennai", "bengaluru", "hyderabad", "coimbatore", "pune"]


class ProjectDiscoverer:
    """Discovers project URLs from sitemaps and listing pages."""

    def __init__(self, base_url: str = CASAGRAND_BASE_URL):
        self.base_url = base_url
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    async def discover_urls_from_sitemap(self, client: httpx.AsyncClient) -> Set[str]:
        """Fetch project URLs from sitemap.xml."""
        project_urls: Set[str] = set()
        sitemap_urls = [
            f"{self.base_url}/sitemap.xml",
            f"{self.base_url}/project-sitemap.xml",
        ]

        for sitemap_url in sitemap_urls:
            try:
                resp = await client.get(sitemap_url, headers=self.headers, timeout=15.0)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "xml")
                    for loc in soup.find_all("loc"):
                        url = loc.text.strip()
                        if self._is_project_url(url):
                            project_urls.add(url)
            except Exception as e:
                logger.warning(f"Could not read sitemap {sitemap_url}: {e}")

        return project_urls

    async def discover_from_listing_pages(self, client: httpx.AsyncClient) -> Set[str]:
        """Crawl known city listing pages to discover active projects."""
        discovered: Set[str] = set()

        for city in DEFAULT_CITIES:
            city_url = f"{self.base_url}/projects-in-{city}/"
            try:
                resp = await client.get(city_url, headers=self.headers, timeout=15.0)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for a in soup.find_all("a", href=True):
                        full_url = urljoin(self.base_url, a["href"])
                        if self._is_project_url(full_url):
                            discovered.add(full_url)
            except Exception as e:
                logger.warning(f"Failed to crawl listing page for {city}: {e}")

        return discovered

    def _is_project_url(self, url: str) -> bool:
        """Filter URLs to ensure they represent individual property projects."""
        parsed = urlparse(url)
        path = parsed.path.lower()
        if not path or path == "/":
            return False

        # Exclude administrative / blog / policy pages
        excluded = [
            "/about-us", "/contact", "/careers", "/blog", "/press",
            "/privacy-policy", "/terms", "/buyer-guide", "/investor",
            "/tag/", "/category/", "/page/", ".jpg", ".png", ".pdf"
        ]
        if any(exc in path for exc in excluded):
            return False

        # Common patterns for Casagrand project pages
        patterns = [
            r"/properties/",
            r"/casagrand-",
            r"projects-in-",
        ]
        return any(re.search(pat, path) for pat in patterns)
