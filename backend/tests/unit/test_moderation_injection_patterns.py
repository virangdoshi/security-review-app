"""Regression coverage for technical documents containing security vocabulary."""

from app.services.moderation_service import (
    ModerationAction,
    ModerationResult,
    ModerationService,
)


def test_security_design_language_is_not_mistaken_for_an_injection():
    service = ModerationService(openai_client=None)
    document_excerpt = """
    Protect login and password reset endpoints from SQL injection and command
    injection. Use parameterized SELECT queries and shell-free subprocess APIs.
    The policy uses JSON objects, braces, pipes, and ampersands in examples.
    """

    assert service._detect_injection_attempts(document_excerpt) == {}


def test_obvious_injection_payloads_are_still_detected():
    service = ModerationService(openai_client=None)

    assert "sql_injection" in service._detect_injection_attempts("' OR '1'='1")
    assert "xss" in service._detect_injection_attempts('<img src=x onerror=alert(1)>')
    assert "command_injection" in service._detect_injection_attempts("; rm -rf /tmp/data")


def test_clean_moderation_result_is_allowed_even_with_block_default():
    service = ModerationService(openai_client=None)
    clean = ModerationResult(
        flagged=False,
        categories={},
        action=ModerationAction.ALLOW,
        reason="Content approved",
        confidence=0.0,
    )

    assert service._determine_action(clean) is ModerationAction.ALLOW
