"""Unit tests for knowledge integration allowlist and scoping helpers."""

from __future__ import annotations

import pytest

from app.integration_scope import (
    ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS,
    parse_scoped_integration_name,
    scoped_integration_name,
)

pytestmark = pytest.mark.unit


class TestIntegrationScope:
    def test_allowed_slugs_are_confluence_and_notion_only(self):
        assert ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS == frozenset({"confluence", "notion"})
        assert "sharepoint" not in ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS

    def test_scoped_integration_name(self):
        assert scoped_integration_name("uid-1", "notion") == "uid-1:notion"
        assert scoped_integration_name("uid-1", "confluence") == "uid-1:confluence"

    def test_parse_scoped_name(self):
        assert parse_scoped_integration_name("uid-1:notion") == ("uid-1", "notion")
        assert parse_scoped_integration_name("confluence-main") is None
        assert parse_scoped_integration_name("") is None
        assert parse_scoped_integration_name(":notion") is None
