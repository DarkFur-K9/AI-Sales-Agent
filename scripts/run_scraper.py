"""Manual CLI trigger and orchestrator for the Casagrand property scraping pipeline."""

import asyncio
import logging
from typing import List, Dict, Any
import httpx

from app.core.logging import setup_logging
from app.database.connection import init_db_pool, close_db_pool, get_db_pool
from app.database.repositories.property_repo import PropertyRepository
from scraper.discover import ProjectDiscoverer
from scraper.scrape import PropertyScraper
from scraper.deduplicate import deduplicate_records, compute_data_hash

logger = setup_logging()


async def run_full_pipeline(max_pages: int = 15) -> List[Dict[str, Any]]:
    """Execute complete end-to-end property scraping pipeline.

    1. Discover URLs from Casagrand sitemap and city pages.
    2. Extract property information per page.
    3. Normalize and deduplicate properties.
    4. Save or update database records if database pool is available.
    """
    logger.info("Starting Casagrand property scraping pipeline...")
    discoverer = ProjectDiscoverer()
    scraper = PropertyScraper()

    discovered_urls = set()
    async with httpx.AsyncClient(headers=scraper.headers, follow_redirects=True, timeout=20.0) as client:
        # Step 1: Discover URLs
        sitemap_urls = await discoverer.discover_urls_from_sitemap(client)
        discovered_urls.update(sitemap_urls)

        listing_urls = await discoverer.discover_from_listing_pages(client)
        discovered_urls.update(listing_urls)

        logger.info(f"Discovered {len(discovered_urls)} candidate project URLs.")

        # Limit for controlled batching in CLI/testing
        sample_urls = list(discovered_urls)[:max_pages] if discovered_urls else []

        # Step 2: Scrape discovered pages
        extracted_properties = []
        for url in sample_urls:
            try:
                record = await scraper.scrape_page(url, client=client)
                if record and record.get("project_name"):
                    extracted_properties.append(record)
                    logger.info(f"Extracted: {record['project_name']} ({record['city']})")
            except Exception as e:
                logger.warning(f"Skipping {url} due to error: {e}")

    # Step 3: Deduplicate
    deduped = deduplicate_records(extracted_properties)
    logger.info(f"Deduplicated to {len(deduped)} unique property records.")

    # Step 4: Persist to database if pool is configured
    pool = get_db_pool()
    if pool:
        repo = PropertyRepository(pool)
        for prop in deduped:
            try:
                await repo.upsert_property(prop)
                logger.info(f"Persisted to DB: {prop['project_name']}")
            except Exception as e:
                logger.error(f"Failed to persist {prop['project_name']} to DB: {e}")

    return deduped


if __name__ == "__main__":
    async def main():
        await init_db_pool()
        try:
            results = await run_full_pipeline(max_pages=5)
            print(f"Scraping run complete. Extracted {len(results)} properties.")
        finally:
            await close_db_pool()

    asyncio.run(main())
