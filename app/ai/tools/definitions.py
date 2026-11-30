"""Tool definitions and schemas for Groq LLM tool calling."""

from typing import Any, Dict, List

TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_properties",
            "description": "Search verified Casagrand real estate properties matching customer criteria (city, budget, BHK, amenities, lifestyle keywords).",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name (e.g. Chennai, Bengaluru, Hyderabad, Coimbatore, Pune)",
                    },
                    "max_budget_lakhs": {
                        "type": "number",
                        "description": "Maximum budget in Lakhs (e.g. 65.0 for 65 Lakhs, 150.0 for 1.5 Cr)",
                    },
                    "bhk": {
                        "type": "string",
                        "description": "BHK configuration requested (e.g. 2BHK, 3BHK, 4BHK, Villa, Plot)",
                    },
                    "semantic_query": {
                        "type": "string",
                        "description": "Natural language lifestyle query (e.g. luxury clubhouse near IT park, peaceful family community)",
                    },
                    "amenities": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of desired amenities (e.g. ['Gym', 'Swimming Pool'])",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_customer_profile",
            "description": "Record extracted customer requirements, budget changes, preferred locations, and family needs into persistent customer memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preferred_city": {"type": "string"},
                    "preferred_locations": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Micro-markets or areas (e.g. ['OMR', 'Perumbakkam'])",
                    },
                    "budget_min_lakhs": {"type": "number"},
                    "budget_max_lakhs": {"type": "number"},
                    "bhk_preference": {"type": "string"},
                    "property_purpose": {
                        "type": "string",
                        "enum": ["End Use / Family Home", "Investment", "Commercial", "Rental Income"],
                    },
                    "buying_timeline": {
                        "type": "string",
                        "description": "When customer plans to purchase (e.g. Ready to move, 3-6 months, next year)",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "shortlist_property",
            "description": "Add a Casagrand property project to customer's personal shortlist.",
            "parameters": {
                "type": "object",
                "properties": {
                    "property_name": {
                        "type": "string",
                        "description": "Name of the Casagrand project to shortlist",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Why customer liked this property",
                    },
                },
                "required": ["property_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "book_site_visit",
            "description": "Schedule a simulated property site visit with an assigned field agent.",
            "parameters": {
                "type": "object",
                "properties": {
                    "property_name": {
                        "type": "string",
                        "description": "Name of the Casagrand project to visit",
                    },
                    "preferred_date": {
                        "type": "string",
                        "description": "Preferred date for visit (YYYY-MM-DD or e.g. This Saturday, Tomorrow)",
                    },
                    "preferred_time": {
                        "type": "string",
                        "description": "Preferred time slot (e.g. 10:00 AM, Morning, 4:00 PM)",
                    },
                    "notes": {
                        "type": "string",
                        "description": "Any specific requests or requirements for the visit",
                    },
                },
                "required": ["property_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reschedule_site_visit",
            "description": "Reschedule an existing site visit appointment to a different date or time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preferred_date": {
                        "type": "string",
                        "description": "New date for visit (e.g. Next Sunday, Tomorrow, YYYY-MM-DD)",
                    },
                    "preferred_time": {
                        "type": "string",
                        "description": "New time slot (e.g. 4:00 PM, Morning)",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Reason for rescheduling",
                    },
                },
                "required": ["preferred_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_site_visit",
            "description": "Cancel a previously booked site visit appointment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Reason for cancellation",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_visit_feedback",
            "description": "Record customer feedback and rating (1 to 5) after attending a site visit.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rating": {
                        "type": "integer",
                        "description": "Rating from 1 (poor) to 5 (excellent)",
                    },
                    "feedback": {
                        "type": "string",
                        "description": "Customer comments or feedback about the project and site walkthrough",
                    },
                },
                "required": ["rating", "feedback"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_history",
            "description": "Retrieve customer's historical preferences, past budget/location evolution, conversation summary, and active shortlists.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_properties",
            "description": "Perform an objective side-by-side comparison of 2 or 3 Casagrand projects highlighting configuration, pricing, location advantages, and trade-offs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "property_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of 2 or 3 Casagrand project names to compare",
                    },
                },
                "required": ["property_names"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "register_booking_interest",
            "description": "Capture customer's serious purchase or unit booking intent for a Casagrand project and advance them to the negotiation stage.",
            "parameters": {
                "type": "object",
                "properties": {
                    "property_name": {
                        "type": "string",
                        "description": "Name of the Casagrand project customer wants to book",
                    },
                    "preferred_bhk": {
                        "type": "string",
                        "description": "Preferred BHK configuration (e.g. 2BHK, 3BHK)",
                    },
                    "floor_preference": {
                        "type": "string",
                        "description": "Preferred floor or view (e.g. Higher floor, Garden facing)",
                    },
                    "preferred_callback_time": {
                        "type": "string",
                        "description": "Convenient time slot for pricing & inventory finalization",
                    },
                },
                "required": ["property_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_human_handover",
            "description": "Escalate customer request to a human sales representative when requested, or for price negotiations, or serious complaints.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Specific reason for human escalation (e.g. Customer demanded call, commercial discount negotiation)",
                    },
                    "urgency": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                    },
                },
                "required": ["reason"],
            },
        },
    },
]
