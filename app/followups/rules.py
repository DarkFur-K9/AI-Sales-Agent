"""Configurable Follow-up Rules, Timing Delays, and Personalization Templates."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo
from app.followups.schemas import FollowUpRule

# 1. Configurable delay rules by lead stage
STAGE_FOLLOWUP_RULES: Dict[str, FollowUpRule] = {
    "Exploring": FollowUpRule(
        stage="Exploring",
        delay_hours=48.0,
        rule_name="exploring_discovery_nurture",
        template_name="casagrand_explore_nurture_v1",
        description="48h check-in with curated project options in preferred location",
    ),
    "Interested": FollowUpRule(
        stage="Interested",
        delay_hours=72.0,
        rule_name="interested_inventory_check",
        template_name="casagrand_inventory_check_v1",
        description="72h check-in highlighting unit availability & master plan",
    ),
    "Qualified": FollowUpRule(
        stage="Qualified",
        delay_hours=120.0,  # 5 days
        rule_name="qualified_site_visit_invite",
        template_name="casagrand_visit_invite_v1",
        description="5-day follow-up with weekend site visit slot invitation",
    ),
    "Shortlisted": FollowUpRule(
        stage="Shortlisted",
        delay_hours=48.0,
        rule_name="shortlisted_floor_plan_nurture",
        template_name="casagrand_shortlist_update_v1",
        description="48h follow-up offering detailed floor plans & comparative cost sheet",
    ),
    "Site Visit Completed": FollowUpRule(
        stage="Site Visit Completed",
        delay_hours=24.0,
        rule_name="post_visit_feedback",
        template_name="casagrand_visit_feedback_v1",
        description="24h follow-up collecting visit impressions and answering questions",
    ),
}

# 2. Safety limits
MAX_PROACTIVE_PER_WEEK: int = 2
PERMITTED_SEND_HOUR_START: int = 10  # 10:00 AM
PERMITTED_SEND_HOUR_END: int = 19    # 7:00 PM


def is_within_permitted_send_window(dt: datetime, customer_timezone: str = "Asia/Kolkata") -> bool:
    """Check if timestamp falls within 10:00 AM to 7:00 PM in customer's local timezone."""
    try:
        tz = ZoneInfo(customer_timezone)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")

    # Normalize to customer local time
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone(tz)

    return PERMITTED_SEND_HOUR_START <= local_dt.hour < PERMITTED_SEND_HOUR_END


def compute_scheduled_send_time(
    delay_hours: float,
    from_time: Optional[datetime] = None,
    customer_timezone: str = "Asia/Kolkata",
) -> datetime:
    """Compute target scheduled_at timestamp adhering to customer timezone send windows."""
    base_time = from_time or datetime.now(timezone.utc)
    if base_time.tzinfo is None:
        base_time = base_time.replace(tzinfo=timezone.utc)

    target_time = base_time + timedelta(hours=delay_hours)

    try:
        tz = ZoneInfo(customer_timezone)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")

    local_target = target_time.astimezone(tz)

    # If before 10:00 AM local time, roll forward to 10:30 AM today
    if local_target.hour < PERMITTED_SEND_HOUR_START:
        local_target = local_target.replace(hour=10, minute=30, second=0, microsecond=0)
    # If after 7:00 PM local time, roll forward to 10:30 AM next day
    elif local_target.hour >= PERMITTED_SEND_HOUR_END:
        local_target = (local_target + timedelta(days=1)).replace(hour=10, minute=30, second=0, microsecond=0)

    # Convert back to UTC for standard database storage
    return local_target.astimezone(timezone.utc)
