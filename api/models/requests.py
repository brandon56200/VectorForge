"""Request models for API endpoints"""

from typing import Optional
from pydantic import BaseModel, HttpUrl


class RepoRequest(BaseModel):
    repo_url: HttpUrl
    force_update: bool = False


class ChangelogRequest(BaseModel):
    repo_id: str  # Repository ID like "microsoft/markitdown"
    since: str  # ISO date string like "2024-09-01"
    until: Optional[str] = None  # ISO date string, defaults to now
    max_commits: Optional[int] = 100  # Limit commits to process
    style: Optional[str] = "technical"  # "technical", "executive", "release_notes"
    use_rag: Optional[bool] = True  # Whether to use RAG for enhanced context
