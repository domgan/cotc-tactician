"""
Reasoning Pipeline for COTC team composition.

Linear pipeline that:
1. Parses user input
2. Retrieves relevant context from data
3. Assembles structured prompt
4. Calls LLM for reasoning
5. Returns structured output

The LLM is treated as ignorant - all game knowledge comes from data.
"""

import json
import logging
from typing import Protocol

from .prompts import SYSTEM_PROMPT, build_prompt
from .retrieval import RetrievalService

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    """Protocol for LLM clients."""

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Send a chat completion request."""
        ...


class OpenAIClient:
    """OpenAI API client."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gpt-4-turbo-preview",
    ):
        """
        Initialize OpenAI client.

        Args:
            api_key: OpenAI API key. If None, uses OPENAI_API_KEY env var.
            model: Model to use for completions.
        """
        import openai

        self.client = openai.OpenAI(api_key=api_key)
        self.model = model

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """Send a chat completion request."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,  # Lower temperature for more consistent reasoning
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content or ""


class OllamaClient:
    """Ollama local LLM client."""

    def __init__(
        self,
        model: str = "llama3.1",
        host: str = "http://localhost:11434",
    ):
        """
        Initialize Ollama client.

        Args:
            model: Model name to use.
            host: Ollama server host.
        """
        import ollama

        self.client = ollama.Client(host=host)
        self.model = model

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """Send a chat completion request."""
        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            options={"temperature": 0.3},
            format="json",
        )
        return response["message"]["content"]


class ReasoningPipeline:
    """
    Main reasoning pipeline for team composition.

    Flow:
    1. Parse input (boss_id or description)
    2. Retrieve context from data
    3. Build prompt with context
    4. Call LLM for analysis
    5. Parse and return structured output
    """

    def __init__(self, retrieval: RetrievalService, llm_client: LLMClient):
        """
        Initialize the reasoning pipeline.

        Args:
            retrieval: Game data access.
            llm_client: LLM client for reasoning.
        """
        self.retrieval = retrieval
        self.llm_client = llm_client

    def compose_team(
        self,
        boss_id: str | None = None,
        boss_description: str | None = None,
        available_character_ids: list[str] | None = None,
    ) -> dict:
        """
        Main entry point for team composition.

        Args:
            boss_id: ID of a known boss (exact match).
            boss_description: Free-text description for unknown boss.
            available_character_ids: List of character IDs the user has.

        Returns:
            Structured team composition recommendations.
        """
        # Step 1: Validate input
        if not boss_id and not boss_description:
            return {
                "error": "Either boss_id or boss_description must be provided.",
                "data_completeness": {"boss_data": "minimal"},
            }

        # Step 2: Retrieve context
        logger.info(
            f"Retrieving context for boss_id={boss_id}, description={boss_description[:50] if boss_description else None}"
        )

        context = self.retrieval.retrieve_context_for_boss(
            boss_id=boss_id,
            boss_description=boss_description,
            available_character_ids=available_character_ids,
        )

        if boss_id and not context["boss"]:
            return {
                "error": f"Boss '{boss_id}' not found.",
                "data_completeness": context["data_completeness"],
            }

        if not context["candidate_characters"]:
            logger.warning("No candidate characters found")
            return {
                "error": "No character data available for team composition.",
                "data_completeness": context["data_completeness"],
            }

        # Step 3: Build prompt
        user_prompt = build_prompt(context)

        logger.info(
            f"Built prompt with {len(context['candidate_characters'])} characters, "
            f"{len(context['proven_teams'])} teams"
        )

        # Step 4: Call LLM
        logger.info("Calling LLM for team composition reasoning")

        try:
            response = self.llm_client.chat(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
            )
        except Exception as e:  # Each provider raises its own error types
            logger.exception("LLM call failed")
            return {
                "error": f"LLM call failed: {str(e)}",
                "data_completeness": context["data_completeness"],
            }

        # Step 5: Parse response
        try:
            result = json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            result = None
        if not isinstance(result, dict):
            return {
                "error": "LLM did not return a JSON object",
                "raw_response": response,
                "data_completeness": context["data_completeness"],
            }

        # Add metadata
        result["_metadata"] = {
            "boss_id": boss_id,
            "boss_description": boss_description[:100] if boss_description else None,
            "characters_considered": [c.id for c in context["candidate_characters"]],
            "proven_teams_found": [t.id for t in context["proven_teams"]],
        }

        return result
