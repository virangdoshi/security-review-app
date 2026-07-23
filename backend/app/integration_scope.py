"""Helpers for per-user knowledge integration identity (Confluence, Notion, SharePoint)."""

from __future__ import annotations

from typing import Optional, Tuple

# Slugs used in API paths and UI (one integration per type per user)
ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS = frozenset({"confluence", "notion", "sharepoint"})


def scoped_integration_name(user_id: str, integration_slug: str) -> str:
    """Stable key for IntegrationStateTable / Pinecone namespaces: '{user_id}:{slug}'."""
    return f"{user_id}:{integration_slug}"


def parse_scoped_integration_name(name: str) -> Optional[Tuple[str, str]]:
    """
    Parse scoped name into (user_id, integration_slug).
    Returns None if the string is not in scoped form (legacy global names like 'confluence-main').
    """
    if ":" not in name:
        return None
    idx = name.find(":")
    user_id = name[:idx]
    slug = name[idx + 1 :]
    if not user_id or not slug:
        return None
    return user_id, slug
