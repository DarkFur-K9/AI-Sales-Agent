"""Deterministic Intent Pre-filter.

Fast, zero-LLM-cost detection for trivial inputs like greetings,
opt-out requests, help commands, and emoji-only messages.
"""

import re
from typing import Any, Dict, Optional

GREETING_REGEX = re.compile(
    r"^(hi|hii+|hello|hey|vanakkam|namaste|good\s*(morning|afternoon|evening)|hola|start)(\s*[!.]*)*$",
    re.IGNORECASE,
)

OPT_OUT_REGEX = re.compile(
    r"^(stop|unsubscribe|cancel|opt\s*out|quit|end)(\s*[!.]*)*$",
    re.IGNORECASE,
)

HELP_REGEX = re.compile(
    r"^(help|menu|info|options)(\s*[!.]*)*$",
    re.IGNORECASE,
)


class IntentPreFilter:
    """Classifies simple messages deterministically without LLM calls."""

    @classmethod
    def evaluate(cls, message: str) -> Optional[Dict[str, Any]]:
        """Evaluate if message can be handled deterministically.

        Returns dict with action and response if matched, else None.
        """
        text = message.strip()
        if not text:
            return {
                "intent": "empty",
                "response": "Vanakkam! Welcome to Casagrand. How can I help you find your dream property today?",
                "bypass_llm": True,
            }

        # Opt-out / STOP handling
        if OPT_OUT_REGEX.match(text):
            return {
                "intent": "opt_out",
                "response": "You have been unsubscribed from proactive updates. You can still message us anytime if you need information about Casagrand properties.",
                "bypass_llm": True,
                "action": "opt_out",
            }

        # Standalone greeting handling
        if GREETING_REGEX.match(text):
            return {
                "intent": "greeting",
                "response": "Vanakkam! Welcome to Casagrand. I'm your AI property assistant. Are you looking for a home for your family, an investment property, or a commercial space?",
                "bypass_llm": True,
            }

        # Help command
        if HELP_REGEX.match(text):
            return {
                "intent": "help",
                "response": "I can help you explore Casagrand residential apartments, luxury villas, and plots across Chennai, Bengaluru, Hyderabad, Coimbatore, and Pune. Tell me your preferred city, budget, or BHK configuration to get started!",
                "bypass_llm": True,
            }

        # Non-deterministic message: must proceed to LLM Orchestrator
        return None
