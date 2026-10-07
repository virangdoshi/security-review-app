"""Shared moderation policy is visible across ModerationService instances."""

from __future__ import annotations

import pytest

from app.services.moderation_service import (
    ModerationAction,
    ModerationPolicy,
    ModerationService,
    default_moderation_policy,
    get_active_policy,
    set_active_policy,
)


@pytest.mark.unit
def test_policy_update_is_process_wide():
    set_active_policy(default_moderation_policy())
    a = ModerationService(openai_client=None)
    b = ModerationService(openai_client=None)
    updated = ModerationPolicy(
        category_thresholds={},
        default_action=ModerationAction.WARN,
        enable_sanitization=False,
        enable_escalation=False,
        log_level="debug",
    )
    a.update_policy(updated)
    assert b.policy.default_action == ModerationAction.WARN
    assert get_active_policy().enable_sanitization is False
    set_active_policy(default_moderation_policy())
