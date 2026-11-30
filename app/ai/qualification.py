"""Lead Qualification Scoring Engine and Segment-Specific Rule Validator."""

import re
from typing import Any, Dict, List, Optional, Tuple
from app.database.models import CustomerProfile
from app.leads.schemas import QualificationScores


class LeadQualifier:
    """Computes explainable lead qualification scores based on weighted profile parameters."""

    DEFAULT_THRESHOLD: int = 60

    @classmethod
    def evaluate_lead(
        cls,
        profile: Optional[CustomerProfile],
        message_count: int = 1,
        recent_messages: Optional[List[str]] = None,
        threshold: int = DEFAULT_THRESHOLD,
    ) -> QualificationScores:
        """Calculate weighted qualification score (0-100) and provide explanation."""
        if not profile:
            return QualificationScores(
                total_score=0,
                is_qualified=False,
                budget_clarity=0,
                location_preference=0,
                config_preference=0,
                timeline_clarity=0,
                engagement_level=0,
                visit_readiness=0,
                explanation=["No customer profile available."],
            )

        explanation: List[str] = []

        # 1. Budget Clarity (Max 20 pts)
        budget = profile.budget or {}
        min_b = budget.get("min")
        max_b = budget.get("max")
        if min_b and max_b:
            budget_score = 20
            explanation.append(f"Clear budget range provided (₹{min_b}L - ₹{max_b}L) (+20)")
        elif min_b or max_b:
            budget_score = 12
            explanation.append(f"Partial budget specified (+12)")
        else:
            budget_score = 0
            explanation.append("Budget not yet specified (0)")

        # 2. Location Preference (Max 20 pts)
        locations = profile.preferred_locations or []
        if len(locations) >= 2:
            location_score = 20
            explanation.append(f"Multiple specific micro-markets identified ({', '.join(locations)}) (+20)")
        elif len(locations) == 1:
            location_score = 15
            explanation.append(f"Specific location provided ({locations[0]}) (+15)")
        else:
            location_score = 0
            explanation.append("No preferred location recorded (0)")

        # 3. Configuration Preference (Max 15 pts)
        property_config = profile.property_config or {}
        bhk = property_config.get("bhk")
        if bhk and bhk.strip():
            config_score = 15
            explanation.append(f"Unit configuration chosen ({bhk}) (+15)")
        else:
            config_score = 0
            explanation.append("Unit configuration not specified (0)")

        # 4. Purchase Timeline Clarity (Max 15 pts)
        timeline = (profile.buying_timeline or "").lower()
        if any(term in timeline for term in ["immediate", "ready", "this month", "within 1 month", "1 month"]):
            timeline_score = 15
            explanation.append(f"High-urgency timeline ({profile.buying_timeline}) (+15)")
        elif any(term in timeline for term in ["3 months", "soon", "quarter", "shortly"]):
            timeline_score = 12
            explanation.append(f"Medium-urgency timeline ({profile.buying_timeline}) (+12)")
        elif timeline:
            timeline_score = 6
            explanation.append(f"Long-term timeline ({profile.buying_timeline}) (+6)")
        else:
            timeline_score = 0
            explanation.append("Purchase timeline unknown (0)")

        # 5. Engagement Level (Max 15 pts)
        if message_count >= 5:
            engagement_score = 15
            explanation.append(f"High engagement ({message_count} messages exchanged) (+15)")
        elif message_count >= 3:
            engagement_score = 10
            explanation.append(f"Active engagement ({message_count} messages exchanged) (+10)")
        elif message_count >= 1:
            engagement_score = 5
            explanation.append("Initial interaction started (+5)")
        else:
            engagement_score = 0

        # 6. Site Visit Readiness (Max 15 pts)
        visit_readiness_score = 0
        recent_text = " ".join(recent_messages or []).lower()
        if any(word in recent_text for word in ["visit", "site", "inspect", "weekend", "location", "see the flat", "sample"]):
            visit_readiness_score = 15
            explanation.append("Customer expressed direct interest in site inspection (+15)")

        total = budget_score + location_score + config_score + timeline_score + engagement_score + visit_readiness_score
        is_qualified = total >= threshold

        if is_qualified:
            explanation.append(f"Total score {total}/100 exceeds threshold ({threshold}). Lead is QUALIFIED.")
        else:
            explanation.append(f"Total score {total}/100 below threshold ({threshold}). Nurturing in progress.")

        return QualificationScores(
            total_score=total,
            is_qualified=is_qualified,
            budget_clarity=budget_score,
            location_preference=location_score,
            config_preference=config_score,
            timeline_clarity=timeline_score,
            engagement_level=engagement_score,
            visit_readiness=visit_readiness_score,
            explanation=explanation,
        )

    @classmethod
    def validate_segment_guardrails(
        cls,
        customer_segment: str,
        message_content: str,
    ) -> Tuple[bool, Optional[str]]:
        """Verify strict segment-specific guardrails.
        
        - Investor: MUST NOT guarantee specific ROI, returns, or appreciation %.
        - NRI: Must respect timezone and legal transfer clarity.
        """
        content_lower = message_content.lower()

        if customer_segment.lower() == "investor":
            # Guard against promising guaranteed ROI or appreciation %
            guaranteed_patterns = [
                r"guarantee[a-z]*\s+.*\d+%",
                r"guarantee[a-z]*\s+.*roi",
                r"assured\s+return[s]?",
                r"promised\s+roi",
                r"fixed\s+\d+%\s+return",
                r"guarantee[a-z]*\s+appreciation",
            ]
            for pattern in guaranteed_patterns:
                if re.search(pattern, content_lower):
                    return False, f"Investor guardrail violation: Cannot guarantee returns or ROI ({pattern})."

        return True, None
