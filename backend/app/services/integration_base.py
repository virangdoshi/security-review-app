"""Shared data model and protocol for knowledge-source integrations."""

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiohttp
from app.services.document_classifier import DocumentMetadata, DocumentType


def provider_http_timeout() -> aiohttp.ClientTimeout:
    """Bound outbound provider calls so list endpoints cannot hang."""
    connect = float(os.getenv("HTTP_CONNECT_TIMEOUT", "5"))
    read = float(os.getenv("INTEGRATION_HTTP_READ_TIMEOUT", "15"))
    return aiohttp.ClientTimeout(sock_connect=connect, total=connect + read)


@dataclass
class KnowledgeDocument:
    """A document returned by a knowledge-source integration."""

    id: str
    title: str
    content: str
    source_type: str
    source_url: str
    last_modified: datetime
    metadata: Dict[str, Any]
    tags: List[str]
    document_type: DocumentType = DocumentType.UNKNOWN
    document_metadata: Optional[DocumentMetadata] = None
    security_relevance: int = 0


class IntegrationsIntegration(ABC):
    """Contract implemented by each knowledge-source provider."""

    @abstractmethod
    async def authenticate(self, credentials: Dict[str, str]) -> bool:
        """Authenticate with the provider."""

    @abstractmethod
    async def search_documents(
        self, query: str, limit: int = 50, *, include_body: bool = True
    ) -> List[KnowledgeDocument]:
        """Search provider documents."""

    @abstractmethod
    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Retrieve one provider document."""

    @abstractmethod
    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List provider spaces or workspaces."""
