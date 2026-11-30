"""Follow-ups package exports."""

from app.followups.rules import (
    MAX_PROACTIVE_PER_WEEK,
    STAGE_FOLLOWUP_RULES,
    compute_scheduled_send_time,
    is_within_permitted_send_window,
)
from app.followups.schemas import (
    FollowUpDispatchResult,
    FollowUpRule,
    ScheduleFollowUpRequest,
)
from app.followups.service import FollowUpService

__all__ = [
    "FollowUpService",
    "FollowUpRule",
    "ScheduleFollowUpRequest",
    "FollowUpDispatchResult",
    "STAGE_FOLLOWUP_RULES",
    "MAX_PROACTIVE_PER_WEEK",
    "compute_scheduled_send_time",
    "is_within_permitted_send_window",
]
