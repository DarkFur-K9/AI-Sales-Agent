"""Customer repository for managing customer identities and structured profiles."""

import json
from typing import Any, Dict, List, Optional
from uuid import UUID
import asyncpg
from app.database.models import Customer, CustomerProfile
from app.database.repositories.base import BaseRepository


class CustomerRepository(BaseRepository):
    """Repository managing customers and customer_profiles."""

    async def get_or_create_by_phone(self, phone_number: str, name: Optional[str] = None) -> Customer:
        """Retrieve existing customer by phone number or create new customer & profile atomically."""
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    "SELECT * FROM customers WHERE phone_number = $1;",
                    phone_number
                )
                if row:
                    await conn.execute(
                        "UPDATE customers SET last_contact_at = NOW() WHERE id = $1;",
                        row["id"]
                    )
                    return Customer.model_validate(dict(row))

                # Insert new customer
                row = await conn.fetchrow(
                    """
                    INSERT INTO customers (phone_number, name)
                    VALUES ($1, $2)
                    RETURNING *;
                    """,
                    phone_number, name
                )
                customer = Customer.model_validate(dict(row))

                # Initialize matching customer profile
                await conn.execute(
                    """
                    INSERT INTO customer_profiles (customer_id)
                    VALUES ($1);
                    """,
                    customer.id
                )
                return customer

    async def get_by_id(self, customer_id: UUID) -> Optional[Customer]:
        """Fetch customer by ID."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM customers WHERE id = $1;", customer_id)
            return Customer.model_validate(dict(row)) if row else None

    async def get_profile(self, customer_id: UUID) -> Optional[CustomerProfile]:
        """Fetch customer profile with strict customer_id scoping."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM customer_profiles WHERE customer_id = $1;",
                customer_id
            )
            if not row:
                return None
            data = dict(row)
            for k in ["budget", "preferred_locations", "property_config", "lifestyle_requirements",
                      "workplace_preferences", "current_preferences", "previous_preferences", "objections"]:
                data[k] = self.parse_jsonb(data.get(k))
            return CustomerProfile.model_validate(data)

    async def update_profile(self, customer_id: UUID, updates: Dict[str, Any]) -> Optional[CustomerProfile]:
        """Update customer profile fields with customer_id isolation."""
        json_fields = {
            "budget", "preferred_locations", "property_config", "lifestyle_requirements",
            "workplace_preferences", "current_preferences", "previous_preferences", "objections"
        }
        set_clauses = ["updated_at = NOW()"]
        values = [customer_id]
        idx = 2

        for field, value in updates.items():
            if field in json_fields:
                set_clauses.append(f"{field} = ${idx}::jsonb")
                values.append(self.to_jsonb(value))
            else:
                set_clauses.append(f"{field} = ${idx}")
                values.append(value)
            idx += 1

        query = f"""
            UPDATE customer_profiles
            SET {", ".join(set_clauses)}
            WHERE customer_id = $1
            RETURNING *;
        """
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, *values)
            if not row:
                return None
            data = dict(row)
            for k in json_fields:
                data[k] = self.parse_jsonb(data.get(k))
            return CustomerProfile.model_validate(data)

    async def delete_customer_cascade(self, customer_id: UUID) -> bool:
        """Permanently delete customer and all cascaded data."""
        async with self.pool.acquire() as conn:
            res = await conn.execute("DELETE FROM customers WHERE id = $1;", customer_id)
            return "DELETE 1" in res
