"""CrewAI repository analyst with Gemini retries and model fallbacks."""
from __future__ import annotations

import os
import random
import time
from typing import Callable

from crewai import Agent, Crew, LLM, Process, Task

from tools import LanguageAnalyzerTool, READMEReaderTool, RepositoryInfoTool

# Prefer current Gemini Flash models; fallback is attempted on transient/model availability errors.
GEMINI_MODELS = ("gemini/gemini-2.5-flash", "gemini/gemini-2.5-flash-lite")


def _is_retryable(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(token in message for token in ("503", "429", "resource_exhausted", "unavailable",
                                              "rate limit", "overloaded", "service unavailable"))


class RepositoryAnalystAgent:
    """Builds one CrewAI agent and exposes repository analysis / Q&A."""

    def __init__(self, api_key: str, activity_callback: Callable[[str, str], None] | None = None):
        if not api_key or not api_key.strip():
            raise ValueError("A Gemini API key is required.")
        self.api_key = api_key.strip()
        self.tools = [
            RepositoryInfoTool(activity_callback),
            LanguageAnalyzerTool(activity_callback),
            READMEReaderTool(activity_callback),
        ]

    def _run_crew(self, repo_url: str, question: str, context: str = "") -> str:
        task_description = f"""
Analyze this public GitHub repository: {repo_url}

User request: {question}

Previously gathered repository context (may be empty):
{context[:12000]}

Use the available tools to retrieve factual repository information, language byte counts,
and README documentation. Explain the architecture, purpose, important technologies,
setup/use instructions, and limitations only when supported by tool output.
For follow-up questions, use the supplied context and call tools when more facts are needed.
Be clear when the README lacks an answer. Do not invent files, APIs, test results, or features.
Return a concise, well-structured Markdown answer.
"""
        last_error: Exception | None = None
        for model in GEMINI_MODELS:
            for attempt in range(3):
                try:
                    llm = LLM(model=model, api_key=self.api_key, temperature=0.2, timeout=90)
                    agent = Agent(
                        role="GitHub Repository Analyst",
                        goal="Produce accurate, evidence-based technical analysis of public GitHub repositories.",
                        backstory="You are a careful software analyst who verifies facts using GitHub's public API tools.",
                        llm=llm,
                        tools=self.tools,
                        verbose=False,
                        allow_delegation=False,
                    )
                    task = Task(description=task_description, expected_output="A helpful Markdown technical analysis.", agent=agent)
                    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
                    result = crew.kickoff()
                    return str(result)
                except Exception as exc:
                    last_error = exc
                    if not _is_retryable(exc):
                        # Try the next supported model only for model/service availability failures.
                        break
                    if attempt < 2:
                        time.sleep(min(2 ** attempt + random.random(), 8))
        raise RuntimeError(
            "Gemini could not complete the request after retrying supported models. "
            "Check the API key, quota, model availability, and network connection. "
            f"Details: {last_error}"
        ) from last_error

    def analyze(self, repo_url: str) -> str:
        return self._run_crew(repo_url, "Provide an initial repository overview and technical analysis.")

    def answer(self, repo_url: str, question: str, conversation_context: str = "") -> str:
        return self._run_crew(repo_url, question, conversation_context)
