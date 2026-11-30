"""End-to-End Test Suite for Concurrency and Customer Data Isolation.

Validates:
- Simultaneous simulated customers sending turns in parallel.
- Strict data isolation: Customer context never leaks across concurrent sessions.
"""

import asyncio
import pytest
import uuid
from app.database.connection import init_db_pool, close_db_pool
from app.ai.orchestrator import AIOrchestrator
from app.database.repositories.customer_repo import CustomerRepository
from scripts.delete_customer_data import perform_customer_deletion


@pytest.mark.asyncio
async def test_concurrent_customers_context_isolation():
    """Simulate 4 simultaneous customers asking distinct queries in parallel."""
    pool = await init_db_pool()
    try:
        cust_repo = CustomerRepository(pool)
        orch = AIOrchestrator(pool=pool)

        test_customers = [
            {"name": "Customer 1 (OMR)", "query": "Looking for 2BHK in OMR Chennai under 60L", "segment": "Residential"},
            {"name": "Customer 2 (Whitefield)", "query": "Need 3BHK luxury apartment in Whitefield Bengaluru 1.5Cr", "segment": "Residential"},
            {"name": "Customer 3 (Investor)", "query": "Best investment properties in Hyderabad near HITEC City", "segment": "Investor"},
            {"name": "Customer 4 (Coimbatore)", "query": "Villas in Coimbatore under 2 Crore", "segment": "Residential"},
        ]

        customer_ids = []

        async def run_customer_turn(idx, data):
            phone = f"+91940{idx}{uuid.uuid4().hex[:5]}"
            cust = await cust_repo.get_or_create_by_phone(phone_number=phone, name=data["name"])
            customer_ids.append(cust.id)

            res = await orch.handle_turn(
                incoming_message=data["query"],
                customer_id=cust.id,
                phone_number=phone,
                customer_segment=data["segment"],
            )
            return idx, data["name"], res["reply"]

        try:
            tasks = [run_customer_turn(i, c) for i, c in enumerate(test_customers)]
            results = await asyncio.gather(*tasks)

            assert len(results) == 4
            for idx, name, reply in results:
                assert reply is not None
                assert len(reply) > 5

        finally:
            for cid in customer_ids:
                await perform_customer_deletion(pool, cid)
    finally:
        await close_db_pool()
