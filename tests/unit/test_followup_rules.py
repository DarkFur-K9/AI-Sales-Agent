"""Unit tests for Follow-up Rules, Timing Delays, and Send Windows."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from app.followups.rules import (
    STAGE_FOLLOWUP_RULES,
    MAX_PROACTIVE_PER_WEEK,
    compute_scheduled_send_time,
    is_within_permitted_send_window,
)


def test_stage_followup_rules_definitions():
    """Verify standard delay definitions across lead stages."""
    assert STAGE_FOLLOWUP_RULES["Exploring"].delay_hours == 48.0
    assert STAGE_FOLLOWUP_RULES["Interested"].delay_hours == 72.0
    assert STAGE_FOLLOWUP_RULES["Qualified"].delay_hours == 120.0
    assert STAGE_FOLLOWUP_RULES["Shortlisted"].delay_hours == 48.0
    assert STAGE_FOLLOWUP_RULES["Site Visit Completed"].delay_hours == 24.0
    assert MAX_PROACTIVE_PER_WEEK == 2


def test_is_within_permitted_send_window():
    """Verify 10:00 AM to 7:00 PM local send window enforcement."""
    # 2:00 PM IST (UTC 8:30 AM) -> Permitted
    dt_permitted = datetime(2026, 11, 30, 8, 30, tzinfo=timezone.utc)
    assert is_within_permitted_send_window(dt_permitted, "Asia/Kolkata") is True

    # 8:00 AM IST (UTC 2:30 AM) -> Outside (too early)
    dt_too_early = datetime(2026, 11, 30, 2, 30, tzinfo=timezone.utc)
    assert is_within_permitted_send_window(dt_too_early, "Asia/Kolkata") is False

    # 10:00 PM IST (UTC 16:30) -> Outside (too late)
    dt_too_late = datetime(2026, 11, 30, 16, 30, tzinfo=timezone.utc)
    assert is_within_permitted_send_window(dt_too_late, "Asia/Kolkata") is False


def test_compute_scheduled_send_time_rolls_forward_outside_window():
    """Verify scheduling time rolls forward to 10:30 AM if delay lands at night."""
    # Base: Monday 11:00 PM IST
    base = datetime(2026, 11, 30, 17, 30, tzinfo=timezone.utc)
    # Delay 2 hours lands at Tuesday 1:00 AM IST (night)
    target = compute_scheduled_send_time(delay_hours=2.0, from_time=base, customer_timezone="Asia/Kolkata")

    # Should be rolled forward to 10:30 AM IST
    local_target = target.astimezone(ZoneInfo("Asia/Kolkata"))
    assert local_target.hour == 10
    assert local_target.minute == 30
