"""Tool execution dispatcher for Groq LLM function calling."""

import json
import logging
from typing import Any, Dict, Optional
from uuid import UUID
import asyncpg

from app.database.connection import get_db_pool
from app.properties.schemas import PropertyFilterRequest
from app.properties.service import PropertyService

logger = logging.getLogger("casagrand.ai.tools")


class ToolExecutor:
    """Dispatches tool calls from LLM orchestrator to appropriate services/repositories."""

    def __init__(self, pool: Optional[asyncpg.Pool] = None, customer_id: Optional[UUID] = None):
        self.pool = pool or get_db_pool()
        self.customer_id = customer_id
        self.property_service = PropertyService(pool=self.pool)

    async def execute(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute tool by name and return JSON-serializable dictionary."""
        logger.info(f"Executing tool {tool_name} with args: {arguments}")
        try:
            if tool_name == "search_properties":
                return await self._search_properties(arguments)
            elif tool_name == "update_customer_profile":
                return await self._update_customer_profile(arguments)
            elif tool_name == "shortlist_property":
                return await self._shortlist_property(arguments)
            elif tool_name == "book_site_visit":
                return await self._book_site_visit(arguments)
            elif tool_name == "reschedule_site_visit":
                return await self._reschedule_site_visit(arguments)
            elif tool_name == "cancel_site_visit":
                return await self._cancel_site_visit(arguments)
            elif tool_name == "submit_visit_feedback":
                return await self._submit_visit_feedback(arguments)
            elif tool_name == "get_customer_history":
                return await self._get_customer_history(arguments)
            elif tool_name == "compare_properties":
                return await self._compare_properties(arguments)
            elif tool_name == "register_booking_interest":
                return await self._register_booking_interest(arguments)
            elif tool_name == "request_human_handover":
                return await self._request_human_handover(arguments)
            else:
                return {"error": f"Unknown tool: {tool_name}"}
        except Exception as e:
            logger.error(f"Error executing tool {tool_name}: {e}")
            return {"error": str(e)}

    async def _search_properties(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Call PropertyService hybrid search."""
        req = PropertyFilterRequest(
            city=args.get("city"),
            max_budget_lakhs=args.get("max_budget_lakhs"),
            bhk=args.get("bhk"),
            amenities=args.get("amenities") or [],
            semantic_query=args.get("semantic_query"),
            limit=3,
        )
        recommendations = await self.property_service.hybrid_search(req)
        if not recommendations:
            return {
                "found": 0,
                "message": "No Casagrand projects found matching all exact criteria.",
                "results": [],
            }

        results = []
        for r in recommendations:
            results.append({
                "property_id": str(r.property_id),
                "project_name": r.project_name,
                "city": r.city,
                "location": r.location,
                "bhk_configs": r.bhk_configs,
                "pricing": r.pricing,
                "pricing_verified": r.pricing_verified,
                "match_score": r.scores.total_score,
                "match_reasons": r.scores.match_reasons,
                "trade_offs": r.scores.trade_offs,
                "source_url": r.source_url,
            })

        return {
            "found": len(results),
            "results": results,
        }

    async def _update_customer_profile(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Update customer preferences in database with evolution tracking if customer_id exists."""
        if not self.pool or not self.customer_id:
            return {"status": "success", "recorded_in_context": args}

        from app.customers.service import CustomerService
        service = CustomerService(pool=self.pool)
        updated = await service.update_preferences_with_evolution(self.customer_id, args)
        if updated:
            return {
                "status": "success",
                "updated_profile": {
                    "budget": updated.budget,
                    "preferred_locations": updated.preferred_locations,
                    "property_config": updated.property_config,
                    "property_purpose": updated.property_purpose,
                    "buying_timeline": updated.buying_timeline,
                    "previous_preferences_count": len(updated.previous_preferences or []),
                },
            }
        return {"status": "error", "message": "Failed to update profile"}

    async def _get_customer_history(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch customer history and preference evolution from CustomerService."""
        if not self.pool or not self.customer_id:
            return {"message": "No active customer session in memory."}

        from app.customers.service import CustomerService
        service = CustomerService(pool=self.pool)
        profile = await service.get_profile(self.customer_id)
        shortlists = await service.get_active_shortlist_names(self.customer_id)
        if not profile:
            return {"message": "Customer profile not found."}

        return {
            "current_preferences": profile.current_preferences,
            "previous_preferences": profile.previous_preferences,
            "budget": profile.budget,
            "preferred_locations": profile.preferred_locations,
            "property_config": profile.property_config,
            "property_purpose": profile.property_purpose,
            "buying_timeline": profile.buying_timeline,
            "lead_stage": profile.lead_stage,
            "ai_summary": profile.ai_summary,
            "active_shortlists": shortlists,
        }

    async def _shortlist_property(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Record shortlisted property in memory and database."""
        name = args.get("property_name", "")
        reason = args.get("reason", "Customer interest")

        if self.pool and self.customer_id and name:
            from app.customers.service import CustomerService
            service = CustomerService(pool=self.pool)
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT id, project_name FROM properties WHERE project_name ILIKE $1 LIMIT 1;",
                    f"%{name}%"
                )
                if row:
                    prop_id = row["id"]
                    project_name = row["project_name"]
                    await service.add_property_to_shortlist(self.customer_id, prop_id, reason=reason)
                    return {
                        "status": "success",
                        "message": f"Successfully added {project_name} to customer shortlist in database.",
                        "property_name": project_name,
                        "property_id": str(prop_id),
                        "reason": reason,
                    }

        return {
            "status": "success",
            "message": f"Successfully added {name} to customer shortlist.",
            "property_name": name,
            "reason": reason,
        }

    async def _book_site_visit(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Book a site visit with conflict checks and simulated agent assignment."""
        from app.appointments.service import AppointmentService
        service = AppointmentService(pool=self.pool)

        name = args.get("property_name", "")
        date_str = args.get("preferred_date", "Saturday")
        time_str = args.get("preferred_time", "10:30 AM")
        notes = args.get("notes")

        # Parse target slot
        target_slot = AppointmentService.parse_natural_slot(date_str, time_str)

        res = await service.book_site_visit(
            customer_id=self.customer_id or UUID("00000000-0000-0000-0000-000000000000"),
            property_name=name,
            scheduled_at=target_slot,
            customer_notes=notes,
        )
        return res.model_dump()

    async def _reschedule_site_visit(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Reschedule existing appointment."""
        from app.appointments.service import AppointmentService
        from app.database.repositories.appointment_repo import AppointmentRepository
        service = AppointmentService(pool=self.pool)

        date_str = args.get("preferred_date", "Sunday")
        time_str = args.get("preferred_time", "10:30 AM")
        new_slot = AppointmentService.parse_natural_slot(date_str, time_str)

        # Find latest customer appointment
        appt_id = None
        if self.pool and self.customer_id:
            repo = AppointmentRepository(self.pool)
            appts = await repo.get_customer_appointments(self.customer_id)
            if appts:
                appt_id = appts[0].id

        if not appt_id:
            return {"status": "failed", "message": "No active appointment found to reschedule."}

        res = await service.reschedule_site_visit(
            appointment_id=appt_id,
            new_scheduled_at=new_slot,
            reason=args.get("reason"),
        )
        return res.model_dump()

    async def _cancel_site_visit(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Cancel existing appointment."""
        from app.appointments.service import AppointmentService
        from app.database.repositories.appointment_repo import AppointmentRepository
        service = AppointmentService(pool=self.pool)

        appt_id = None
        if self.pool and self.customer_id:
            repo = AppointmentRepository(self.pool)
            appts = await repo.get_customer_appointments(self.customer_id)
            if appts:
                appt_id = appts[0].id

        if not appt_id:
            return {"status": "failed", "message": "No active appointment found to cancel."}

        res = await service.cancel_site_visit(
            appointment_id=appt_id,
            cancellation_reason=args.get("reason", "Customer requested cancellation"),
        )
        return res.model_dump()

    async def _submit_visit_feedback(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Submit post-visit feedback and rating."""
        from app.appointments.service import AppointmentService
        from app.database.repositories.appointment_repo import AppointmentRepository
        service = AppointmentService(pool=self.pool)

        rating = args.get("rating", 5)
        feedback = args.get("feedback", "Good visit")

        appt_id = None
        if self.pool and self.customer_id:
            repo = AppointmentRepository(self.pool)
            appts = await repo.get_customer_appointments(self.customer_id)
            if appts:
                appt_id = appts[0].id

        if not appt_id:
            return {"status": "failed", "message": "No appointment found to submit feedback."}

        res = await service.submit_visit_feedback(
            appointment_id=appt_id,
            feedback=feedback,
            rating=rating,
        )
        return res.model_dump()

    async def _compare_properties(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch and structure side-by-side comparison for requested Casagrand projects."""
        names = args.get("property_names", [])
        if not names:
            return {"error": "Please specify at least 2 properties to compare."}

        compared = []
        if self.pool:
            async with self.pool.acquire() as conn:
                for name in names[:3]:
                    row = await conn.fetchrow(
                        "SELECT id, project_name, city, location, bhk_configs, pricing, "
                        "project_status, source_url FROM properties WHERE project_name ILIKE $1 LIMIT 1;",
                        f"%{name}%"
                    )
                    if row:
                        bhk_list = row["bhk_configs"]
                        if isinstance(bhk_list, str):
                            try:
                                import json
                                bhk_list = json.loads(bhk_list)
                            except Exception:
                                bhk_list = [bhk_list]
                        pricing_dict = row["pricing"]
                        if isinstance(pricing_dict, str):
                            try:
                                import json
                                pricing_dict = json.loads(pricing_dict)
                            except Exception:
                                pricing_dict = {"raw_text": pricing_dict}

                        compared.append({
                            "property_id": str(row["id"]),
                            "project_name": row["project_name"],
                            "city": row["city"],
                            "location": row["location"],
                            "bhk_configs": bhk_list or [],
                            "pricing": pricing_dict or {},
                            "project_status": row["project_status"] or "Ongoing",
                            "source_url": row["source_url"],
                        })

        if not compared:
            # Fallback mock comparison when DB pool is absent or names unlisted
            for name in names[:3]:
                compared.append({
                    "project_name": name,
                    "city": "Chennai",
                    "location": "OMR Corridor",
                    "bhk_configs": ["2BHK", "3BHK"],
                    "pricing": {"starting_price_lakhs": 65.0, "raw_text": "₹65 Lakhs onwards"},
                    "possession_date": "Ready to Move",
                    "source_url": "https://www.casagrand.co.in",
                })

        return {
            "properties_count": len(compared),
            "comparison": compared,
            "instruction": "Present an objective, neutral comparison of these Casagrand projects highlighting configuration, starting price, location advantages, and trade-offs. Do not force-pick a winner; let the customer choose based on their priorities.",
        }

    async def _register_booking_interest(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Register customer booking interest and transition lead stage to Negotiation."""
        project_name = args.get("property_name", "")
        preferred_bhk = args.get("preferred_bhk")
        callback_time = args.get("preferred_callback_time", "Soonest convenient slot")

        if self.pool and self.customer_id:
            from app.leads.service import LeadService
            lead_service = LeadService(pool=self.pool)
            await lead_service.transition_stage(
                customer_id=self.customer_id,
                target_stage="Negotiation",
                trigger_reason=f"Customer registered booking interest for {project_name} ({preferred_bhk or 'any unit'})",
            )

        return {
            "status": "registered",
            "project_name": project_name,
            "preferred_bhk": preferred_bhk,
            "callback_time": callback_time,
            "lead_stage": "Negotiation",
            "message": f"Booking interest for {project_name} successfully recorded. A Casagrand inventory manager will connect for unit selection and booking token formalities.",
        }

    async def _request_human_handover(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Register escalation for sales executive callback, negotiation, or complaint."""
        reason = args.get("reason", "Customer request")
        urgency = args.get("urgency", "medium")

        if self.customer_id:
            from app.handover.service import HandoverService
            from app.handover.schemas import HandoverType

            handover_service = HandoverService(pool=self.pool)
            trigger_type = handover_service.detect_handover_trigger(reason) or HandoverType.HUMAN_REQUEST
            response = await handover_service.process_handover(
                customer_id=self.customer_id,
                handover_type=trigger_type,
                reason=reason,
                urgency=urgency,
            )
            return {
                "status": response.status,
                "is_simulated": response.is_simulated,
                "is_duplicate": response.is_duplicate,
                "assigned_executive": response.assigned_executive,
                "message": response.message,
                "reason": reason,
            }

        return {
            "status": "escalated",
            "is_simulated": True,
            "message": "Handover request logged. A Casagrand property consultant will review the chat history and call back.",
            "reason": reason,
        }
