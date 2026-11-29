"""Compatibility exports for knowledge-source integration services."""

from app.services.integration_base import (
    IntegrationsIntegration,
    KnowledgeDocument,
    provider_http_timeout as _provider_http_timeout,
)
from app.services.confluence_integration import ConfluenceIntegration
from app.services.notion_integration import NotionIntegration
from app.services.integrations_manager import IntegrationsManager

__all__ = [
    "ConfluenceIntegration",
    "IntegrationsIntegration",
    "IntegrationsManager",
    "KnowledgeDocument",
    "NotionIntegration",
]
