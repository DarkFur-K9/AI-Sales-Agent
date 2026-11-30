"""Seed simulated field agents across Casagrand operating cities."""

import asyncio
import json
import logging
import os
import sys
from uuid import uuid4

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database.connection import close_db_pool, init_db_pool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed_field_agents")

SIMULATED_AGENTS = [
    {
        "name": "Senthil Kumar",
        "phone_number": "+919840123451",
        "expertise_areas": ["Luxury Apartments", "Clubhouse Amenities", "Vastu Compliance"],
        "assigned_locations": ["OMR", "Perumbakkam", "Sholinganallur", "Siruseri"],
        "is_available": True,
        "current_workload": 1,
        "is_simulated": True,
    },
    {
        "name": "Priya Raman",
        "phone_number": "+919840123452",
        "expertise_areas": ["Family Homes", "School Proximity", "Early Possession"],
        "assigned_locations": ["Medavakkam", "Pallikaranai", "Velachery", "Tambaram"],
        "is_available": True,
        "current_workload": 0,
        "is_simulated": True,
    },
    {
        "name": "Karthik Subramanian",
        "phone_number": "+919840123453",
        "expertise_areas": ["High-Rise Towers", "Metro Connectivity", "Investment Portfolios"],
        "assigned_locations": ["Porur", "Mogappair", "Koyambedu", "Manapakkam", "Chennai"],
        "is_available": True,
        "current_workload": 2,
        "is_simulated": True,
    },
    {
        "name": "Anand Rao",
        "phone_number": "+919840123454",
        "expertise_areas": ["IT Corridor", "Luxury Villas", "Rental Yield"],
        "assigned_locations": ["Whitefield", "Sarjapur", "Electronic City", "Bengaluru"],
        "is_available": True,
        "current_workload": 1,
        "is_simulated": True,
    },
    {
        "name": "Rajesh Varma",
        "phone_number": "+919840123455",
        "expertise_areas": ["Gated Communities", "Gachibowli Tech Corridor"],
        "assigned_locations": ["Gachibowli", "Hitec City", "Kondapur", "Hyderabad"],
        "is_available": True,
        "current_workload": 0,
        "is_simulated": True,
    },
    {
        "name": "Muthuvel Pandian",
        "phone_number": "+919840123456",
        "expertise_areas": ["Retirement Villas", "Peaceful Living", "Textile Belt"],
        "assigned_locations": ["Avinashi Road", "Saravanampatti", "Coimbatore"],
        "is_available": True,
        "current_workload": 0,
        "is_simulated": True,
    },
]


async def seed():
    pool = await init_db_pool()
    if not pool:
        logger.error("Database connection pool not available.")
        return

    logger.info("Seeding simulated field agents into field_agents table...")
    async with pool.acquire() as conn:
        for agent in SIMULATED_AGENTS:
            await conn.execute(
                """
                INSERT INTO field_agents (
                    id, name, phone_number, expertise_areas, assigned_locations,
                    is_available, current_workload, is_simulated
                ) VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8)
                ON CONFLICT DO NOTHING;
                """,
                uuid4(),
                agent["name"],
                agent["phone_number"],
                json.dumps(agent["expertise_areas"]),
                json.dumps(agent["assigned_locations"]),
                agent["is_available"],
                agent["current_workload"],
                agent["is_simulated"],
            )
            logger.info(f"Seeded agent: {agent['name']} ({', '.join(agent['assigned_locations'])})")

    logger.info("Field agents seeded successfully.")
    await close_db_pool()


if __name__ == "__main__":
    asyncio.run(seed())
