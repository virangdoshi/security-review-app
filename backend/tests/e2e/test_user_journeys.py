"""
Legacy Playwright journeys — superseded by test_login_ui.py and
test_auth_integrations_journey.py (API E2E).

Kept as a skip-all module so old imports do not fail collection with outdated
selectors (localStorage JWT / dashboard routes).
"""

import pytest

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skip(
        reason="Superseded by test_login_ui.py (cookie auth) and "
        "test_auth_integrations_journey.py (API E2E journeys)"
    ),
]


def test_placeholder_skipped():
    assert True
