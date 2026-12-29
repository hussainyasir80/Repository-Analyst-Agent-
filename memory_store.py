"""Session memory and optional MongoDB Atlas persistence."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class MemoryStore:
    """MongoDB is optional; the app remains fully usable without it."""

    def __init__(self, mongo_uri: str | None = None, database: str = "repopilot") -> None:
        self.collection = None
        self.error: str | None = None
        if mongo_uri:
            try:
                from pymongo import MongoClient
                client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3500)
                client.admin.command("ping")
                self.collection = client[database]["repository_history"]
            except Exception as exc:  # optional integration must not block app
                self.error = f"MongoDB unavailable: {exc}"

    @property
    def connected(self) -> bool:
        return self.collection is not None

    def save_analysis(self, repo_url: str, summary: str, preferences: dict[str, Any] | None = None) -> None:
        if self.collection is None:
            return
        self.collection.insert_one({
            "repo_url": repo_url,
            "summary": summary[:6000],
            "preferences": preferences or {},
            "created_at": datetime.now(timezone.utc),
        })

    def recent_repositories(self, limit: int = 8) -> list[dict[str, Any]]:
        if self.collection is None:
            return []
        try:
            cursor = self.collection.find({}, {"_id": 0, "repo_url": 1, "created_at": 1}).sort("created_at", -1).limit(limit)
            return list(cursor)
        except Exception as exc:
            self.error = f"MongoDB read failed: {exc}"
            return []
