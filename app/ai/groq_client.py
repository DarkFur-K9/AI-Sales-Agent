"""Groq API Client Wrapper.

Provides asynchronous LLM calls with exponential backoff, rate-limit retry,
model fallback, and token usage tracking.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from groq import AsyncGroq
from app.config import get_settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger("casagrand.ai.groq")


class GroqClientWrapper:
    """Async wrapper around Groq SDK with resilience and token tracking."""

    def __init__(self, api_key: Optional[str] = None):
        settings = get_settings()
        self.api_key = api_key or settings.GROQ_API_KEY
        self.primary_model = settings.GROQ_MODEL_PRIMARY or "llama-3.3-70b-versatile"
        self.fallback_model = settings.GROQ_MODEL_FALLBACK or "llama-3.1-8b-instant"
        self._client: Optional[AsyncGroq] = None

        if self.api_key:
            self._client = AsyncGroq(api_key=self.api_key)

    @property
    def is_configured(self) -> bool:
        """Check if Groq API key is set."""
        return bool(self._client)

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: str = "auto",
        temperature: float = 0.2,
        max_retries: int = 3,
        use_fallback_model: bool = False,
    ) -> Dict[str, Any]:
        """Execute chat completion with automatic retries and fallback."""
        if not self._client:
            raise ExternalServiceError("Groq API client is not configured. GROQ_API_KEY is missing.")

        model = self.fallback_model if use_fallback_model else self.primary_model
        params: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            params["tools"] = tools
            params["tool_choice"] = tool_choice

        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                response = await self._client.chat.completions.create(**params)
                message = response.choices[0].message
                usage = response.usage

                return {
                    "message": message,
                    "content": message.content,
                    "tool_calls": getattr(message, "tool_calls", None),
                    "model": response.model,
                    "tokens_used": usage.total_tokens if usage else 0,
                    "prompt_tokens": usage.prompt_tokens if usage else 0,
                    "completion_tokens": usage.completion_tokens if usage else 0,
                }
            except Exception as e:
                last_error = e
                err_str = str(e).lower()
                logger.warning(f"Groq API attempt {attempt}/{max_retries} failed: {e}")

                # If rate limited (429), wait with backoff
                if "429" in err_str or "rate limit" in err_str:
                    wait_time = 2 ** attempt
                    logger.info(f"Rate limited. Backing off for {wait_time}s...")
                    await asyncio.sleep(wait_time)
                elif attempt < max_retries:
                    await asyncio.sleep(1.0 * attempt)

        # Fallback to smaller model if primary failed completely
        if not use_fallback_model and self.fallback_model != self.primary_model:
            logger.warning(f"Primary model {self.primary_model} failed. Retrying with fallback {self.fallback_model}...")
            return await self.chat_completion(
                messages=messages,
                tools=tools,
                tool_choice=tool_choice,
                temperature=temperature,
                max_retries=1,
                use_fallback_model=True,
            )

        raise ExternalServiceError(
            message=f"Groq API call failed after {max_retries} attempts: {last_error}",
            details={"model": model, "error": str(last_error)},
        )
