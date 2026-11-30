"""Prompt assembly manager for Casagrand AI Orchestrator.

Combines base system prompt with modular contextual modules to keep token usage compact.
"""

from pathlib import Path
from typing import Optional

PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt_file(filename: str) -> str:
    """Read prompt file safely."""
    filepath = PROMPTS_DIR / filename
    if filepath.exists():
        return filepath.read_text(encoding="utf-8").strip()
    return ""


def build_system_prompt(
    customer_segment: Optional[str] = "Residential",
    lead_stage: Optional[str] = "New",
    include_site_visit: bool = False,
    include_objection_handling: bool = True,
) -> str:
    """Assemble modular prompt dynamically based on context."""
    sections = [load_prompt_file("base_system.txt")]

    # Language adaptation is always included
    sections.append(load_prompt_file("language_detection.txt"))

    # Stage-based inclusion
    if lead_stage in ["New", "Exploring"]:
        sections.append(load_prompt_file("greeting.txt"))
        sections.append(load_prompt_file("customer_qualification.txt"))

    # Property discovery is always helpful
    sections.append(load_prompt_file("property_discovery.txt"))

    if include_objection_handling:
        sections.append(load_prompt_file("objection_handling.txt"))

    if include_site_visit or lead_stage in ["Interested", "Qualified", "Shortlisted"]:
        sections.append(load_prompt_file("site_visit.txt"))

    # Human escalation guidelines
    sections.append(load_prompt_file("human_handover.txt"))

    # Segment specific guidance
    segment_key = (customer_segment or "residential").lower()
    segment_file = f"segment_specific/{segment_key}.txt"
    segment_content = load_prompt_file(segment_file)
    if segment_content:
        sections.append(segment_content)

    return "\n\n".join(s for s in sections if s)
