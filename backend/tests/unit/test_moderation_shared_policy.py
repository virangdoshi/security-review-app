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


@pytest.mark.unit
@pytest.mark.asyncio
async def test_policy_update_rejects_unknown_only_thresholds():
    from fastapi import HTTPException

    from app.routers import moderation as moderation_router
    from app.services.moderation_service import ModerationService

    set_active_policy(default_moderation_policy())
    moderation_router.set_moderation_service(ModerationService(openai_client=None))

    with pytest.raises(HTTPException) as exc:
        await moderation_router.update_moderation_policy(
            moderation_router.ModerationPolicyUpdate(
                category_thresholds={"not-a-real-category": 0.1},
                default_action="block",
                enable_sanitization=True,
                enable_escalation=True,
            ),
            current_user=object(),  # require_superuser bypassed by direct call
        )
    assert exc.value.status_code == 400
    set_active_policy(default_moderation_policy())
