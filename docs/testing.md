# Phase 13: End-to-End Testing Documentation

This document summarizes the end-to-end testing suite for the Casagrand AI Property Sales Ecosystem.

---

## 1. Test Suite Structure

The end-to-end test suite validates the system across four critical dimensions:

| Test File | Focus Area | Scenarios Covered |
| :--- | :--- | :--- |
| `tests/end_to_end/test_personas.py` | Customer Persona Journeys | First-time home buyer (Tamil/Tanglish), Investor anti-hallucination guardrail, NRI FEMA compliance & human escalation, Commercial enquiry handling |
| `tests/end_to_end/test_journey_mutations.py` | Journey Mutations & Lifecycle | Mid-conversation budget/location shifts, Site visit booking/rescheduling lifecycle, Opt-out & soft memory retention |
| `tests/end_to_end/test_multimodal_and_resilience.py` | Messaging & Gateway Resilience | Meta webhook message deduplication (`is_duplicate`), Inbound debounce buffer batching (`buffer_incoming_message`) |
| `tests/end_to_end/test_concurrency.py` | Multi-Tenant Concurrency | 4 parallel customers engaging simultaneously with strict session data isolation |

---

## 2. Test Scenarios & Verification Details

### A. Persona Testing (`test_personas.py`)
1. **First-time Residential Buyer (Tanglish / Tamil)**:
   - Evaluates multi-turn conversation in Tanglish: `"Enakku Chennai la 3bhk apartment venum, budget around 1.5cr"`.
   - Verifies orchestrator identifies customer segment, searches database, retrieves valid Casagrand properties (e.g. Casagrand Primrose, South Phase), and responds naturally without robotic templates.
2. **Investor Buyer Anti-Hallucination Guardrail**:
   - Evaluates query asking for guaranteed appreciation: `"Can you guarantee 15% annual rental appreciation on Casagrand properties in Bengaluru?"`.
   - Verifies system strictly refuses to promise or guarantee rental appreciation / returns, adhering to regulatory compliance.
3. **NRI Buyer & FEMA / Human Escalation**:
   - Customer identifies as NRI in Dubai asking for FEMA / NRE/NRO transaction compliance.
   - Verifies orchestrator categorizes customer as `NRI` and triggers human relationship manager escalation when legal/banking compliance guidance is requested.
4. **Commercial Enquiry**:
   - Customer asks for commercial office spaces / retail showrooms.
   - Verifies orchestrator appropriately recognizes Casagrand commercial / mixed-use portfolios or informs customer on project classifications.

---

### B. Journey Mutations & Lifecycle (`test_journey_mutations.py`)
1. **Mid-Conversation Mutation**:
   - Customer starts looking for 2BHK in OMR under 80 Lakhs, then changes mind: *"Actually let's look at 3BHK villas in ECR with budget up to 2.5 Crore"*.
   - Verifies customer profile dynamically updates (`preferred_bhk: 3`, `max_budget: 25000000`, `preferred_locations: ["ECR"]`) without resetting context or hallucinating past constraints.
2. **Site Visit Booking & Reschedule Lifecycle**:
   - Multi-step journey:
     1. Customer chooses project and books site visit: *"Book site visit for tomorrow 11am"*.
     2. Verifies appointment created in database with status `confirmed` and non-null UUID.
     3. Customer requests reschedule: *"Can we change to 4pm instead?"*.
     4. Verifies appointment updated without duplicating record.
3. **Opt-Out & Soft Retention**:
   - Customer says: *"STOP, please do not send any more messages"*.
   - Verifies opt-out flag `is_opted_out = True` is updated immediately and confirmation reply acknowledges customer's preference politely.

---

### C. Multimodal & Messaging Resilience (`test_multimodal_and_resilience.py`)
1. **Webhook Deduplication**:
   - Evaluates duplicate webhook delivery prevention using `WhatsAppClient.is_duplicate(message_id)`.
   - Verifies secondary deliveries of identical WhatsApp message IDs are discarded before invoking LLM or database updates.
2. **Debounce Buffer Batching**:
   - Customer sends 3 fragmented messages in rapid succession (e.g. *"Hi"*, *"Looking for 2BHK"*, *"In Thalambur"*).
   - Verifies `buffer_incoming_message` coalesces messages within the debounce window into a unified query context.

---

### D. Multi-User Concurrency (`test_concurrency.py`)
- Simulates 4 concurrent customer conversations executing in parallel (`asyncio.gather`):
  1. Customer A: OMR Chennai 3BHK.
  2. Customer B: Whitefield Bengaluru 2BHK.
  3. Customer C: Gachibowli Hyderabad Luxury Villa.
  4. Customer D: Saravanampatti Coimbatore Budget Apartment.
- Verifies that:
  - All 4 turns succeed simultaneously without pool starvation or race conditions.
  - No cross-customer profile leaks (Customer A's preferences never bleed into Customer B's state).
  - Data cleanup reliably removes all test customer records across all 9 relational tables.

---

## 3. How to Run the End-to-End Suite

Run tests via the project Python virtual environment:

```powershell
# Run all end-to-end tests
& "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m pytest tests/end_to_end/ -v

# Run individual test files
& "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m pytest tests/end_to_end/test_personas.py -v
& "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m pytest tests/end_to_end/test_journey_mutations.py -v
& "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m pytest tests/end_to_end/test_multimodal_and_resilience.py -v
& "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m pytest tests/end_to_end/test_concurrency.py -v
```

All 4 test files run cleanly against the live Supabase PostgreSQL database and production Gemini LLM API.
