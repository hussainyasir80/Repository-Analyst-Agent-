"""Small, keyless client for GitHub's public REST API."""
from __future__ import annotations

import base64
import re
from typing import Any
from urllib.parse import urlparse

import requests

API_ROOT = "https://api.github.com"
TIMEOUT = 20


class GitHubAPIError(RuntimeError):
    """Raised when GitHub returns an error or an unexpected response."""


def parse_repo_url(url: str) -> tuple[str, str]:
    """Return (owner, repo) from a public GitHub repository URL."""
    value = url.strip()
    if not value:
        raise ValueError("Enter a GitHub repository URL.")
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Please enter a URL from github.com.")
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) < 2:
        raise ValueError("The URL must include an owner and repository name.")
    owner, repo = parts[0], re.sub(r"\.git$", "", parts[1])
    if not re.fullmatch(r"[A-Za-z0-9-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise ValueError("The repository URL contains invalid characters.")
    return owner, repo


class GitHubClient:
    """Unauthenticated public GitHub API client."""

    def __init__(self, timeout: int = TIMEOUT) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "RepoPilot-AI",
        })

    def _get(self, endpoint: str) -> dict[str, Any]:
        response = self.session.get(f"{API_ROOT}{endpoint}", timeout=self.timeout)
        if response.status_code == 404:
            raise GitHubAPIError("Repository or README not found. Check the URL and public access.")
        if response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
            raise GitHubAPIError("GitHub's unauthenticated API rate limit was reached. Try again later.")
        if not response.ok:
            raise GitHubAPIError(f"GitHub API error ({response.status_code}): {response.text[:250]}")
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub returned an invalid JSON response.") from exc

    @staticmethod
    def _path(owner: str, repo: str) -> str:
        return f"/repos/{owner}/{repo}"

    def get_repository(self, owner: str, repo: str) -> dict[str, Any]:
        data = self._get(self._path(owner, repo))
        return {
            "name": data.get("full_name", f"{owner}/{repo}"),
            "description": data.get("description") or "No description provided.",
            "stars": data.get("stargazers_count", 0),
            "forks": data.get("forks_count", 0),
            "open_issues": data.get("open_issues_count", 0),
            "owner": (data.get("owner") or {}).get("login", owner),
            "html_url": data.get("html_url", f"https://github.com/{owner}/{repo}"),
            "default_branch": data.get("default_branch", "main"),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
            "license": (data.get("license") or {}).get("spdx_id"),
        }

    def get_languages(self, owner: str, repo: str) -> dict[str, int]:
        return self._get(f"{self._path(owner, repo)}/languages")

    def get_readme(self, owner: str, repo: str) -> str:
        data = self._get(f"{self._path(owner, repo)}/readme")
        content = data.get("content", "")
        if data.get("encoding") != "base64" or not content:
            raise GitHubAPIError("README content is unavailable or uses an unsupported encoding.")
        try:
            return base64.b64decode(content).decode("utf-8", errors="replace")
        except (ValueError, TypeError) as exc:
            raise GitHubAPIError("Could not decode the repository README.") from exc
