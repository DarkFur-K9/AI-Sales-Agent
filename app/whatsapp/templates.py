"""WhatsApp standard interactive button definitions and message templates."""

from typing import Any, Dict, List


def get_site_visit_confirmation_buttons(property_name: str) -> List[Dict[str, str]]:
    """Return interactive buttons for confirming or managing site visit."""
    return [
        {"id": "visit_confirm", "title": "Confirm Visit"},
        {"id": "visit_reschedule", "title": "Change Date/Time"},
        {"id": "visit_cancel", "title": "Cancel Visit"},
    ]


def get_property_action_buttons(property_id: str) -> List[Dict[str, str]]:
    """Return interactive buttons when property is recommended."""
    return [
        {"id": f"shortlist_{property_id[:8]}", "title": "Shortlist Project"},
        {"id": f"visit_{property_id[:8]}", "title": "Book Site Visit"},
        {"id": f"brochure_{property_id[:8]}", "title": "Request Brochure"},
    ]


def get_lead_exploration_buttons() -> List[Dict[str, str]]:
    """Return quick reply exploration buttons for new leads."""
    return [
        {"id": "explore_chennai", "title": "Chennai Homes"},
        {"id": "explore_bengaluru", "title": "Bengaluru Projects"},
        {"id": "talk_human", "title": "Talk to Expert"},
    ]
