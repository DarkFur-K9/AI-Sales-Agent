"""Unit tests for Phase 5 AI Orchestration, Prompt Builder, and Intent Pre-filtering."""

import pytest
from app.ai.intent import IntentPreFilter
from app.ai.prompt_builder import build_system_prompt
from app.ai.tools.definitions import TOOL_DEFINITIONS
from app.ai.tools.executor import ToolExecutor


def test_intent_pre_filter_greetings():
    """Verify standard greetings are intercepted with zero token cost."""
    for greeting in ["hi", "Hello!", "Vanakkam", "good morning", "Hey"]:
        res = IntentPreFilter.evaluate(greeting)
        assert res is not None
        assert res["intent"] == "greeting"
        assert res["bypass_llm"] is True
        assert "Vanakkam" in res["response"]


def test_intent_pre_filter_opt_out():
    """Verify STOP / unsubscribe triggers deterministic opt-out."""
    for stop_word in ["STOP", "unsubscribe", "opt out", "cancel!"]:
        res = IntentPreFilter.evaluate(stop_word)
        assert res is not None
        assert res["intent"] == "opt_out"
        assert res["bypass_llm"] is True
        assert res.get("action") == "opt_out"


def test_intent_pre_filter_passthrough_on_property_queries():
    """Verify actual real estate enquiries bypass the pre-filter and reach LLM."""
    queries = [
        "Looking for a 2BHK in OMR under 60 Lakhs",
        "Enna price irukku Casagrand Tranquil?",
        "I want to visit the site this Saturday",
        "Can you show me villas in Perumbakkam?",
    ]
    for q in queries:
        assert IntentPreFilter.evaluate(q) is None


def test_build_system_prompt_modular_assembly():
    """Verify dynamic system prompt loads base rules and contextual sections."""
    prompt = build_system_prompt(customer_segment="Residential", lead_stage="New")
    assert "Casagrand" in prompt
    assert "AI Sales Property Assistant" in prompt
    assert "Never pretend to be a human sales executive" in prompt
    assert "Vanakkam" in prompt

    # Verify investor segment prompt contains strict return non-guarantee rule
    investor_prompt = build_system_prompt(customer_segment="Investor")
    assert "Never promise, guarantee, or state fixed percentage returns" in investor_prompt


def test_tool_definitions_structure():
    """Verify tool definitions conform to OpenAI / Groq tool schemas."""
    tool_names = [t["function"]["name"] for t in TOOL_DEFINITIONS]
    assert "search_properties" in tool_names
    assert "update_customer_profile" in tool_names
    assert "shortlist_property" in tool_names
    assert "book_site_visit" in tool_names
    assert "request_human_handover" in tool_names


@pytest.mark.asyncio
async def test_tool_executor_fallback_without_db():
    """Verify tool executor safely handles property search and bookings."""
    executor = ToolExecutor(pool=None)

    # Test site visit booking stub
    res = await executor.execute("book_site_visit", {
        "property_name": "Casagrand Eden",
        "preferred_date": "2026-12-05",
        "preferred_time": "11:00 AM",
    })
    assert res["status"] == "confirmed"
    assert res["is_simulated"] is True
    assert "Casagrand Eden" in res["message"]

    # Test human handover stub
    handover = await executor.execute("request_human_handover", {
        "reason": "Customer requested callback for price discount",
    })
    assert handover["status"] == "escalated"
    assert handover["is_simulated"] is True
