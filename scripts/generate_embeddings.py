"""Incremental property embedding generator script.

Generates and stores FastEmbed ONNX vectors in the property_embeddings table
only for properties that do not have embeddings or have been modified.
"""

import asyncio
import logging
from app.core.logging import setup_logging
from app.database.connection import init_db_pool, close_db_pool, get_db_pool
from app.ai.embeddings import generate_embedding, build_property_embedding_text

logger = setup_logging()


async def generate_property_embeddings():
    """Scan properties and generate dense vectors for pgvector storage."""
    pool = get_db_pool()
    if not pool:
        logger.error("Database pool unavailable.")
        return

    async with pool.acquire() as conn:
        # Fetch properties needing embeddings (either new or updated)
        query = """
            SELECT p.*
            FROM properties p
            LEFT JOIN property_embeddings pe ON p.id = pe.property_id
            WHERE pe.id IS NULL OR p.updated_at > pe.created_at;
        """
        rows = await conn.fetch(query)
        logger.info(f"Found {len(rows)} properties requiring embeddings.")

        for r in rows:
            prop = dict(r)
            prop_id = prop["id"]
            text_to_embed = build_property_embedding_text(prop)
            vector = generate_embedding(text_to_embed)
            vec_str = "[" + ",".join(str(f) for f in vector) + "]"

            upsert_query = """
                INSERT INTO property_embeddings (property_id, embedding, embedded_text, created_at)
                VALUES ($1, $2::vector, $3, NOW())
                ON CONFLICT (property_id) DO UPDATE SET
                    embedding = EXCLUDED.embedding,
                    embedded_text = EXCLUDED.embedded_text,
                    created_at = NOW();
            """
            await conn.execute(upsert_query, prop_id, vec_str, text_to_embed)
            logger.info(f"Generated and stored embedding for: {prop['project_name']}")

    logger.info("Property embeddings update completed.")


if __name__ == "__main__":
    async def main():
        await init_db_pool()
        try:
            await generate_property_embeddings()
        finally:
            await close_db_pool()

    asyncio.run(main())
