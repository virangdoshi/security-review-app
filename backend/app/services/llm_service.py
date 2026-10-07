"""
Enhanced LLM Service with One-Shot Optimization

Includes traditional multi-call analysis and optimized one-shot analysis capabilities
"""

import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI
import httpx

try:
    import anthropic
except Exception:
    anthropic = None
try:
    import google.genai as genai
    from google.genai import types as genai_types
except Exception:
    genai = None
    genai_types = None
from app.logging_config import get_logger
from app.models import Component, Finding, Priority, SourceType, Threat
from app.services.moderation_service import (ModerationAction,
                                             ModerationPolicy,
                                             ModerationService)
from app.services.prompts.llm_unified_prompts import (
    get_chat_system_prompt,
    get_component_extraction_system_prompt,
    get_detailed_risk_analysis_system_prompt,
    get_document_summary_system_prompt,
    get_gap_analysis_system_prompt,
    get_gpt5_elite_security_system_prompt,
    get_gpt5_mini_security_system_prompt,
    get_one_shot_comprehensive_system_prompt,
    get_security_analysis_system_prompt,
    get_stride_threat_system_prompt,
    prepare_chat_user_prompt,
    prepare_detailed_risk_analysis_user_prompt,
    prepare_document_summary_user_prompt,
    prepare_gap_analysis_user_prompt,
    prepare_gpt5_elite_security_user_prompt,
    prepare_gpt5_mini_security_user_prompt,
    prepare_one_shot_comprehensive_user_prompt,
    prepare_security_analysis_user_prompt,
    prepare_stride_threat_user_prompt,
)

logger = get_logger(__name__)


def parse_llm_json_object(raw: str) -> Dict[str, Any]:
    """Parse LLM JSON with fence stripping and json_repair fallback.

    Local models (and some cloud models) often return markdown fences,
    trailing commas, or truncated objects. Bare ``json.loads`` fails those
    and aborts the whole security review.
    """
    if raw is None:
        raise ValueError("Empty LLM JSON response")
    text = str(raw).strip()
    if not text:
        raise ValueError("Empty LLM JSON response")

    if text.startswith("```"):
        text = re.sub(r"^```(?:json|JSON)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        raise ValueError(f"LLM JSON root must be an object, got {type(parsed).__name__}")
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    try:
        from json_repair import repair_json

        repaired = repair_json(text)
        parsed = json.loads(repaired) if isinstance(repaired, str) else repaired
        if isinstance(parsed, dict):
            logger.info("LLM JSON repaired successfully (json_repair)")
            return parsed
        raise ValueError(f"Repaired LLM JSON root must be an object, got {type(parsed).__name__}")
    except Exception as exc:
        raise ValueError(f"Failed to parse LLM JSON: {exc}") from exc


def capture_raw_output(
    transaction_id: str,
    operation: str,
    provider: str,
    model: str,
    raw_response: str,
    usage: Any = None,
    api_duration_ms: int = None,
    finish_reason: str = None,
    additional_metadata: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Capture and log raw LLM output for debugging and transparency
    
    Args:
        transaction_id: Unique transaction identifier
        operation: Operation type (extract_components, analyze_security, etc.)
        provider: LLM provider (openai, anthropic, gemini, gpt-5-mini)
        model: Model name
        raw_response: Raw LLM response text
        usage: Token usage information
        api_duration_ms: API call duration in milliseconds
        finish_reason: Response finish reason
        additional_metadata: Additional metadata to capture
    
    Returns:
        Dict containing raw output capture metadata
    """
    raw_output_capture = {
        'transaction_id': transaction_id,
        'timestamp': datetime.utcnow().isoformat(),
        'model': model,
        'provider': provider,
        'operation': operation,
        'raw_response': raw_response,
        'response_length': len(raw_response),
        'usage': {
            'prompt_tokens': getattr(usage, 'prompt_tokens', None) if usage else None,
            'completion_tokens': getattr(usage, 'completion_tokens', None) if usage else None,
            'total_tokens': getattr(usage, 'total_tokens', None) if usage else None,
            'input_tokens': getattr(usage, 'input_tokens', None) if usage else None,
            'output_tokens': getattr(usage, 'output_tokens', None) if usage else None,
        } if usage else None,
        'api_duration_ms': api_duration_ms,
        'finish_reason': finish_reason,
        'captured_at': datetime.utcnow().isoformat()
    }
    
    # Add any additional metadata
    if additional_metadata:
        raw_output_capture.update(additional_metadata)
    
    # Log raw output capture details
    logger.info("📝 Raw Output Captured", {
        'transaction_id': transaction_id,
        'operation': operation,
        'provider': provider,
        'model': model,
        'capture_timestamp': raw_output_capture['timestamp'],
        'raw_length': len(raw_response),
        'has_usage': bool(usage),
        'finish_reason': finish_reason,
        'api_duration_ms': api_duration_ms
    })
    
    # Log full content if tracing is enabled
    trace_llm_full = os.getenv("TRACE_LLM_FULL", "false").lower() == "true"
    if trace_llm_full:
        logger.info("📖 LLM Full Response Content", {
            'transaction_id': transaction_id,
            'full_response': raw_response,
            'raw_capture_metadata': raw_output_capture
        })
    
    return raw_output_capture

class LLMService:
    def __init__(
        self,
        user_openai_key: Optional[str] = None,
        user_anthropic_key: Optional[str] = None,
        user_gemini_key: Optional[str] = None,
        moderation_policy: Optional[ModerationPolicy] = None,
        local_base_url: Optional[str] = None,
        local_model: Optional[str] = None,
        local_api_key: Optional[str] = None,
    ):
        from app.config import get_settings
        from app.services.local_llm import (
            openai_compat_base_url,
            resolve_local_llm_config,
            validate_local_llm_base_url,
        )

        _s = get_settings()
        # Check database first for OpenAI key
        db_openai_key = self._get_openai_key_from_database()
        env_openai_key = _s.openai_api_key or os.getenv("OPENAI_API_KEY")
        
        # Priority: user key > database > environment
        openai_key = user_openai_key or db_openai_key or env_openai_key
        anthropic_key = user_anthropic_key or _s.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY")
        gemini_key = user_gemini_key or _s.gemini_api_key or os.getenv("GEMINI_API_KEY")
        
        # Track credential source for logging
        if openai_key:
            if user_openai_key:
                self._openai_key_source = "user_provided"
            elif db_openai_key:
                self._openai_key_source = "database"
            else:
                self._openai_key_source = "environment"
        else:
            self._openai_key_source = None
            
        if anthropic_key:
            if user_anthropic_key:
                self._anthropic_key_source = "user_provided"
            else:
                self._anthropic_key_source = "environment"
        else:
            self._anthropic_key_source = None
            
        if gemini_key:
            if user_gemini_key:
                self._gemini_key_source = "user_provided"
            else:
                self._gemini_key_source = "environment"
        else:
            self._gemini_key_source = None
        
        self.default_provider = _s.default_llm_provider or os.getenv("DEFAULT_LLM_PROVIDER", "openai")
        self.default_model = os.getenv("DEFAULT_LLM_MODEL", "gpt-5.4")
        
        # Initialize every provider for which we have a key (so UI/DB provider choice works)
        self.openai_client = None
        self.anthropic_client = None
        self.gemini_client = None
        self.openai_responses_client = None
        self.local_client = None
        self.local_model = None
        self.local_base_url = None
        
        if openai_key:
            try:
                # Long read timeout: security reviews with reasoning models can
                # sit silent >60s before headers; the previous default caused
                # RemoteProtocolError / "Connection error" mid-analysis.
                openai_timeout = httpx.Timeout(600.0, connect=30.0)
                self.openai_client = AsyncOpenAI(
                    api_key=openai_key, timeout=openai_timeout
                )
                try:
                    from openai import OpenAI
                    self.openai_responses_client = OpenAI(
                        api_key=openai_key, timeout=openai_timeout
                    )
                except Exception as e:
                    logger.debug(f"OpenAI Responses client skip: {e}")
                logger.info("OpenAI client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
        if anthropic_key and anthropic:
            try:
                self.anthropic_client = anthropic.AsyncAnthropic(api_key=anthropic_key)
                logger.info("Anthropic client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Anthropic client: {e}")
        if gemini_key and genai:
            try:
                os.environ['GEMINI_API_KEY'] = gemini_key
                self.gemini_client = genai.Client()
                logger.info("Gemini client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Gemini client: {e}")

        local_cfg = resolve_local_llm_config(
            user_base_url=local_base_url,
            user_model=local_model,
            user_api_key=local_api_key,
        )
        if local_cfg["configured"]:
            try:
                validated = validate_local_llm_base_url(local_cfg["base_url"])
                self.local_base_url = validated
                self.local_model = local_cfg["model"]
                # Long read timeout for slow local generation; no retries so a
                # ReadTimeout does not restart a multi-minute Ollama job.
                self.local_client = AsyncOpenAI(
                    api_key=local_cfg["api_key"],
                    base_url=openai_compat_base_url(validated),
                    timeout=float(local_cfg["timeout_seconds"]),
                    max_retries=0,
                )
                logger.info(
                    "Local LLM client initialized",
                    {"base_url": validated, "model": self.local_model},
                )
            except Exception as e:
                logger.error(f"Failed to initialize local LLM client: {e}")
                self.local_client = None
        
        # Do not remap default_provider across vendors — fail later if that client is missing.
        if not (
            self.openai_client
            or self.anthropic_client
            or self.gemini_client
            or self.local_client
        ):
            logger.warning("No LLM provider available; add at least one API key or configure local LLM")
        elif self.default_provider == "openai" and not self.openai_client:
            logger.warning(
                "DEFAULT_LLM_PROVIDER=openai but OpenAI client is not configured; "
                "requests will fail until an OpenAI key is added (no cross-provider fallback)"
            )
        elif self.default_provider == "anthropic" and not self.anthropic_client:
            logger.warning(
                "DEFAULT_LLM_PROVIDER=anthropic but Anthropic client is not configured; "
                "requests will fail until an Anthropic key is added (no cross-provider fallback)"
            )
        elif self.default_provider == "gemini" and not self.gemini_client:
            logger.warning(
                "DEFAULT_LLM_PROVIDER=gemini but Gemini client is not configured; "
                "requests will fail until a Gemini key is added (no cross-provider fallback)"
            )
        elif self.default_provider == "local" and not self.local_client:
            logger.warning(
                "DEFAULT_LLM_PROVIDER=local but local LLM client is not configured; "
                "set LOCAL_LLM_BASE_URL and LOCAL_LLM_MODEL (or Settings)"
            )
        
        # Always construct moderation so Gemini/Anthropic/local paths still enforce policy.
        # Without an OpenAI client, OpenAI category checks fail closed in production-like envs.
        self.moderation_service = ModerationService(
            openai_client=self.openai_client,
            policy=moderation_policy,
        )

        # Log initialization (replacing __post_init__)
        logger.info("LLMService initialized", {
            'openai_configured': bool(self.openai_client),
            'openai_source': getattr(self, '_openai_key_source', None),
            'anthropic_configured': bool(self.anthropic_client),
            'anthropic_source': getattr(self, '_anthropic_key_source', None),
            'gemini_configured': bool(self.gemini_client),
            'gemini_source': getattr(self, '_gemini_key_source', None),
            'local_configured': bool(self.local_client),
            'local_model': self.local_model,
            'openai_responses_configured': bool(self.openai_responses_client),
            'default_provider': self.default_provider,
            'using_user_keys': bool(
                self.openai_client or self.anthropic_client or self.gemini_client or self.local_client
            ),
            'moderation_enabled': bool(self.moderation_service),
            'moderation_openai_client': bool(self.openai_client),
        })

    def configure_local(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        """(Re)configure the OpenAI-compatible local client from settings."""
        from app.services.local_llm import (
            openai_compat_base_url,
            resolve_local_llm_config,
            validate_local_llm_base_url,
        )

        local_cfg = resolve_local_llm_config(
            user_base_url=base_url,
            user_model=model,
            user_api_key=api_key,
        )
        self.local_client = None
        self.local_model = None
        self.local_base_url = None
        if not local_cfg["configured"]:
            return
        try:
            validated = validate_local_llm_base_url(local_cfg["base_url"])
            self.local_base_url = validated
            self.local_model = local_cfg["model"]
            self.local_client = AsyncOpenAI(
                api_key=local_cfg["api_key"],
                base_url=openai_compat_base_url(validated),
                timeout=float(local_cfg["timeout_seconds"]),
                max_retries=0,
            )
        except Exception as e:
            logger.error(f"Failed to configure local LLM client: {e}")
            self.local_client = None
    
    def _get_openai_key_from_database(self) -> Optional[str]:
        """Get OpenAI API key from database"""
        try:
            from app.credentials_service import IntegrationCredentialsService
            from app.database import SessionLocal

            db = SessionLocal()
            try:
                return IntegrationCredentialsService.get_openai_key(db)
            finally:
                db.close()
        except Exception as e:
            logger.warning(f"Failed to get OpenAI key from database: {e}")
            return None
    
    def _get_gemini_key_from_database(self) -> Optional[str]:
        """Get Gemini API key from database"""
        try:
            from app.credentials_service import IntegrationCredentialsService
            from app.database import SessionLocal

            db = SessionLocal()
            try:
                # Try to get Gemini key - using the same method as OpenAI for now
                # In a real implementation, you'd add a specific method for Gemini
                return IntegrationCredentialsService.get_integration_key(db, "google")
            finally:
                db.close()
        except Exception as e:
            logger.warning(f"Failed to get Gemini key from database: {e}")
            return None
    
    def update_api_keys(self, openai_key: Optional[str] = None, anthropic_key: Optional[str] = None, gemini_key: Optional[str] = None):
        """Update API keys dynamically"""
        if openai_key:
            self.openai_client = AsyncOpenAI(api_key=openai_key)
            self._openai_key_source = "user_provided" if openai_key else self._openai_key_source
            self.moderation_service = ModerationService(
                openai_client=self.openai_client,
                policy=self.moderation_service.policy if self.moderation_service else None,
            )

        if anthropic_key:
            self.anthropic_client = anthropic.AsyncAnthropic(api_key=anthropic_key)
            self._anthropic_key_source = "user_provided" if anthropic_key else self._anthropic_key_source
        
        if gemini_key and genai:
            try:
                # Set the API key in environment for the client to pick up automatically
                os.environ['GEMINI_API_KEY'] = gemini_key
                self.gemini_client = genai.Client()
                self._gemini_key_source = "user_provided" if gemini_key else self._gemini_key_source
                logger.info("Gemini client updated successfully")
            except Exception as e:
                logger.error(f"Failed to update Gemini client: {e}")
                self.gemini_client = None
        
        logger.info("LLM API keys updated", {
            'openai_updated': bool(openai_key),
            'anthropic_updated': bool(anthropic_key),
            'gemini_updated': bool(gemini_key)
        })
    
    async def _apply_moderation_if_enabled(self, content: str, context: str, user_id: Optional[str] = None) -> str:
        """Apply input moderation if moderation service is enabled"""
        if not self.moderation_service:
            from app.config import is_production_like

            if is_production_like():
                raise ValueError("Content moderation unavailable")
            return content

        try:
            result = await self.moderation_service.moderate_input(
                content=content,
                context=context,
                user_id=user_id
            )
            if result.action == ModerationAction.BLOCK:
                raise ValueError(
                    result.reason or "Content blocked by moderation policy"
                )
            return result.sanitized_content if result.sanitized_content is not None else content
        except ValueError:
            raise
        except Exception as e:
            from app.config import is_production_like

            if is_production_like():
                logger.error("Input moderation failed closed in production: %s", e)
                raise ValueError("Content moderation unavailable") from e
            logger.warning(f"Moderation failed, proceeding with original content: {e}")
            return content
    
    async def _apply_output_moderation_if_enabled(self, content: str, context: str, user_id: Optional[str] = None) -> str:
        """Apply output moderation if moderation service is enabled"""
        if not self.moderation_service:
            from app.config import is_production_like

            if is_production_like():
                return (
                    "Response blocked by content moderation policy. "
                    "Reason: moderation unavailable."
                )
            return content

        try:
            result = await self.moderation_service.moderate_output(
                content=content,
                context=context,
                user_id=user_id
            )
            
            if result.action == ModerationAction.BLOCK:
                logger.warning("LLM output blocked by moderation: %s", result.reason)
                return (
                    "Response blocked by content moderation policy. "
                    f"Reason: {result.reason or 'policy violation'}."
                )
            elif result.action == ModerationAction.SANITIZE:
                logger.warning(f"LLM output sanitized: {result.reason}")
                return result.sanitized_content or content
            elif result.action == ModerationAction.WARN:
                logger.warning(f"LLM output warning: {result.reason}")
                return content
            else:
                return content
                
        except Exception as e:
            from app.config import is_production_like

            if is_production_like():
                logger.error("Output moderation failed closed in production: %s", e)
                return "Response withheld: content moderation unavailable."
            logger.error(f"Output moderation failed: {e}")
            return content

    def _resolve_provider(self, provider: Optional[str]) -> str:
        return (provider or self.default_provider or "openai").lower()

    def _openai_compat_runtime(
        self, provider: str, default_cloud_model: str
    ) -> tuple:
        """
        Return (client, model, is_local, provider_label) for OpenAI Chat Completions
        or an OpenAI-compatible local harness.
        """
        if provider == "local":
            if not self.local_client or not self.local_model:
                raise ValueError(
                    "Local LLM is selected but not configured. "
                    "Set base URL and model in Settings."
                )
            return self.local_client, self.local_model, True, "local"
        if not self.openai_client:
            raise ValueError(
                "OpenAI provider is selected but OpenAI client is not configured. "
                "Add an OpenAI API key or switch provider."
            )
        return self.openai_client, default_cloud_model, False, "openai"

    async def _chat_completions_create(
        self,
        *,
        client,
        model: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        is_local: bool = False,
        json_object: bool = False,
        temperature: Optional[float] = None,
    ):
        """Chat Completions with local-friendly kwargs (max_tokens, optional json_object)."""
        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if is_local:
            kwargs["max_tokens"] = max_tokens
            # Ollama OpenAI-compat extras (keep model hot; disable thinking so
            # reasoning models don't burn max_tokens and leave content empty).
            # Native /api/chat uses think=false; /v1 honors reasoning_effort.
            extra_body: Dict[str, Any] = {}
            keep_alive = os.getenv("LOCAL_LLM_KEEP_ALIVE", "2h").strip()
            if keep_alive:
                extra_body["keep_alive"] = keep_alive
            reasoning_effort = os.getenv(
                "LOCAL_LLM_REASONING_EFFORT", "none"
            ).strip()
            if reasoning_effort:
                extra_body["reasoning_effort"] = reasoning_effort
            if extra_body:
                kwargs["extra_body"] = extra_body
            # Prefer deterministic JSON from small local models.
            if temperature is None:
                kwargs["temperature"] = 0
        else:
            kwargs["max_completion_tokens"] = max_tokens

        if json_object and not is_local:
            kwargs["response_format"] = {"type": "json_object"}
            return await client.chat.completions.create(**kwargs)

        if json_object and is_local:
            # Some Ollama models accept response_format but still return empty
            # message.content (e.g. when thinking isn't disabled). Retry without
            # the format constraint when that happens.
            try:
                response = await client.chat.completions.create(
                    **kwargs, response_format={"type": "json_object"}
                )
            except Exception as e:
                logger.debug(
                    "Local LLM rejected response_format=json_object; retrying without: %s",
                    e,
                )
                return await client.chat.completions.create(**kwargs)

            if self._assistant_text(response):
                return response
            logger.warning(
                "Local LLM returned empty content with response_format=json_object; "
                "retrying without format constraint (model=%s)",
                model,
            )
            return await client.chat.completions.create(**kwargs)

        return await client.chat.completions.create(**kwargs)

    @staticmethod
    def _assistant_text(response) -> str:
        """Extract assistant text; fall back to reasoning if content is empty."""
        try:
            if not response or not getattr(response, "choices", None):
                return ""
            message = response.choices[0].message
        except Exception:
            return ""
        content = (getattr(message, "content", None) or "").strip()
        if content:
            return content
        for attr in ("reasoning", "reasoning_content"):
            alt = getattr(message, attr, None)
            if isinstance(alt, str) and alt.strip():
                return alt.strip()
        return ""

    def _require_openai_for_provider(self, provider: str, operation: str) -> None:
        """Fail closed: never silently run OpenAI when another provider was selected."""
        if provider == "anthropic":
            raise ValueError(
                f"Anthropic provider is selected but Anthropic is not implemented for {operation}. "
                "Switch the LLM provider to OpenAI or Gemini."
            )
        if provider == "gemini":
            raise ValueError(
                "Gemini provider is selected but Gemini client is not configured. "
                "Add a Gemini API key or switch provider."
            )
        if provider == "local":
            if not self.local_client or not self.local_model:
                raise ValueError(
                    "Local LLM is selected but not configured. "
                    "Set base URL and model in Settings."
                )
            return
        if provider not in ("openai", "gpt-5-mini"):
            raise ValueError(
                f"Unsupported LLM provider '{provider}' for {operation}. "
                "Use openai, gemini, local, or gpt-5-mini."
            )
        if provider == "gpt-5-mini" and not self.openai_responses_client and not self.openai_client:
            raise ValueError(
                "OpenAI provider is selected but OpenAI client is not configured. "
                "Add an OpenAI API key or switch provider."
            )
        if provider == "openai" and not self.openai_client:
            raise ValueError(
                "OpenAI provider is selected but OpenAI client is not configured. "
                "Add an OpenAI API key or switch provider."
            )
    
    async def extract_components(self, content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> List[Component]:
        """Extract system components using LLM"""
        provider = self._resolve_provider(provider)
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._extract_components_with_gpt5_mini(content, user_id)
        if provider == "gemini" and self.gemini_client:
            return await self._extract_components_with_gemini(content, user_id or "default")
        self._require_openai_for_provider(provider, "component extraction")
        client, model_name, is_local, provider_label = self._openai_compat_runtime(
            provider, "gpt-4o-mini"
        )

        logger.debug(f"Extracting components with {provider_label}", {
            'content_length': len(content),
            'content_preview': content[:200] + "..." if len(content) > 200 else content
        })
        
        try:
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=content,
                context="component_extraction",
                user_id=user_id
            )

            trace_llm = os.getenv("TRACE_LLM", "false").lower() == "true"
            trace_llm_context = os.getenv("TRACE_LLM_CONTEXT", "false").lower() == "true"

            if trace_llm:
                logger.info("LLM request: extract_components", {
                    'provider': provider_label,
                    'model': model_name,
                    'user_id': user_id,
                    'input_length': len(moderated_content)
                })
            if trace_llm_context:
                logger.info("LLM context: extract_components", {
                    'user_id': user_id,
                    'content': moderated_content
                })

            transaction_id = str(uuid.uuid4())
            api_started = datetime.utcnow()
            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": get_component_extraction_system_prompt()},
                    {"role": "user", "content": moderated_content},
                ],
                max_tokens=4000,
                is_local=is_local,
                json_object=True,
            )
            api_call_duration = int((datetime.utcnow() - api_started).total_seconds() * 1000)
            
            raw_result = self._assistant_text(response)
            usage = getattr(response, "usage", None)
            trace_llm_full = os.getenv("TRACE_LLM_FULL", "false").lower() == "true"
            
            # Always capture raw output for debugging and transparency
            raw_output_capture = capture_raw_output(
                transaction_id=transaction_id,
                operation='extract_components',
                provider=provider_label,
                model=model_name,
                raw_response=raw_result,
                usage=usage,
                api_duration_ms=api_call_duration,
                finish_reason=response.choices[0].finish_reason if response.choices and len(response.choices) > 0 else None
            )
            
            logger.info(f"LLM component extraction response - Model: {model_name}, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
            if trace_llm_full:
                logger.info(" LLM Full Response Content", {
                    'transaction_id': transaction_id,
                    'full_response': raw_result,
                    'raw_capture_metadata': raw_output_capture
                })
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="component_extraction_result",
                user_id=user_id
            )
            
            result = parse_llm_json_object(moderated_result)
            components = [
                Component(**comp) for comp in result.get("components", [])
            ]
            
            logger.info(f"Components extracted with {provider_label}", {
                'component_count': len(components),
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown',
                'raw_output_captured': True,
                'raw_output_length': len(raw_result)
            })
            
            # Return components with raw output for transparency and debugging
            return components, raw_result
            
        except Exception as e:
            logger.error(f"Failed to extract components with {provider_label}: {e}")
            raise
    
    async def analyze_threats(self, components: List[Component], content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> List[Threat]:
        """Analyze threats using STRIDE framework with detailed analysis"""
        provider = self._resolve_provider(provider)
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._generate_threats_with_gpt5_mini(content, components, user_id)
        if provider == "gemini" and self.gemini_client:
            return await self._analyze_threats_with_gemini(components, content, user_id or "default")
        self._require_openai_for_provider(provider, "threat analysis")
        client, model_name, is_local, provider_label = self._openai_compat_runtime(
            provider, "gpt-5.1"
        )

        logger.debug(f"Analyzing threats with {provider_label}", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        try:
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=content,
                context="threat_analysis",
                user_id=user_id
            )

            components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
            system_prompt = get_stride_threat_system_prompt()
            user_prompt = prepare_stride_threat_user_prompt(components_text, moderated_content, max_content_length=3000)
            
            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=6000,
                is_local=is_local,
                json_object=True,
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM STRIDE threat analysis response - Model: {model_name}, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="threat_analysis_result",
                user_id=user_id
            )
            
            result = parse_llm_json_object(moderated_result)
            threats = [
                Threat(**threat) for threat in result.get("threats", [])
            ]
            
            logger.info(f"Threats analyzed with {provider_label}", {
                'threat_count': len(threats),
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown',
                'raw_output_captured': True,
                'raw_output_length': len(raw_result)
            })
            
            # Return threats with raw output for transparency and debugging
            return threats, raw_result
            
        except Exception as e:
            logger.error(f"Failed to analyze threats with {provider_label}: {e}")
            raise
    
    async def analyze_security(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, provider: Optional[str] = None) -> Dict[str, Any]:
        """Analyze security requirements and generate findings with detailed analysis"""
        provider = self._resolve_provider(provider)

        if provider == "openai" and not self.openai_client:
            raise ValueError("OpenAI client is not configured. Please add an OpenAI API key.")
        elif provider == "anthropic" and not self.anthropic_client:
            raise ValueError("Anthropic client is not configured. Please add an Anthropic API key.")
        elif provider == "gemini" and not self.gemini_client:
            raise ValueError("Gemini client is not configured. Please add a Google API key.")
        elif provider == "gpt-5-mini" and not self.openai_responses_client:
            raise ValueError("GPT-5-mini is not configured. Please add an OpenAI API key.")
        elif provider == "local" and (not self.local_client or not self.local_model):
            raise ValueError("Local LLM is not configured. Set base URL and model in Settings.")

        if provider == "gemini":
            return await self._analyze_security_with_gemini(
                components, content, user_id, context_chunks, include_document_summary=False
            )
        if provider == "anthropic":
            return await self._analyze_security_with_anthropic(
                components, content, user_id, context_chunks, include_document_summary=False
            )
        if provider == "gpt-5-mini":
            return await self._analyze_security_with_gpt5_mini(
                components, content, user_id, context_chunks, include_document_summary=False
            )
        if provider not in ("openai", "local"):
            raise ValueError(
                f"Unsupported LLM provider '{provider}'. Use openai, anthropic, gemini, local, or gpt-5-mini."
            )
        return await self._analyze_security_with_openai(
            components, content, user_id, context_chunks, include_document_summary=False,
            use_local=(provider == "local"),
        )
    
    async def _analyze_security_with_openai(
        self,
        components: List[Component],
        content: str,
        user_id: Optional[str] = None,
        context_chunks: Optional[List[Dict[str, Any]]] = None,
        include_document_summary: bool = True,
        use_local: bool = False,
    ) -> Dict[str, Any]:
        """Analyze security using OpenAI or an OpenAI-compatible local LLM."""
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        context_text = ""
        if context_chunks:
            context_text = "\n\n### CONTEXT (Internal Knowledge Base & ASVS):\n"
            for i, chunk in enumerate(context_chunks[:10], 1):
                source_type = chunk.get('source_type', 'UNKNOWN')
                doc_title = chunk.get('title', 'Untitled')
                url = chunk.get('url', '')
                content_snippet = chunk.get('content', '')[:500]
                context_text += f"""
{i}. [{source_type}] {doc_title}
   URL: {url}
   Content: {content_snippet}...
"""
        system_prompt = get_security_analysis_system_prompt()
        user_prompt = prepare_security_analysis_user_prompt(content, components_text, context_text)
        
        try:
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=user_prompt,
                context="security_review_analysis",
                user_id=user_id
            )

            trace_llm = os.getenv("TRACE_LLM", "false").lower() == "true"
            trace_llm_context = os.getenv("TRACE_LLM_CONTEXT", "false").lower() == "true"

            provider_key = "local" if use_local else "openai"
            client, model_name, is_local, provider_label = self._openai_compat_runtime(
                provider_key,
                self.default_model or "gpt-5.4",
            )
            if use_local:
                model_name = self.local_model

            if trace_llm:
                logger.info("LLM request: analyze_security", {
                    'provider': provider_label,
                    'model': model_name,
                    'user_id': user_id,
                    'input_length': len(moderated_content),
                    'document_chars_in_prompt': len(content),
                    'has_context': bool(context_chunks)
                })
            if trace_llm_context:
                logger.info("LLM context: analyze_security", {
                    'user_id': user_id,
                    'content': moderated_content[:1000]
                })

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": moderated_content},
            ]
            # Reasoning models spend completion tokens on
            # reasoning first; a low cap can yield finish_reason=length with
            # empty message.content. Budget generously, then fall back.
            max_completion_tokens = int(
                os.getenv("OPENAI_SECURITY_MAX_COMPLETION_TOKENS", "64000")
            )
            # Local models: keep output bounded so generation finishes inside
            # LOCAL_LLM_TIMEOUT_SECONDS (16k tokens on a 14B model often exceeds 5–10 min).
            if is_local:
                local_cap = int(os.getenv("LOCAL_LLM_SECURITY_MAX_TOKENS", "4096"))
                max_completion_tokens = min(max_completion_tokens, max(1024, local_cap))
            else:
                # Chat Completions + huge budgets (e.g. 64k) on preview reasoning
                # models frequently disconnect mid-stream; keep a safer cap unless
                # the operator explicitly raises the env var above this.
                cloud_cap = int(
                    os.getenv("OPENAI_SECURITY_CHAT_MAX_COMPLETION_TOKENS", "16384")
                )
                max_completion_tokens = min(max_completion_tokens, max(2048, cloud_cap))

            async def _run_security_completion(active_model: str):
                return await self._chat_completions_create(
                    client=client,
                    model=active_model,
                    messages=messages,
                    max_tokens=max_completion_tokens,
                    is_local=is_local,
                    json_object=True,
                )

            try:
                response = await _run_security_completion(model_name)
            except Exception as first_err:
                err_name = type(first_err).__name__
                err_l = str(first_err).lower()
                is_conn = (
                    "connection" in err_l
                    or "disconnect" in err_l
                    or "timeout" in err_l
                    or "remoteprotocol" in err_name.lower()
                    or err_name
                    in (
                        "APIConnectionError",
                        "APITimeoutError",
                        "RemoteProtocolError",
                        "ReadTimeout",
                        "ConnectTimeout",
                    )
                )
                fallback_model = os.getenv("OPENAI_SECURITY_FALLBACK_MODEL", "gpt-4o")
                if (
                    not is_local
                    and is_conn
                    and fallback_model
                    and fallback_model != model_name
                ):
                    logger.warning(
                        "Security analysis connection failure; retrying with fallback model",
                        {
                            "model": model_name,
                            "fallback_model": fallback_model,
                            "error": str(first_err),
                            "error_type": err_name,
                        },
                    )
                    model_name = fallback_model
                    response = await _run_security_completion(model_name)
                else:
                    raise

            choice = response.choices[0] if response.choices else None
            raw = self._assistant_text(response)
            finish_reason = getattr(choice, "finish_reason", None) if choice else None
            usage = getattr(response, "usage", None)
            reasoning_tokens = None
            if usage is not None:
                details = getattr(usage, "completion_tokens_details", None)
                reasoning_tokens = getattr(details, "reasoning_tokens", None) if details else None

            if not raw.strip() and not is_local:
                fallback_model = os.getenv("OPENAI_SECURITY_FALLBACK_MODEL", "gpt-4o")
                logger.warning(
                    "Security analysis returned empty content; retrying with fallback model",
                    {
                        "model": model_name,
                        "finish_reason": finish_reason,
                        "reasoning_tokens": reasoning_tokens,
                        "completion_tokens": getattr(usage, "completion_tokens", None) if usage else None,
                        "fallback_model": fallback_model,
                    },
                )
                if fallback_model and fallback_model != model_name:
                    response = await _run_security_completion(fallback_model)
                    choice = response.choices[0] if response.choices else None
                    raw = self._assistant_text(response)
                    finish_reason = getattr(choice, "finish_reason", None) if choice else None
                    model_name = fallback_model

            if not raw.strip():
                raise ValueError(
                    f"Security analysis model returned empty content "
                    f"(model={model_name}, finish_reason={finish_reason}, "
                    f"reasoning_tokens={reasoning_tokens}). "
                    f"Increase OPENAI_SECURITY_MAX_COMPLETION_TOKENS or switch model."
                )

            logger.info(
                f"LLM security analysis response - Model: {model_name}, Length: {len(raw)}, "
                f"User: {user_id}, finish_reason: {finish_reason}, "
                f"Preview: {raw[:200] + '...' if len(raw) > 200 else raw}"
            )
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw,
                context="security_review_analysis_result",
                user_id=user_id
            )
            
            result = parse_llm_json_object(moderated_result)
            parsed_threats = result.get("threats", []) or []
            findings = []
            
            # Extract document summary for logging
            doc_summary = result.get("document_summary", {})
            logger.info("Document summary generated", {
                'purpose': doc_summary.get('purpose', 'N/A')[:100],
                'components_count': len(doc_summary.get('key_components', [])),
                'controls_count': len(doc_summary.get('existing_controls', []))
            })
            
            finding_items = result.get("findings", [])
            for finding_data in finding_items:
                # Convert string priority to enum
                priority = Priority.P1
                if finding_data.get("priority") == "P0":
                    priority = Priority.P0
                elif finding_data.get("priority") == "P2":
                    priority = Priority.P2
                elif finding_data.get("priority") == "P3":
                    priority = Priority.P3
                
                # Determine source type from source object
                source_obj = finding_data.get("source", {})
                source_type = SourceType.INTERNAL_MANDATORY
                if source_obj and source_obj.get("type") == "EXTERNAL_ASVS":
                    source_type = SourceType.EXTERNAL_STANDARD
                elif finding_data.get("source_type") == "best_practice":
                    source_type = SourceType.BEST_PRACTICE
                
                # Extract enhanced fields
                attack_vector = finding_data.get("attack_vector", {})
                impact_analysis = finding_data.get("impact_analysis", {})
                recommendation_obj = finding_data.get("recommendation", {})
                
                # Handle recommendation as either string or object
                if isinstance(recommendation_obj, dict):
                    recommendation_text = recommendation_obj.get("summary", "")
                    if recommendation_obj.get("detailed_steps"):
                        recommendation_text += "\n\nDetailed Steps:\n" + "\n".join(recommendation_obj.get("detailed_steps", []))
                    if recommendation_obj.get("fix_code"):
                        recommendation_text += "\n\nFix Code:\n" + recommendation_obj.get("fix_code", "")
                else:
                    recommendation_text = recommendation_obj or ""
                
                # Build comprehensive metadata with enhanced fields
                metadata = {
                    "document_summary": doc_summary,
                    "estimated_effort": finding_data.get("estimated_effort"),
                    "estimated_hours": finding_data.get("estimated_hours"),
                    "business_impact": finding_data.get("business_impact"),
                    "code_snippet": finding_data.get("code_snippet"),
                    "risk_classification": finding_data.get("risk_classification"),
                    "risk_justification": finding_data.get("risk_justification"),
                    "file_path": finding_data.get("file_path"),
                    "line_numbers": finding_data.get("line_numbers"),
                    "asvs_category": finding_data.get("asvs_category"),
                    "mitre_attack_techniques": finding_data.get("mitre_attack_techniques", []),
                    "cwe_id": finding_data.get("cwe_id"),
                    "attack_vector": {
                        "description": attack_vector.get("description", ""),
                        "steps": attack_vector.get("steps", []),
                        "preconditions": attack_vector.get("preconditions", []),
                        "complexity": attack_vector.get("complexity", ""),
                        "proof_of_concept": attack_vector.get("proof_of_concept", "")
                    } if attack_vector else None,
                    "impact_analysis": {
                        "confidentiality": impact_analysis.get("confidentiality", ""),
                        "integrity": impact_analysis.get("integrity", ""),
                        "availability": impact_analysis.get("availability", ""),
                        "scope": impact_analysis.get("scope", ""),
                        "data_sensitivity": impact_analysis.get("data_sensitivity", ""),
                        "compliance_impact": impact_analysis.get("compliance_impact", ""),
                        "business_impact": impact_analysis.get("business_impact", "")
                    } if impact_analysis else None,
                    "recommendation_details": {
                        "summary": recommendation_obj.get("summary", "") if isinstance(recommendation_obj, dict) else "",
                        "detailed_steps": recommendation_obj.get("detailed_steps", []) if isinstance(recommendation_obj, dict) else [],
                        "fix_code": recommendation_obj.get("fix_code", "") if isinstance(recommendation_obj, dict) else "",
                        "configuration_changes": recommendation_obj.get("configuration_changes", "") if isinstance(recommendation_obj, dict) else "",
                        "testing_guidance": recommendation_obj.get("testing_guidance", "") if isinstance(recommendation_obj, dict) else ""
                    } if isinstance(recommendation_obj, dict) else None
                }
                
                if source_obj:
                    metadata["source_citation"] = source_obj
                
                finding = Finding(
                    id=str(uuid.uuid4()),
                    title=finding_data.get("title", ""),
                    description=finding_data.get("description", ""),
                    severity=finding_data.get("severity", "medium"),
                    priority=priority,
                    component=finding_data.get("component"),
                    source_type=source_type,
                    recommendation=recommendation_text,
                    citation_url=source_obj.get("url") if source_obj else None,
                    metadata=metadata
                )
                findings.append(finding)
            
            logger.info(f"Security analysis completed", {
                'finding_count': len(findings),
                'model': model_name,
                'tokens_used': getattr(getattr(response, 'usage', None), 'total_tokens', 'unknown'),
                'has_document_summary': bool(doc_summary)
            })
            
            # Return findings, threats (for hybrid), document summary, plus raw output
            result = {
                'findings': findings,
                'threats': parsed_threats,
                'raw_output': raw  # Include raw LLM output for transparency
            }
            
            # Only include document summary if requested
            if include_document_summary:
                result['document_summary'] = doc_summary
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing security: {e}")
            raise
    
    async def _analyze_security_with_gemini(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using Google Gemini. Parity: system and user prompts from unified helpers."""
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        context_text = ""
        if context_chunks:
            context_text = "\n\n### CONTEXT (Internal Knowledge Base & ASVS):\n"
            for i, chunk in enumerate(context_chunks[:10], 1):
                source_type = chunk.get('source_type', 'UNKNOWN')
                doc_title = chunk.get('title', 'Untitled')
                url = chunk.get('url', '')
                content_snippet = chunk.get('content', '')[:500]
                context_text += f"""
{i}. [{source_type}] {doc_title}
   URL: {url}
   Content: {content_snippet}...
"""
        system_prompt = get_security_analysis_system_prompt()
        user_prompt = prepare_security_analysis_user_prompt(content, components_text, context_text)
        try:
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=user_prompt,
                context="security_review_analysis",
                user_id=user_id
            )

            trace_llm = os.getenv("TRACE_LLM", "false").lower() == "true"
            trace_llm_context = os.getenv("TRACE_LLM_CONTEXT", "false").lower() == "true"

            if trace_llm:
                logger.info("LLM request: analyze_security", {
                    'provider': 'gemini',
                    'model': 'gemini-3.1-pro-preview',
                    'user_id': user_id,
                    'input_length': len(moderated_content),
                    'document_chars_in_prompt': len(content),
                    'has_context': bool(context_chunks)
                })
            if trace_llm_context:
                logger.info("LLM context: analyze_security", {
                    'user_id': user_id,
                    'content': moderated_content[:1000]
                })

            # Use Gemini with JSON-only output and system instruction (parity with OpenAI)
            # Use async client to avoid blocking the event loop
            config = None
            if genai_types:
                config = genai_types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    max_output_tokens=64000,
                    thinking_config=genai_types.ThinkingConfig(
                        thinking_level=genai_types.ThinkingLevel.HIGH,
                        include_thoughts=False,
                    ),
                )
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=moderated_content,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{moderated_content}",
                    )
            raw_result = response.text
            logger.info(f"LLM security analysis response - Model: gemini-3.1-pro-preview, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="security_review_analysis_result",
                user_id=user_id
            )
            
            # Parse JSON response - with response_mime_type we usually get clean JSON; fallbacks: regex extract, then repair
            import re
            result = None
            try:
                result = json.loads(moderated_result)
            except json.JSONDecodeError:
                json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
                if json_match:
                    try:
                        result = json.loads(json_match.group(0))
                    except json.JSONDecodeError:
                        pass
            if result is None:
                try:
                    from json_repair import repair_json
                    repaired = repair_json(moderated_result)
                    result = json.loads(repaired)
                    logger.info("Gemini security analysis JSON repaired successfully (json_repair)")
                except Exception as repair_err:
                    logger.warning("JSON repair fallback failed", {"error": str(repair_err)})
            if result is None:
                raise ValueError("Gemini security analysis response was not valid JSON")
            
            # Capture raw threats from parsed JSON before we overwrite result (for hybrid analyzer)
            parsed_threats = result.get("threats", []) or []
            findings = []
            doc_summary = result.get("document_summary", {})
            
            # Map findings with same logic as OpenAI for parity (priority fallback, source_type, citation, full recommendation, full metadata)
            for finding_data in result.get("findings", []):
                # Safe priority parsing (avoid KeyError on invalid values)
                priority = Priority.P1
                p = finding_data.get("priority", "P2")
                if p == "P0":
                    priority = Priority.P0
                elif p == "P2":
                    priority = Priority.P2
                elif p == "P3":
                    priority = Priority.P3
                
                source_obj = finding_data.get("source", {}) or {}
                source_type = SourceType.INTERNAL_MANDATORY
                if source_obj.get("type") == "EXTERNAL_ASVS":
                    source_type = SourceType.EXTERNAL_STANDARD
                elif finding_data.get("source_type") == "best_practice":
                    source_type = SourceType.BEST_PRACTICE
                
                recommendation_obj = finding_data.get("recommendation")
                if isinstance(recommendation_obj, dict):
                    recommendation_text = recommendation_obj.get("summary", "")
                    if recommendation_obj.get("detailed_steps"):
                        recommendation_text += "\n\nDetailed Steps:\n" + "\n".join(recommendation_obj.get("detailed_steps", []))
                    if recommendation_obj.get("fix_code"):
                        recommendation_text += "\n\nFix Code:\n" + recommendation_obj.get("fix_code", "")
                else:
                    recommendation_text = str(recommendation_obj) if recommendation_obj else ""
                
                attack_vector = finding_data.get("attack_vector", {}) or {}
                impact_analysis = finding_data.get("impact_analysis", {}) or {}
                metadata = {
                    "document_summary": doc_summary,
                    "estimated_effort": finding_data.get("estimated_effort"),
                    "estimated_hours": finding_data.get("estimated_hours"),
                    "business_impact": finding_data.get("business_impact"),
                    "code_snippet": finding_data.get("code_snippet"),
                    "risk_classification": finding_data.get("risk_classification"),
                    "risk_justification": finding_data.get("risk_justification"),
                    "file_path": finding_data.get("file_path"),
                    "line_numbers": finding_data.get("line_numbers"),
                    "asvs_category": finding_data.get("asvs_category"),
                    "mitre_attack_techniques": finding_data.get("mitre_attack_techniques", []),
                    "cwe_id": finding_data.get("cwe_id"),
                    "attack_vector": {
                        "description": attack_vector.get("description", ""),
                        "steps": attack_vector.get("steps", []),
                        "preconditions": attack_vector.get("preconditions", []),
                        "complexity": attack_vector.get("complexity", ""),
                        "proof_of_concept": attack_vector.get("proof_of_concept", ""),
                    } if attack_vector else None,
                    "impact_analysis": {
                        "confidentiality": impact_analysis.get("confidentiality", ""),
                        "integrity": impact_analysis.get("integrity", ""),
                        "availability": impact_analysis.get("availability", ""),
                        "scope": impact_analysis.get("scope", ""),
                        "data_sensitivity": impact_analysis.get("data_sensitivity", ""),
                        "compliance_impact": impact_analysis.get("compliance_impact", ""),
                        "business_impact": impact_analysis.get("business_impact", ""),
                    } if impact_analysis else None,
                    "recommendation_details": {
                        "summary": recommendation_obj.get("summary", "") if isinstance(recommendation_obj, dict) else "",
                        "detailed_steps": recommendation_obj.get("detailed_steps", []) if isinstance(recommendation_obj, dict) else [],
                        "fix_code": recommendation_obj.get("fix_code", "") if isinstance(recommendation_obj, dict) else "",
                        "configuration_changes": recommendation_obj.get("configuration_changes", "") if isinstance(recommendation_obj, dict) else "",
                        "testing_guidance": recommendation_obj.get("testing_guidance", "") if isinstance(recommendation_obj, dict) else "",
                    } if isinstance(recommendation_obj, dict) else None,
                }
                if source_obj:
                    metadata["source_citation"] = source_obj
                
                finding = Finding(
                    id=str(uuid.uuid4()),
                    title=finding_data.get("title", "Unknown Finding"),
                    description=finding_data.get("description", ""),
                    severity=finding_data.get("severity", "medium"),
                    priority=priority,
                    component=finding_data.get("component"),
                    source_type=source_type,
                    recommendation=recommendation_text,
                    citation_url=source_obj.get("url") if source_obj else None,
                    affected_features=[],
                    code_locations=[finding_data.get("file_path")] if finding_data.get("file_path") else [],
                    owasp_2021_categories=[finding_data.get("owasp_2021_category")] if finding_data.get("owasp_2021_category") else [],
                    owasp_2025_categories=[finding_data.get("owasp_2025_category")] if finding_data.get("owasp_2025_category") else [],
                    owasp_mapping_differences=[finding_data.get("owasp_mapping_differences")] if finding_data.get("owasp_mapping_differences") else [],
                    cwe_ids=[finding_data.get("cwe_id")] if finding_data.get("cwe_id") else [],
                    mitre_techniques=finding_data.get("mitre_attack_techniques", []),
                    metadata=metadata,
                )
                findings.append(finding)
            
            logger.info(f"Security analysis completed with Gemini", {
                'finding_count': len(findings),
                'threat_count': len(parsed_threats),
                'has_document_summary': bool(doc_summary)
            })
            
            # Return findings, threats (for hybrid), document summary, plus raw output
            result = {
                'findings': findings,
                'threats': parsed_threats,
                'raw_output': raw_result  # Include raw LLM output for transparency
            }
            
            # Only include document summary if requested
            if include_document_summary:
                result['document_summary'] = doc_summary
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing security with Gemini: {e}")
            raise

    async def _extract_components_with_gemini(self, content: str, user_id: str = "default"):
        """Extract system components using Gemini (parity with OpenAI path). Returns (List[Component], raw_result)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="component_extraction",
            user_id=user_id
        )
        system_prompt = get_component_extraction_system_prompt()
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        async with self.gemini_client.aio as aio_client:
            if config:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=moderated_content,
                    config=config,
                )
            else:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=f"{system_prompt}\n\n{moderated_content}",
                )
        raw_result = response.text
        logger.info(f"LLM component extraction (Gemini) - Length: {len(raw_result)}, User: {user_id}")
        moderated_result = await self._apply_output_moderation_if_enabled(
            content=raw_result,
            context="component_extraction_result",
            user_id=user_id
        )
        result = None
        try:
            result = json.loads(moderated_result)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
            if json_match:
                try:
                    result = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass
        if result is None:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
            except Exception:
                pass
        if result is None:
            raise ValueError("Gemini component extraction response was not valid JSON")
        components = [Component(**comp) for comp in result.get("components", [])]
        logger.info(
            "Components extracted with Gemini",
            {
                "component_count": len(components),
                "user_id": user_id,
            },
        )
        return components, raw_result

    async def _analyze_threats_with_gemini(self, components: List[Component], content: str, user_id: str = "default"):
        """Analyze threats using Gemini with STRIDE (parity with OpenAI). Returns (List[Threat], raw_result)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="threat_analysis",
            user_id=user_id
        )
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        system_prompt = get_stride_threat_system_prompt()
        user_prompt = prepare_stride_threat_user_prompt(components_text, moderated_content, max_content_length=3000)
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        async with self.gemini_client.aio as aio_client:
            if config:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=user_prompt,
                    config=config,
                )
            else:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=f"{system_prompt}\n\n{user_prompt}",
                )
        raw_result = response.text
        logger.info(f"LLM STRIDE threat analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
        moderated_result = await self._apply_output_moderation_if_enabled(
            content=raw_result,
            context="threat_analysis_result",
            user_id=user_id
        )
        result = None
        try:
            result = json.loads(moderated_result)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
            if json_match:
                try:
                    result = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass
        if result is None:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
            except Exception:
                pass
        if result is None:
            raise ValueError("Gemini threat analysis response was not valid JSON")
        threats = []
        for t in result.get("threats", []):
            threats.append(Threat(
                id=t.get("id", str(uuid.uuid4())),
                category=t.get("category", "Unknown"),
                title=t.get("title", "Security Threat"),
                description=t.get("description", ""),
                component=t.get("component"),
                likelihood=t.get("likelihood", "medium"),
                impact=t.get("impact", "medium"),
                mitigation=t.get("mitigation", ""),
                attack_vector=t.get("attack_vector"),
                affected_assets=t.get("affected_assets", []),
                model=t.get("model"),
                business_impact=t.get("business_impact"),
            ))
        return threats, raw_result

    async def _analyze_gaps_with_gemini(self, components: List[Component], content: str, user_id: str = "default") -> Dict[str, List[str]]:
        """Analyze security gaps using Gemini (parity with OpenAI)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="gap_analysis",
            user_id=user_id
        )
        components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
        system_prompt = get_gap_analysis_system_prompt()
        user_content = prepare_gap_analysis_user_prompt(components_text, moderated_content, max_content_length=2000)
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        try:
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=user_content,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{user_content}",
                    )
            raw_result = response.text
            logger.info(f"LLM gap analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="gap_analysis_result",
                user_id=user_id
            )
            result = None
            try:
                result = json.loads(moderated_result)
            except json.JSONDecodeError:
                json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
                if json_match:
                    try:
                        result = json.loads(json_match.group(0))
                    except json.JSONDecodeError:
                        pass
            if result is None:
                try:
                    from json_repair import repair_json
                    result = json.loads(repair_json(moderated_result))
                except Exception:
                    pass
            if result is not None:
                return {
                    "missing_information": result.get("missing_information", []),
                    "unclear_requirements": result.get("unclear_requirements", []),
                    "security_gaps": result.get("security_gaps", []),
                }
        except Exception as e:
            logger.error(f"Error analyzing gaps with Gemini: {e}")
        return {"missing_information": [], "unclear_requirements": [], "security_gaps": []}

    async def _generate_detailed_risk_analysis_with_gemini(self, finding_data: Dict[str, Any], components: List[Component], user_id: str = "default") -> Optional[Dict[str, Any]]:
        """Generate detailed risk analysis using Gemini (parity with OpenAI)."""
        import re
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        system_prompt = get_detailed_risk_analysis_system_prompt()
        user_prompt = prepare_detailed_risk_analysis_user_prompt(finding_data, components_text)
        moderated_content = await self._apply_moderation_if_enabled(
            content=user_prompt,
            context="detailed_risk_analysis",
            user_id=user_id
        )
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        try:
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=moderated_content,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{moderated_content}",
                    )
            raw_result = response.text
            logger.info(f"LLM detailed risk analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="detailed_risk_analysis_result",
                user_id=user_id
            )
            cleaned = moderated_result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`").replace("json", "", 1).strip()
            result = json.loads(cleaned)
            return result
        except json.JSONDecodeError:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
                return result
            except Exception:
                pass
        except Exception as e:
            logger.error(f"Failed to generate detailed risk analysis with Gemini: {e}")
        return None

    async def _analyze_security_with_anthropic(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using Anthropic Claude — not implemented; never fall back to OpenAI."""
        raise NotImplementedError(
            "Anthropic security analysis is not implemented. "
            "Switch the LLM provider to OpenAI or Gemini (no cross-provider fallback)."
        )
    
    async def analyze_gaps(self, components: List[Component], content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> Dict[str, List[str]]:
        provider = self._resolve_provider(provider)
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._analyze_gaps_with_gpt5_mini(components, content, user_id)
        if provider == "gemini" and self.gemini_client:
            return await self._analyze_gaps_with_gemini(components, content, user_id or "default")
        self._require_openai_for_provider(provider, "gap analysis")
        client, model_name, is_local, provider_label = self._openai_compat_runtime(
            provider, "gpt-4o-mini"
        )

        try:
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=content,
                context="gap_analysis",
                user_id=user_id
            )

            # Convert components to text format
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])

            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": get_gap_analysis_system_prompt()},
                    {"role": "user", "content": prepare_gap_analysis_user_prompt(components_text, moderated_content, max_content_length=2000)},
                ],
                max_tokens=2000,
                is_local=is_local,
                json_object=True,
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM gap analysis response - Model: {model_name}, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="gap_analysis_result",
                user_id=user_id
            )
            
            # Parse the response into structured format
            try:
                result = parse_llm_json_object(moderated_result or raw_result)
                return {
                    "missing_information": result.get("missing_information", []),
                    "unclear_requirements": result.get("unclear_requirements", []),
                    "security_gaps": result.get("security_gaps", [])
                }
            except (json.JSONDecodeError, ValueError):
                logger.warning("Failed to parse gap analysis JSON response")
                return {
                    "missing_information": ["Unable to parse analysis results"],
                    "unclear_requirements": ["Analysis format error"],
                    "security_gaps": ["Gap analysis parsing failed"]
                }
            
        except Exception as e:
            logger.error(f"Error analyzing gaps: {e}")
            return {
                "missing_information": [],
                "unclear_requirements": [],
                "security_gaps": []
            }
    
    async def generate_detailed_risk_analysis(self, finding_data: Dict[str, Any], components: List[Component], user_id: str = "default", provider: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Generate detailed risk analysis using LLM with comprehensive output"""
        provider = self._resolve_provider(provider)
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._generate_detailed_risk_analysis_with_gpt5_mini(finding_data, components, user_id)
        if provider == "gemini" and self.gemini_client:
            return await self._generate_detailed_risk_analysis_with_gemini(finding_data, components, user_id)
        self._require_openai_for_provider(provider, "detailed risk analysis")
        client, model_name, is_local, provider_label = self._openai_compat_runtime(
            provider, "gpt-5.1"
        )

        try:
            components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
            system_prompt = get_detailed_risk_analysis_system_prompt()
            user_prompt = prepare_detailed_risk_analysis_user_prompt(finding_data, components_text)
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=user_prompt,
                context="detailed_risk_analysis",
                user_id=user_id
            )

            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": moderated_content}
                ],
                max_tokens=8000,
                is_local=is_local,
                json_object=True,
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM detailed risk analysis response - Model: gpt-4o, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="detailed_risk_analysis_result",
                user_id=user_id
            )

            cleaned_result = moderated_result.strip()
            if cleaned_result.startswith("```"):
                cleaned_result = cleaned_result.strip("`")
                cleaned_result = cleaned_result.replace("json", "", 1).strip()

            result = parse_llm_json_object(cleaned_result)
            
            logger.info(f"Generated detailed risk analysis", {
                'risk_id': result.get('risk_id'),
                'risk_score': result.get('risk_score'),
                'immediate_actions': len(result.get('remediation_plan', {}).get('immediate_actions', [])),
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown'
            })
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate detailed risk analysis: {e}")
            return None
    
    async def generate_chat_response(self, message: str, analysis_context: Optional[dict] = None, chat_history: Optional[List[dict]] = None, provider: Optional[str] = None) -> str:
        """Generate a contextual response for chat about security analysis"""
        provider = self._resolve_provider(provider)
        if provider == "gemini" and self.gemini_client:
            return await self._generate_chat_response_with_gemini(message, analysis_context, chat_history)
        try:
            self._require_openai_for_provider(provider, "chat")
        except ValueError as e:
            return str(e)
        
        try:
            # Build comprehensive context from analysis data
            context_sections = []
            
            # Add analysis context if provided
            if analysis_context:
                context_sections.append("### SECURITY ANALYSIS CONTEXT:")
                
                # Components summary
                if analysis_context.get('components'):
                    components_text = "\n".join([
                        f"- {comp.get('name', 'Unknown')} ({comp.get('type', 'Unknown')}): {comp.get('description', 'No description')}"
                        for comp in analysis_context['components'][:10]  # Limit to first 10
                    ])
                    context_sections.append(f"**System Components:**\n{components_text}")
                
                # Key findings summary
                if analysis_context.get('findings'):
                    critical_findings = [f for f in analysis_context['findings'] if f.get('severity') in ['critical', 'high']][:5]
                    if critical_findings:
                        findings_text = "\n".join([
                            f"- **{finding.get('title', 'Untitled')}** ({finding.get('severity', 'unknown')}): {finding.get('description', 'No description')[:150]}..."
                            for finding in critical_findings
                        ])
                        context_sections.append(f"**Critical/High Severity Findings:**\n{findings_text}")
                
                # Threats summary
                if analysis_context.get('threats'):
                    high_risk_threats = [t for t in analysis_context['threats'] if t.get('likelihood') in ['high', 'very_high']][:5]
                    if high_risk_threats:
                        threats_text = "\n".join([
                            f"- **{threat.get('category', 'Unknown')}**: {threat.get('description', 'No description')[:150]}..."
                            for threat in high_risk_threats
                        ])
                        context_sections.append(f"**High Risk Threats:**\n{threats_text}")
            
            # Add recent chat history for context
            if chat_history and len(chat_history) > 0:
                recent_history = chat_history[-5:]  # Last 5 messages
                history_text = "\n".join([
                    f"{msg.get('role', 'unknown').upper()}: {msg.get('content', '')[:200]}..."
                    for msg in recent_history
                ])
                context_sections.append(f"**Recent Conversation:**\n{history_text}")
            
            # Combine all context
            full_context = "\n\n".join(context_sections) if context_sections else "No specific analysis context provided."
            
            system_prompt = get_chat_system_prompt()
            user_prompt = prepare_chat_user_prompt(full_context, message)
            client, model_name, is_local, _provider_label = self._openai_compat_runtime(
                provider, "gpt-4o-mini"
            )
            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=1500,
                is_local=is_local,
                json_object=False,
                temperature=0.7,
            )
            
            return response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            
        except Exception as e:
            logger.error(f"Error generating chat response: {e}")
            return f"I apologize, but I encountered an error processing your request: {str(e)}. Please try again."

    async def _generate_chat_response_with_gemini(self, message: str, analysis_context: Optional[dict] = None, chat_history: Optional[List[dict]] = None) -> str:
        """Generate chat response using Gemini (parity with OpenAI)."""
        try:
            context_sections = []
            if analysis_context:
                context_sections.append("### SECURITY ANALYSIS CONTEXT:")
                if analysis_context.get('components'):
                    components_text = "\n".join([
                        f"- {comp.get('name', 'Unknown')} ({comp.get('type', 'Unknown')}): {comp.get('description', 'No description')}"
                        for comp in analysis_context['components'][:10]
                    ])
                    context_sections.append(f"**System Components:**\n{components_text}")
                if analysis_context.get('findings'):
                    critical_findings = [f for f in analysis_context['findings'] if f.get('severity') in ['critical', 'high']][:5]
                    if critical_findings:
                        findings_text = "\n".join([
                            f"- **{finding.get('title', 'Untitled')}** ({finding.get('severity', 'unknown')}): {finding.get('description', 'No description')[:150]}..."
                            for finding in critical_findings
                        ])
                        context_sections.append(f"**Critical/High Severity Findings:**\n{findings_text}")
                if analysis_context.get('threats'):
                    high_risk_threats = [t for t in analysis_context['threats'] if t.get('likelihood') in ['high', 'very_high']][:5]
                    if high_risk_threats:
                        threats_text = "\n".join([
                            f"- **{threat.get('category', 'Unknown')}**: {threat.get('description', 'No description')[:150]}..."
                            for threat in high_risk_threats
                        ])
                        context_sections.append(f"**High Risk Threats:**\n{threats_text}")
            if chat_history and len(chat_history) > 0:
                recent_history = chat_history[-5:]
                history_text = "\n".join([
                    f"{msg.get('role', 'unknown').upper()}: {msg.get('content', '')[:200]}..."
                    for msg in recent_history
                ])
                context_sections.append(f"**Recent Conversation:**\n{history_text}")
            full_context = "\n\n".join(context_sections) if context_sections else "No specific analysis context provided."
            system_prompt = get_chat_system_prompt()
            user_prompt = prepare_chat_user_prompt(full_context, message)
            config = None
            if genai_types:
                config = genai_types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=1500,
                )
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=user_prompt,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{user_prompt}",
                    )
            return (response.text or "").strip()
        except Exception as e:
            logger.error(f"Error generating chat response with Gemini: {e}")
            return f"I apologize, but I encountered an error processing your request: {str(e)}. Please try again."
    
    async def generate_document_summary(self, document_content: str, document_title: str = "Document", provider: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Generate a comprehensive summary of document content using LLM"""
        provider = self._resolve_provider(provider)
        if provider == "gemini" and self.gemini_client:
            return await self._generate_document_summary_with_gemini(document_content, document_title)
        try:
            self._require_openai_for_provider(provider, "document summary")
        except ValueError as e:
            logger.error(str(e))
            return None
        try:
            # Truncate content if too long (approximate token limit)
            max_content_length = 8000  # Leave room for prompt and response
            if len(document_content) > max_content_length:
                document_content = document_content[:max_content_length] + "..."
            
            system_prompt = get_document_summary_system_prompt()
            user_prompt = prepare_document_summary_user_prompt(document_title, document_content)
            client, model_name, is_local, _provider_label = self._openai_compat_runtime(
                provider, "gpt-4o-mini"
            )
            response = await self._chat_completions_create(
                client=client,
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=2000,
                is_local=is_local,
                json_object=False,
            )
            
            if response.choices and len(response.choices) > 0:
                content = response.choices[0].message.content
                if content:
                    # Parse JSON response
                    try:
                        # Clean up the response to ensure it's valid JSON
                        content = content.strip()
                        if content.startswith('```json'):
                            content = content[7:]
                        if content.endswith('```'):
                            content = content[:-3]
                        content = content.strip()
                        
                        summary_data = json.loads(content)
                        logger.info(f"Generated document summary with {len(summary_data)} sections")
                        return summary_data
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse JSON response: {e}")
                        logger.error(f"Raw content: {content}")
                        return None
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to generate document summary: {e}")
            return None

    async def _generate_document_summary_with_gemini(self, document_content: str, document_title: str = "Document") -> Optional[Dict[str, Any]]:
        """Generate document summary using Gemini (parity with OpenAI)."""
        import re
        max_content_length = 8000
        if len(document_content) > max_content_length:
            document_content = document_content[:max_content_length] + "..."
        system_prompt = get_document_summary_system_prompt()
        user_prompt = prepare_document_summary_user_prompt(document_title, document_content)
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        try:
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=user_prompt,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{user_prompt}",
                    )
            raw = (response.text or "").strip()
            if not raw:
                return None
            if raw.startswith("```"):
                raw = raw.strip("`").replace("json", "", 1).strip()
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                match = re.search(r'\{.*\}', raw, re.DOTALL)
                if match:
                    try:
                        return json.loads(match.group(0))
                    except json.JSONDecodeError:
                        pass
                try:
                    from json_repair import repair_json
                    return json.loads(repair_json(raw))
                except Exception:
                    pass
            return None
        except Exception as e:
            logger.error(f"Failed to generate document summary with Gemini: {e}")
            return None
    
    # GPT-5-Mini Methods using Responses API
    async def _extract_components_with_gpt5_mini(self, content: str, user_id: str = "default") -> List[Component]:
        """Extract system components using gpt-5-mini with Responses API"""
        try:
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": get_component_extraction_system_prompt()},
                    {"role": "user", "content": f"Extract components from this document:\n\n{content}"}
                ],
                reasoning={"effort": "medium"}
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5-mini component extraction - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            components = [
                Component(**comp) for comp in result.get("components", [])
            ]
            logger.info(
                "Components extracted with gpt-5-mini",
                {
                    "component_count": len(components),
                    "user_id": user_id,
                },
            )
            return components
            
        except Exception as e:
            logger.error(f"Failed to extract components with gpt-5-mini: {e}")
            return []
    
    async def _analyze_security_with_gpt5_mini(self, components: List[Component], content: str, user_id: str = "default", context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using gpt-5-mini with Responses API"""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            context_text = ""
            if context_chunks:
                context_text = "\n\n".join([f"Context {i+1}: {chunk}" for i, chunk in enumerate(context_chunks)])
            system_prompt = get_gpt5_mini_security_system_prompt()
            user_prompt = prepare_gpt5_mini_security_user_prompt(components_text, content, context_text, max_content_length=3000)
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                reasoning={"effort": "medium"}
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5-mini security analysis - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            return result
            
        except Exception as e:
            logger.error(f"Failed to analyze security with gpt-5-mini: {e}")
            return {"findings": [], "threats": [], "risk_overview": {}}
    
    async def _generate_threats_with_gpt5_mini(self, content: str, components: List[Component], user_id: str = "default") -> List[Threat]:
        """Generate threats using gpt-5-mini with Responses API"""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            system_prompt = get_stride_threat_system_prompt()
            user_prompt = prepare_stride_threat_user_prompt(components_text, content, max_content_length=3000)
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                reasoning={"effort": "medium"}
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5-mini threat analysis - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            threats = [
                Threat(**threat) for threat in result.get("threats", [])
            ]
            
            return threats
            
        except Exception as e:
            logger.error(f"Failed to generate threats with gpt-5-mini: {e}")
            return []
    
    async def _analyze_gaps_with_gpt5_mini(self, components: List[Component], content: str, user_id: str = "default") -> Dict[str, List[str]]:
        """Analyze security gaps using gpt-5-mini with Responses API"""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": get_gap_analysis_system_prompt()},
                    {"role": "user", "content": prepare_gap_analysis_user_prompt(components_text, content, max_content_length=2000)},
                ],
                reasoning={"effort": "medium"}
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5-mini gap analysis - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            return {
                "missing_information": result.get("missing_information", []),
                "unclear_requirements": result.get("unclear_requirements", []),
                "security_gaps": result.get("security_gaps", [])
            }
            
        except Exception as e:
            logger.error(f"Failed to analyze gaps with gpt-5-mini: {e}")
            return {"missing_information": [], "unclear_requirements": [], "security_gaps": []}
    
    async def _generate_detailed_risk_analysis_with_gpt5_mini(self, finding_data: Dict[str, Any], components: List[Component], user_id: str = "default") -> Optional[Dict[str, Any]]:
        """Generate detailed risk analysis using gpt-5-mini with Responses API (unified prompt with OpenAI/Gemini)."""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            system_prompt = get_detailed_risk_analysis_system_prompt()
            user_prompt = prepare_detailed_risk_analysis_user_prompt(finding_data, components_text)
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                reasoning={"effort": "medium"}
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5-mini detailed risk analysis - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate detailed risk analysis with gpt-5-mini: {e}")
            return None

    async def _analyze_security_with_gpt5(self, components: List[Component], content: str, user_id: str = "default", context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using GPT-5 with Responses API for maximum quality"""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            context_text = ""
            if context_chunks:
                context_text = "\n\n### CONTEXT (Internal Knowledge Base & ASVS):\n"
                for i, chunk in enumerate(context_chunks[:15], 1):  # Increased context for GPT-5
                    source_type = chunk.get('source_type', 'UNKNOWN')
                    doc_title = chunk.get('title', 'Untitled')
                    url = chunk.get('url', '')
                    content_snippet = chunk.get('content', '')[:800]  # Increased context size
                    context_text += f"""
{i}. [{source_type}] {doc_title}
   URL: {url}
   Content: {content_snippet}...
"""

            system_prompt = get_gpt5_elite_security_system_prompt()
            user_prompt = prepare_gpt5_elite_security_user_prompt(content, components_text, context_text, max_content_length=6000)
            response = self.openai_responses_client.responses.create(
                model="gpt-5.1",
                input=[
                    {"role": "developer", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                reasoning={"effort": "high"}  # Maximum reasoning effort for comprehensive analysis
            )
            
            # Extract text output
            output_text = ""
            for item in response.output:
                if hasattr(item, "content"):
                    for content in item.content:
                        if hasattr(content, "text"):
                            output_text += content.text
            
            logger.info(f"GPT-5 security analysis - Length: {len(output_text)}, User: {user_id}")
            
            result = json.loads(output_text)
            return result
            
        except Exception as e:
            logger.error(f"Failed to analyze security with GPT-5: {e}")
            # Fallback to gpt-5-mini if GPT-5 fails
            logger.info("Falling back to GPT-5-mini")
            return await self._analyze_security_with_gpt5_mini(components, content, user_id, context_chunks, include_document_summary)

    async def _perform_comprehensive_analysis_gemini_raw(
        self,
        content: str,
        user_id: Optional[str],
        context_text: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Call Gemini for one-shot comprehensive analysis; returns raw JSON string (parity with OpenAI path)."""
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        async with self.gemini_client.aio as aio_client:
            if config:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=user_prompt,
                    config=config,
                )
            else:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=f"{system_prompt}\n\n{user_prompt}",
                )
        raw = (response.text or "").strip()
        logger.info(f"One-shot comprehensive analysis (Gemini) - Length: {len(raw)}, User: {user_id}")
        return raw

    async def perform_comprehensive_analysis(
        self, 
        content: str, 
        user_id: Optional[str] = None,
        context_chunks: Optional[List[Dict[str, Any]]] = None,
        provider: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform complete security analysis in a single LLM call (One-Shot Optimization)
        
        Returns:
            Dict containing:
            - components: List[Component]
            - threats: List[Threat] 
            - findings: List[Finding]
            - document_summary: Dict
            - analysis_metadata: Dict
        """
        provider = self._resolve_provider(provider)
        # Format context chunks if provided
        context_text = ""
        if context_chunks:
            context_text = "\n\n### SECURITY CONTEXT (OWASP ASVS, Internal KB):\n"
            for i, chunk in enumerate(context_chunks[:8], 1):  # Limit to top 8 for token efficiency
                source_type = chunk.get('source_type', 'UNKNOWN')
                doc_title = chunk.get('title', 'Untitled')
                content_snippet = chunk.get('content', '')[:300]
                context_text += f"""
{i}. [{source_type}] {doc_title}
   Content: {content_snippet}...
"""
        
        system_prompt = get_one_shot_comprehensive_system_prompt()
        user_prompt = prepare_one_shot_comprehensive_user_prompt(content, context_text, max_content_length=4000)
        try:
            raw_result = None
            if provider == "gemini" and self.gemini_client:
                raw_result = await self._perform_comprehensive_analysis_gemini_raw(
                    content, user_id, context_text, system_prompt, user_prompt
                )
            else:
                self._require_openai_for_provider(provider, "comprehensive analysis")
                client, model_name, is_local, provider_label = self._openai_compat_runtime(
                    provider, "gpt-5.1"
                )
                logger.info(f"Making one-shot LLM request", {
                    'provider': provider_label,
                    'model': model_name,
                    'content_length': len(content),
                    'context_length': len(context_text),
                    'user_id': user_id
                })
                logger.info(f"One-shot LLM request details", {
                    'system_prompt_length': len(system_prompt),
                    'user_prompt_length': len(user_prompt),
                    'total_tokens_estimate': len(system_prompt) + len(user_prompt),
                    'response_format': 'json_object',
                    'max_tokens': 8000
                })
                response = await self._chat_completions_create(
                    client=client,
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    max_tokens=8000,
                    is_local=is_local,
                    json_object=True,
                    temperature=0.1,
                )
                raw_result = response.choices[0].message.content
            logger.info(f"One-shot LLM analysis completed", {
                'provider': provider,
                'response_length': len(raw_result),
                'user_id': user_id
            })
            
            # Verbose logging for debugging
            logger.info(f"Raw one-shot LLM response preview", {
                'response_preview': raw_result[:500] if raw_result else "EMPTY RESPONSE",
                'response_type': type(raw_result),
                'is_empty': not raw_result or raw_result.strip() == "",
                'starts_with_brace': raw_result.strip().startswith('{') if raw_result else False
            })
            
            # Check for empty response before JSON parsing
            if not raw_result or raw_result.strip() == "":
                logger.error("LLM returned empty response in one-shot analysis", {
                    'provider': provider,
                    'user_id': user_id,
                    'response': repr(raw_result)
                })
                raise ValueError("LLM returned empty response - no content to analyze")
            
            # Check if response looks like JSON
            if not raw_result.strip().startswith('{'):
                logger.error("LLM response is not JSON format in one-shot analysis", {
                    'provider': provider,
                    'user_id': user_id,
                    'response_preview': raw_result[:200],
                    'starts_with': raw_result[:10] if raw_result else "EMPTY"
                })
                raise ValueError(f"LLM response is not in JSON format. Response starts with: {raw_result[:50] if raw_result else 'EMPTY'}")
            
            # Parse and validate the response
            try:
                result = json.loads(raw_result)
                logger.info(f"JSON parsing successful in one-shot analysis", {
                    'keys_found': list(result.keys()) if isinstance(result, dict) else "Not a dict",
                    'components_count': len(result.get("components", [])),
                    'findings_count': len(result.get("findings", [])),
                    'threats_count': len(result.get("threats", []))
                })
            except json.JSONDecodeError as json_err:
                logger.error("JSON parsing failed in one-shot analysis", {
                    'error': str(json_err),
                    'error_position': getattr(json_err, 'pos', 'unknown'),
                    'response_preview': raw_result[:200],
                    'response_full': raw_result
                })
                raise
            
            # Convert to proper model objects
            components = [
                Component(**comp) for comp in result.get("components", [])
            ]
            
            threats = [
                Threat(**threat) for threat in result.get("threats", [])
            ]
            
            findings = []
            for finding_data in result.get("findings", []):
                # Map priority strings to enum
                priority_map = {
                    "P0": "P0",
                    "P1": "P1", 
                    "P2": "P2",
                    "P3": "P3"
                }
                
                finding_dict = finding_data.copy()
                finding_dict['priority'] = priority_map.get(finding_dict.get('priority', 'P3'), 'P3')
                finding_dict['source_type'] = finding_dict.get('source_type', 'internal_mandatory')
                
                # Ensure required fields are present
                if 'id' not in finding_dict:
                    finding_dict['id'] = str(uuid.uuid4())
                if 'title' not in finding_dict:
                    finding_dict['title'] = 'Untitled Finding'
                if 'description' not in finding_dict:
                    finding_dict['description'] = 'No description provided'
                if 'severity' not in finding_dict:
                    finding_dict['severity'] = 'medium'
                if 'source_type' not in finding_dict:
                    finding_dict['source_type'] = 'internal_mandatory'
                if 'priority' not in finding_dict:
                    finding_dict['priority'] = 'P3'
                
                try:
                    findings.append(Finding(**finding_dict))
                except Exception as finding_error:
                    logger.warning(f"Invalid finding data, creating fallback: {finding_error}")
                    # Create a minimal Finding object
                    findings.append(Finding(
                        id=finding_dict.get('id', str(uuid.uuid4())),
                        title=finding_dict.get('title', 'Invalid Finding'),
                        description=finding_dict.get('description', str(finding_dict)),
                        severity=finding_dict.get('severity', 'medium'),
                        priority=finding_dict.get('priority', 'P3'),
                        source_type=finding_dict.get('source_type', 'internal_mandatory')
                    ))
            
            # Add performance metadata
            analysis_metadata = {
                "analysis_type": "one_shot_optimized",
                "llm_calls_required": 1,
                "llm_calls_saved": 3,  # Typically would be 4+ calls
                "token_efficiency": "high",
                "analysis_coverage": "comprehensive"
            }
            
            return {
                "components": components,
                "threats": threats, 
                "findings": findings,
                "document_summary": result.get("document_summary", {}),
                "analysis_metadata": analysis_metadata,
                "raw_output": raw_result
            }
            
        except Exception as e:
            logger.error(f"One-shot analysis failed: {e}", exc_info=True)
            
            # Create user-friendly error message
            error_msg = str(e)
            user_friendly_msg = "Analysis service temporarily unavailable"
            
            if "empty response" in error_msg.lower():
                user_friendly_msg = "The AI analysis service returned no results. Please try again in a few moments."
            elif "json" in error_msg.lower() or "format" in error_msg.lower():
                user_friendly_msg = "The AI analysis service encountered a formatting issue. Please try again."
            elif "temperature" in error_msg.lower():
                user_friendly_msg = "The AI model configuration needs adjustment. Please contact support."
            elif "rate" in error_msg.lower() or "limit" in error_msg.lower():
                user_friendly_msg = "Too many requests. Please wait a moment before trying again."
            elif "api" in error_msg.lower() or "key" in error_msg.lower():
                user_friendly_msg = "AI service authentication issue. Please check API configuration."
            else:
                user_friendly_msg = f"Analysis service issue: {error_msg[:100]}..."
            
            # Return empty results with user-friendly error info
            return {
                "components": [],
                "threats": [],
                "findings": [Finding(
                    id="analysis_error",
                    title="Analysis Service Temporarily Unavailable", 
                    description=user_friendly_msg,
                    severity="medium",  
                    priority="P2",  
                    source_type="internal_mandatory",
                    recommendation="Try uploading the document again in a few moments, or contact support if the issue persists."
                )],
                "document_summary": {
                    "executive_summary": "Analysis could not be completed due to a service issue.",
                    "key_findings": [],
                    "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "unknown"},
                    "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "unknown"}
                },
                "analysis_metadata": {
                    "error": error_msg,
                    "error_type": type(e).__name__,
                    "user_friendly": user_friendly_msg,
                    "retry_recommended": True
                },
                "raw_output": f"Analysis failed: {error_msg}"
            }
