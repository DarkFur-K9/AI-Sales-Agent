"""Property Service implementing Hybrid SQL + pgvector search and multi-factor ranking."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg

from app.ai.embeddings import generate_embedding
from app.ai.recommendations import RankingEngine
from app.database.connection import get_db_pool
from app.database.models import Property
from app.database.repositories.property_repo import PropertyRepository
from app.properties.schemas import PropertyFilterRequest, PropertyRecommendation
from app.utils.cache import TTLCache

logger = logging.getLogger("casagrand.properties.service")


class PropertyService:
    """Service handling hybrid property retrieval, ranking, and cached lookups."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None):
        self.pool = pool or get_db_pool()
        self.cache = TTLCache(default_ttl_seconds=300)

    async def get_property_by_id(self, property_id: UUID) -> Optional[Property]:
        """Fetch property with caching."""
        cache_key = f"property:{property_id}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached

        if not self.pool:
            return None

        repo = PropertyRepository(self.pool)
        prop = await repo.get_by_id(property_id)
        if prop:
            self.cache.set(cache_key, prop, ttl_seconds=600)
        return prop

    async def hybrid_search(self, request: PropertyFilterRequest) -> List[PropertyRecommendation]:
        """Execute hybrid search:

        1. SQL structured candidate retrieval (city, budget, BHK, status).
        2. Semantic pgvector search if semantic_query is provided.
        3. Merge, deduplicate, and score via RankingEngine.
        4. Return top ranked PropertyRecommendation objects.
        """
        cache_key = f"search:{request.model_dump_json()}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached

        candidates: Dict[UUID, Dict[str, Any]] = {}

        if self.pool:
            repo = PropertyRepository(self.pool)
            # Step 1: SQL Structured Filter
            sql_props = await repo.search_properties_structured(
                city=request.city,
                category=request.category,
                project_status=request.project_status,
                bhk=request.bhk,
                limit=50,
            )
            for p in sql_props:
                candidates[p.id] = {
                    "property": p.model_dump(),
                    "vector_similarity": 0.5,  # default baseline
                }

            # Step 2: pgvector Semantic Search
            if request.semantic_query:
                query_vec = generate_embedding(request.semantic_query)
                vec_str = "[" + ",".join(str(f) for f in query_vec) + "]"
                async with self.pool.acquire() as conn:
                    # Check if property_embeddings table has rows
                    vec_query = """
                        SELECT p.*, (1 - (pe.embedding <=> $1::vector)) as similarity
                        FROM property_embeddings pe
                        JOIN properties p ON pe.property_id = p.id
                        ORDER BY pe.embedding <=> $1::vector
                        LIMIT 10;
                    """
                    try:
                        rows = await conn.fetch(vec_query, vec_str)
                        for r in rows:
                            d = dict(r)
                            prop_id = d["id"]
                            sim = float(d.get("similarity", 0.5))
                            if prop_id in candidates:
                                candidates[prop_id]["vector_similarity"] = sim
                            else:
                                for k in ["bhk_configs", "pricing", "location_info"]:
                                    d[k] = repo.parse_jsonb(d.get(k))
                                candidates[prop_id] = {
                                    "property": Property.model_validate(d).model_dump(),
                                    "vector_similarity": sim,
                                }
                    except Exception as e:
                        logger.warning(f"pgvector query skipped: {e}")

        # Step 3: Multi-Factor Ranking
        recommendations: List[PropertyRecommendation] = []
        for prop_id, data in candidates.items():
            prop_dict = data["property"]
            sim = data["vector_similarity"]

            score = RankingEngine.rank_property(
                prop=prop_dict,
                req_city=request.city,
                min_budget_lakhs=request.min_budget_lakhs,
                max_budget_lakhs=request.max_budget_lakhs,
                req_bhk=request.bhk,
                req_amenities=request.amenities,
                vector_similarity=sim,
                customer_segment=request.customer_segment or "Residential",
            )

            rec = PropertyRecommendation(
                property_id=prop_id,
                project_name=prop_dict["project_name"],
                city=prop_dict["city"],
                location=prop_dict["location"],
                category=prop_dict["category"],
                project_status=prop_dict["project_status"],
                bhk_configs=prop_dict.get("bhk_configs", []),
                description=prop_dict.get("description"),
                pricing=prop_dict.get("pricing", {}),
                pricing_verified=prop_dict.get("pricing_verified", False),
                source_url=prop_dict.get("source_url"),
                scores=score,
            )
            recommendations.append(rec)

        # Sort descending by total match score
        recommendations.sort(key=lambda x: x.scores.total_score, reverse=True)
        top_results = recommendations[: request.limit]

        # Cache top recommendations
        self.cache.set(cache_key, top_results, ttl_seconds=300)
        return top_results
