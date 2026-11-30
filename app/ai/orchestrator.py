"""Central AI Orchestrator for Casagrand Sales Assistant.

Connects deterministic intent filtering, dynamic prompt construction,
Groq LLM tool-calling loop, and tool execution into a single unified turn handler.
"""

import json
import logging
from typing import Any, Dict, List, Optional
import uuid
from uuid import UUID

import asyncpg

from app.ai.groq_client import GroqClientWrapper
from app.ai.intent import IntentPreFilter
from app.ai.memory import ContextAssembler
from app.ai.prompt_builder import build_system_prompt
from app.ai.summarizer import ConversationSummarizer
from app.ai.tools.definitions import TOOL_DEFINITIONS
from app.ai.tools.executor import ToolExecutor
from app.database.connection import get_db_pool
from app.database.repositories.message_repo import MessageRepository

logger = logging.getLogger("casagrand.ai.orchestrator")


class AIOrchestrator:
    """Central AI Orchestration Engine.

    Follows spec §6, Phase 5 & Phase 6: Single orchestrator, modular instructions,
    persistent isolated customer memory, and strict anti-hallucination constraints.
    """

    def __init__(
        self,
        pool: Optional[asyncpg.Pool] = None,
        groq_client: Optional[GroqClientWrapper] = None,
        max_tool_iterations: int = 5,
    ):
        self.pool = pool or get_db_pool()
        self.groq_client = groq_client or GroqClientWrapper()
        self.max_tool_iterations = max_tool_iterations
        self.context_assembler = ContextAssembler(pool=self.pool)
        self.summarizer = ConversationSummarizer(pool=self.pool, groq_client=self.groq_client)

    async def handle_turn(
        self,
        incoming_message: str,
        customer_id: Optional[UUID] = None,
        phone_number: Optional[str] = None,
        customer_segment: str = "Residential",
        lead_stage: str = "New",
        conversation_history: Optional[List[Dict[str, str]]] = None,
        wa_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process incoming customer message and return formatted reply with telemetry."""
        # 0. Idempotent Inbound Message Persistence if customer_id is provided
        if self.pool and customer_id:
            try:
                msg_repo = MessageRepository(self.pool)
                inbound_wa_id = wa_message_id or f"inbound_{uuid.uuid4()}"
                await msg_repo.save_message(
                    customer_id=customer_id,
                    wa_message_id=inbound_wa_id,
                    direction="inbound",
                    content=incoming_message,
                )
            except Exception as e:
                logger.warning(f"Failed to record inbound message: {e}")

        # 1. Deterministic Intent Pre-filter (zero LLM token cost)
        pre_filter = IntentPreFilter.evaluate(incoming_message)
        if pre_filter and pre_filter.get("bypass_llm"):
            logger.info(f"Handled via deterministic pre-filter: {pre_filter.get('intent')}")
            reply_text = pre_filter.get("response") or ""
            if self.pool and customer_id:
                # Handle opt-out action
                if pre_filter.get("action") == "opt_out":
                    try:
                        from app.followups.service import FollowUpService
                        await FollowUpService(pool=self.pool).handle_opt_out(customer_id)
                    except Exception as e:
                        logger.warning(f"Failed to process opt-out in follow-up service: {e}")

                if reply_text:
                    try:
                        msg_repo = MessageRepository(self.pool)
                        await msg_repo.save_message(
                            customer_id=customer_id,
                            wa_message_id=f"outbound_{uuid.uuid4()}",
                            direction="outbound",
                            content=reply_text,
                            tokens_used=0,
                        )
                    except Exception as e:
                        logger.warning(f"Failed to record outbound pre-filter message: {e}")
            return {
                "reply": reply_text,
                "intent": pre_filter.get("intent"),
                "tokens_used": 0,
                "tool_calls_executed": [],
                "bypassed_llm": True,
            }

        # 2. Check if Groq client is configured
        if not self.groq_client.is_configured:
            return {
                "reply": "Vanakkam! Welcome to Casagrand. Our AI property discovery service is currently in setup mode. Please ensure GROQ_API_KEY is configured in your environment.",
                "tokens_used": 0,
                "tool_calls_executed": [],
                "error": "GROQ_API_KEY not configured",
            }

        # 3. Assemble persistent customer memory context if customer_id exists
        memory_prompt_snippet = ""
        recent_history = conversation_history or []

        if customer_id and phone_number:
            # Evaluate lead progress and stage machine
            try:
                from app.leads.service import LeadService
                lead_service = LeadService(pool=self.pool)
                current_stage, _ = await lead_service.evaluate_and_progress_lead(
                    customer_id=customer_id,
                    incoming_message=incoming_message,
                    message_count=len(recent_history) + 1,
                )
                lead_stage = current_stage
            except Exception as e:
                logger.warning(f"Error evaluating lead progress: {e}")

            customer_context = await self.context_assembler.assemble_context(
                customer_id=customer_id,
                phone_number=phone_number,
            )
            customer_segment = customer_context.customer_segment or customer_segment
            lead_stage = customer_context.lead_stage or lead_stage
            memory_prompt_snippet = ContextAssembler.format_context_for_prompt(customer_context)
            if not conversation_history and customer_context.recent_messages:
                recent_history = customer_context.recent_messages

        # 4. Assemble dynamic system prompt
        system_prompt = build_system_prompt(
            customer_segment=customer_segment,
            lead_stage=lead_stage,
            include_site_visit=("visit" in incoming_message.lower() or "book" in incoming_message.lower()),
        )
        if memory_prompt_snippet:
            system_prompt = system_prompt + "\n\n" + memory_prompt_snippet

        # 5. Prepare message list for Groq Chat Completion
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt}
        ]

        # Add recent conversation history (capped at last 5 turns)
        if recent_history:
            messages.extend(recent_history[-5:])

        # Add current user message
        messages.append({"role": "user", "content": incoming_message})

        tool_executor = ToolExecutor(pool=self.pool, customer_id=customer_id)
        executed_tools: List[str] = []
        total_tokens = 0

        # 6. Tool execution loop (up to max_tool_iterations)
        for iteration in range(self.max_tool_iterations):
            response = await self.groq_client.chat_completion(
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            total_tokens += response.get("tokens_used", 0)

            tool_calls = response.get("tool_calls")
            if not tool_calls:
                # No more tools called; model produced final text response
                reply_text = response.get("content") or ""
                await self._persist_outbound_and_summarize(customer_id, reply_text, total_tokens)
                return {
                    "reply": reply_text,
                    "tokens_used": total_tokens,
                    "tool_calls_executed": executed_tools,
                    "model": response.get("model"),
                }

            # Model requested function calls
            for tool_call in tool_calls:
                fn_name = tool_call.function.name
                executed_tools.append(fn_name)
                try:
                    args = json.loads(tool_call.function.arguments or "{}")
                except Exception:
                    args = {}

                # Execute tool
                tool_result = await tool_executor.execute(fn_name, args)

                # Feed assistant message with tool call and tool result back to history
                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [tool_call],
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": fn_name,
                    "content": json.dumps(tool_result, default=str),
                })

        # Final text-only completion if iteration ceiling reached
        final_response = await self.groq_client.chat_completion(
            messages=messages,
            temperature=0.3,
        )
        total_tokens += final_response.get("tokens_used", 0)
        final_reply = final_response.get("content") or "Thank you for sharing your preferences. Would you like me to show matching Casagrand projects?"
        await self._persist_outbound_and_summarize(customer_id, final_reply, total_tokens)

        return {
            "reply": final_reply,
            "tokens_used": total_tokens,
            "tool_calls_executed": executed_tools,
            "model": final_response.get("model"),
        }

    async def _persist_outbound_and_summarize(
        self,
        customer_id: Optional[UUID],
        reply_text: str,
        tokens_used: int,
    ) -> None:
        """Persist outbound AI message to database and trigger background summarizer if needed."""
        if not self.pool or not customer_id or not reply_text:
            return
        try:
            msg_repo = MessageRepository(self.pool)
            await msg_repo.save_message(
                customer_id=customer_id,
                wa_message_id=f"outbound_{uuid.uuid4()}",
                direction="outbound",
                content=reply_text,
                tokens_used=tokens_used,
            )
            # Check if conversation needs summarization
            await self.summarizer.summarize_if_needed(customer_id)
            # Evaluate and schedule next compliant follow-up
            try:
                from app.followups.service import FollowUpService
                await FollowUpService(pool=self.pool).evaluate_and_schedule_followup(customer_id)
            except Exception as e:
                logger.warning(f"Error evaluating follow-up for customer {customer_id}: {e}")
        except Exception as e:
            logger.warning(f"Error persisting outbound message/summary: {e}")
