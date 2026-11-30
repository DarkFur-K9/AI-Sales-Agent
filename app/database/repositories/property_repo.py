"""Property repository for structured project catalog storage and queries."""

from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg
from app.database.models import Property
from app.database.repositories.base import BaseRepository


class PropertyRepository(BaseRepository):
    """Repository managing Casagrand properties and structured search."""

    async def upsert_property(self, property_data: Dict[str, Any]) -> Property:
        """Upsert a property record based on composite key (project_name, city, location)."""
        query = """
            INSERT INTO properties (
                project_name, city, location, category, project_status,
                bhk_configs, description, pricing, location_info,
                pricing_verified, source_url, last_verified_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8::jsonb, $9::jsonb, $10, $11, NOW(), NOW())
            ON CONFLICT (project_name, city, location) DO UPDATE SET
                category = EXCLUDED.category,
                project_status = EXCLUDED.project_status,
                bhk_configs = EXCLUDED.bhk_configs,
                description = EXCLUDED.description,
                pricing = EXCLUDED.pricing,
                location_info = EXCLUDED.location_info,
                pricing_verified = EXCLUDED.pricing_verified,
                source_url = EXCLUDED.source_url,
                last_verified_at = NOW(),
                updated_at = NOW()
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                query,
                property_data["project_name"],
                property_data["city"],
                property_data["location"],
                property_data.get("category", "Residential"),
                property_data.get("project_status", "ongoing"),
                self.to_jsonb(property_data.get("bhk_configs", [])),
                property_data.get("description"),
                self.to_jsonb(property_data.get("pricing", {})),
                self.to_jsonb(property_data.get("location_info", {})),
                property_data.get("pricing_verified", False),
                property_data.get("source_url"),
            )
            data = dict(row)
            for k in ["bhk_configs", "pricing", "location_info"]:
                data[k] = self.parse_jsonb(data.get(k))
            return Property.model_validate(data)

    async def get_by_id(self, property_id: UUID) -> Optional[Property]:
        """Fetch property by ID."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM properties WHERE id = $1;", property_id)
            if not row:
                return None
            data = dict(row)
            for k in ["bhk_configs", "pricing", "location_info"]:
                data[k] = self.parse_jsonb(data.get(k))
            return Property.model_validate(data)

    async def search_properties_structured(
        self,
        city: Optional[str] = None,
        category: Optional[str] = None,
        project_status: Optional[str] = None,
        bhk: Optional[str] = None,
        limit: int = 20,
    ) -> List[Property]:
        """Structured SQL search with parameterized filters."""
        clauses = ["1=1"]
        params = []
        idx = 1

        if city:
            clauses.append(f"LOWER(city) = LOWER(${idx})")
            params.append(city)
            idx += 1

        if category:
            clauses.append(f"LOWER(category) = LOWER(${idx})")
            params.append(category)
            idx += 1

        if project_status:
            clauses.append(f"LOWER(project_status) = LOWER(${idx})")
            params.append(project_status)
            idx += 1

        if bhk:
            clauses.append(f"bhk_configs @> ${idx}::jsonb")
            params.append(self.to_jsonb([bhk]))
            idx += 1

        params.append(limit)
        query = f"""
            SELECT * FROM properties
            WHERE {" AND ".join(clauses)}
            ORDER BY last_verified_at DESC
            LIMIT ${idx};
        """
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            results = []
            for r in rows:
                data = dict(r)
                for k in ["bhk_configs", "pricing", "location_info"]:
                    data[k] = self.parse_jsonb(data.get(k))
                results.append(Property.model_validate(data))
            return results
