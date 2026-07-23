"""Security review regression / quality evals.

See ``test_review_quality.py`` for the harness. Golden fixtures live in
``golden/`` and are consumed deterministically (no live LLM calls); a
``StubLLMService`` supplies canned responses keyed by prompt fingerprint.
"""
