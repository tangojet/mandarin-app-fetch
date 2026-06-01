"""Base platform interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Tuple

from models import SocialMediaPost


def is_empty_cdp_result(data: dict, placeholder_titles: Tuple[str, ...] = ("(无标题)",)) -> bool:
    """True if a CDP extraction returned an empty shell rather than a real post.

    This happens when the Docker browser has no logged-in session, or the note
    404'd and redirected — the page renders but yields no title, content, or
    author. Placeholder titles (e.g. "(无标题)") are treated as empty.
    """
    title = data.get("title") or ""
    for placeholder in placeholder_titles:
        title = title.replace(placeholder, "")
    if data.get("content") or title.strip():
        return False
    author_name = (data.get("author") or {}).get("name") or ""
    return author_name in ("", "unknown")


class BasePlatform(ABC):
    """Abstract base class for platform fetchers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Platform identifier, e.g. 'xhs'."""
        ...

    @abstractmethod
    async def fetch(self, url: str, max_comments: int = 10) -> SocialMediaPost:
        """Fetch a post from the given URL."""
        ...
