"""CrewAI tools that call GitHub's public REST API."""
from __future__ import annotations

import json
from typing import Any, Callable, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from github_client import GitHubClient, parse_repo_url


class RepoURLInput(BaseModel):
    repo_url: str = Field(..., description="Public GitHub repository URL")


class RepositoryInfoTool(BaseTool):
    name: str = "repository_info"
    description: str = "Fetch repository name, description, stars, forks, open issues, and owner from GitHub."
    args_schema: Type[BaseModel] = RepoURLInput
    client: Any = None
    activity_callback: Any = None

    def __init__(self, activity_callback: Callable[[str, str], None] | None = None):
        super().__init__(client=GitHubClient(), activity_callback=activity_callback)

    def _run(self, repo_url: str) -> str:
        if self.activity_callback:
            self.activity_callback(self.name, "Running")
        try:
            owner, repo = parse_repo_url(repo_url)
            result = self.client.get_repository(owner, repo)
            return json.dumps(result, ensure_ascii=False)
        finally:
            if self.activity_callback:
                self.activity_callback(self.name, "Completed")


class LanguageAnalyzerTool(BaseTool):
    name: str = "language_analyzer"
    description: str = "Retrieve programming languages and their byte counts from GitHub."
    args_schema: Type[BaseModel] = RepoURLInput
    client: Any = None
    activity_callback: Any = None

    def __init__(self, activity_callback: Callable[[str, str], None] | None = None):
        super().__init__(client=GitHubClient(), activity_callback=activity_callback)

    def _run(self, repo_url: str) -> str:
        if self.activity_callback:
            self.activity_callback(self.name, "Running")
        try:
            owner, repo = parse_repo_url(repo_url)
            return json.dumps(self.client.get_languages(owner, repo), ensure_ascii=False)
        finally:
            if self.activity_callback:
                self.activity_callback(self.name, "Completed")


class READMEReaderTool(BaseTool):
    name: str = "readme_reader"
    description: str = "Fetch and decode a repository README. Return the Markdown text for technical analysis."
    args_schema: Type[BaseModel] = RepoURLInput
    client: Any = None
    activity_callback: Any = None

    def __init__(self, activity_callback: Callable[[str, str], None] | None = None):
        super().__init__(client=GitHubClient(), activity_callback=activity_callback)

    def _run(self, repo_url: str) -> str:
        if self.activity_callback:
            self.activity_callback(self.name, "Running")
        try:
            owner, repo = parse_repo_url(repo_url)
            readme = self.client.get_readme(owner, repo)
            return readme[:24000] + ("\n\n[README truncated for context]" if len(readme) > 24000 else "")
        finally:
            if self.activity_callback:
                self.activity_callback(self.name, "Completed")
