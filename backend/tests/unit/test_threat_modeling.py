"""
Legacy threat-modeling test suite.

The previous version imported non-existent modules (app.models.document, SecurityService,
app.core.config, etc.) and could not be collected. Add new tests against
`app.services.threat_modeling_service` and `app.models` when needed.
"""

import pytest

pytestmark = pytest.mark.skip(
    reason="Legacy suite removed (stale imports). Replace with tests against threat_modeling_service."
)


def test_threat_modeling_placeholder():
    """Placeholder so the file remains a valid test module when un-skipped."""
    assert True
