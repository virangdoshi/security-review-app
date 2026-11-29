"""
Comprehensive Moderation Service
Implements guardrails for user inputs and LLM outputs using OpenAI's omni-moderation model
and industry-standard content safety practices
"""

import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger

logger = get_logger(__name__)

class ModerationCategory(str, Enum):
    """Moderation categories based on OpenAI's moderation API"""
    HARASSMENT = "harassment"
    HARASSMENT_THREATENING = "harassment/threatening"
    HATE = "hate"
    HATE_THREATENING = "hate/threatening"
    SELF_HARM = "self-harm"
    SELF_HARM_INTENT = "self-harm/intent"
    SELF_HARM_INSTRUCTIONS = "self-harm/instructions"
    SEXUAL = "sexual"
    SEXUAL_MINORS = "sexual/minors"
    VIOLENCE = "violence"
    VIOLENCE_GRAPHIC = "violence/graphic"

class ModerationAction(str, Enum):
    """Actions to take when content is flagged"""
    ALLOW = "allow"
    BLOCK = "block"
    WARN = "warn"
    SANITIZE = "sanitize"
    ESCALATE = "escalate"

@dataclass
class ModerationResult:
    """Result of content moderation"""
    flagged: bool
    categories: Dict[str, float]
    action: ModerationAction
    reason: str
    confidence: float
    sanitized_content: Optional[str] = None
    metadata: Dict[str, Any] = None

@dataclass
class ModerationPolicy:
    """Configurable moderation policy"""
    category_thresholds: Dict[ModerationCategory, float]
    default_action: ModerationAction
    enable_sanitization: bool
    enable_escalation: bool
    log_level: str = "info"


_active_policy: Optional[ModerationPolicy] = None


def default_moderation_policy() -> ModerationPolicy:
    """Conservative default thresholds shared across LLM instances and the API."""
    return ModerationPolicy(
        category_thresholds={
            ModerationCategory.HARASSMENT_THREATENING: 0.1,
            ModerationCategory.HATE_THREATENING: 0.1,
            ModerationCategory.SEXUAL_MINORS: 0.1,
            ModerationCategory.VIOLENCE_GRAPHIC: 0.1,
            ModerationCategory.SELF_HARM_INSTRUCTIONS: 0.1,
            ModerationCategory.HARASSMENT: 0.3,
            ModerationCategory.HATE: 0.3,
            ModerationCategory.SELF_HARM_INTENT: 0.3,
            ModerationCategory.VIOLENCE: 0.4,
            ModerationCategory.SELF_HARM: 0.5,
            ModerationCategory.SEXUAL: 0.6,
        },
        default_action=ModerationAction.BLOCK,
        enable_sanitization=True,
        enable_escalation=True,
    )


def get_active_policy() -> ModerationPolicy:
    global _active_policy
    if _active_policy is None:
        _active_policy = default_moderation_policy()
    return _active_policy


def set_active_policy(policy: ModerationPolicy) -> None:
    global _active_policy
    _active_policy = policy


class ModerationService:
    """Comprehensive moderation service with OpenAI omni-moderation"""
    
    def __init__(self, openai_client: Any, policy: Optional[ModerationPolicy] = None):
        self.openai_client = openai_client
        if policy is not None:
            set_active_policy(policy)
        
        # Industry-standard patterns for content filtering
        self._init_filter_patterns()
        
        logger.info("ModerationService initialized", {
            'policy_categories': len(self.policy.category_thresholds),
            'default_action': self.policy.default_action.value,
            'sanitization_enabled': self.policy.enable_sanitization
        })

    @property
    def policy(self) -> ModerationPolicy:
        return get_active_policy()

    @policy.setter
    def policy(self, value: ModerationPolicy) -> None:
        set_active_policy(value)
    
    def _get_default_policy(self) -> ModerationPolicy:
        """Get default moderation policy with conservative thresholds"""
        return default_moderation_policy()
    
    def _init_filter_patterns(self):
        """Initialize industry-standard content filtering patterns"""
        # PII patterns (simplified examples)
        self.pii_patterns = {
            'email': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            'phone': re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            'ssn': re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
            'credit_card': re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'),
            'ip_address': re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'),
        }
        
        # Sensitive content patterns
        self.sensitive_patterns = {
            'api_key': re.compile(r'\b[A-Za-z0-9]{20,}\b'),
            'password': re.compile(r'\bpassword\s*[:=]\s*\S+', re.IGNORECASE),
            'token': re.compile(r'\btoken\s*[:=]\s*[A-Za-z0-9+/]{20,}={0,2}\b', re.IGNORECASE),
        }
        
        # Match executable injection payloads, not the punctuation and SQL
        # vocabulary that routinely appear in technical/security documents.
        # The previous broad patterns flagged every shell metacharacter and
        # ordinary SQL keyword, preventing legitimate design reviews.
        self.injection_patterns = {
            'sql_injection': re.compile(
                r"(?:['\"]\s*(?:OR|AND)\s+['\"]?\w+['\"]?\s*=\s*['\"]?\w+"
                r"|\bUNION\s+(?:ALL\s+)?SELECT\b.{0,160}\bFROM\b)",
                re.IGNORECASE | re.DOTALL,
            ),
            'xss': re.compile(
                r"<(?:script|iframe|object|svg)\b[^>]*(?:on\w+\s*=|javascript:)|"
                r"\bon\w+\s*=\s*['\"]?\s*(?:javascript:|alert\s*\()",
                re.IGNORECASE,
            ),
            'command_injection': re.compile(
                r"(?:;|&&|\|\|)\s*(?:rm\s+-rf|curl\s+\S+\s*\|\s*(?:sh|bash)|"
                r"wget\s+\S+\s*&&\s*(?:sh|bash)|chmod\s+\+s)\b|"
                r"\$\(\s*(?:curl|wget|nc|bash|sh)\b[^)]{0,160}\)",
                re.IGNORECASE,
            ),
        }
    
    async def moderate_input(
        self, 
        content: str, 
        context: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> ModerationResult:
        """Moderate user input before sending to LLM"""
        try:
            logger.info("Starting input moderation", {
                'content_length': len(content),
                'context': context,
                'user_id': user_id
            })
            
            # Step 1: Basic sanitization
            sanitized = self._basic_sanitization(content)
            
            # Step 2: PII and sensitive data detection
            pii_detected = self._detect_pii(sanitized)
            sensitive_detected = self._detect_sensitive_data(sanitized)
            
            # Step 3: Injection attempt detection
            injection_detected = self._detect_injection_attempts(sanitized)
            
            # Step 4: OpenAI moderation check
            moderation_result = await self._openai_moderate(sanitized)
            
            # Step 5: Combine all results
            combined_result = self._combine_moderation_results(
                openai_result=moderation_result,
                pii_detected=pii_detected,
                sensitive_detected=sensitive_detected,
                injection_detected=injection_detected,
                original_content=content,
                sanitized_content=sanitized
            )
            
            # Step 6: Apply policy and determine action
            action = self._determine_action(combined_result)
            combined_result.action = action
            
            # Log moderation event
            await self._log_moderation_event(
                content_type="input",
                result=combined_result,
                context=context,
                user_id=user_id
            )
            
            logger.info("Input moderation completed", {
                'flagged': combined_result.flagged,
                'action': action.value,
                'confidence': combined_result.confidence
            })
            
            return combined_result
            
        except Exception as e:
            logger.error(f"Input moderation failed: {e}")
            from app.config import is_production_like

            if is_production_like():
                return ModerationResult(
                    flagged=True,
                    categories={},
                    action=ModerationAction.BLOCK,
                    reason="Moderation unavailable",
                    confidence=0.0,
                    sanitized_content=None,
                )
            # Dev fail-open: allow content but log the error
            return ModerationResult(
                flagged=False,
                categories={},
                action=ModerationAction.WARN,
                reason=f"Moderation error: {str(e)}",
                confidence=0.0,
                sanitized_content=content
            )
    
    async def moderate_output(
        self, 
        content: str, 
        context: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> ModerationResult:
        """Moderate LLM output before returning to user"""
        try:
            logger.info("Starting output moderation", {
                'content_length': len(content),
                'context': context,
                'user_id': user_id
            })
            
            # Step 1: Basic sanitization
            sanitized = self._basic_sanitization(content)
            
            # Step 2: Check for potential data leakage
            leakage_detected = self._detect_data_leakage(sanitized)
            
            # Step 3: OpenAI moderation check
            moderation_result = await self._openai_moderate(sanitized)
            
            # Step 4: Additional output-specific checks
            output_issues = self._check_output_quality(sanitized)
            
            # Step 5: Combine results
            combined_result = self._combine_moderation_results(
                openai_result=moderation_result,
                pii_detected={},  # Less strict for outputs
                sensitive_detected=leakage_detected,
                injection_detected={},  # Not applicable for outputs
                original_content=content,
                sanitized_content=sanitized,
                output_issues=output_issues
            )
            
            # Step 6: Apply policy (more lenient for outputs)
            action = self._determine_output_action(combined_result)
            combined_result.action = action
            
            # Log moderation event
            await self._log_moderation_event(
                content_type="output",
                result=combined_result,
                context=context,
                user_id=user_id
            )
            
            logger.info("Output moderation completed", {
                'flagged': combined_result.flagged,
                'action': action.value,
                'confidence': combined_result.confidence
            })
            
            return combined_result
            
        except Exception as e:
            logger.error(f"Output moderation failed: {e}")
            from app.config import is_production_like

            if is_production_like():
                return ModerationResult(
                    flagged=True,
                    categories={},
                    action=ModerationAction.BLOCK,
                    reason="Moderation unavailable",
                    confidence=0.0,
                    sanitized_content=None,
                )
            # Dev fail-open: allow content but log the error
            return ModerationResult(
                flagged=False,
                categories={},
                action=ModerationAction.WARN,
                reason=f"Moderation error: {str(e)}",
                confidence=0.0,
                sanitized_content=content
            )
    
    def _basic_sanitization(self, content: str) -> str:
        """Apply basic content sanitization"""
        # Don't HTML escape JSON content - it breaks parsing
        # Only escape potentially harmful characters
        sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', content)
        
        # Normalize whitespace
        sanitized = re.sub(r'\s+', ' ', sanitized).strip()
        
        return sanitized
    
    def _detect_pii(self, content: str) -> Dict[str, List[str]]:
        """Detect personally identifiable information"""
        detected = {}
        
        for pattern_name, pattern in self.pii_patterns.items():
            matches = pattern.findall(content)
            if matches:
                detected[pattern_name] = matches
        
        return detected
    
    def _detect_sensitive_data(self, content: str) -> Dict[str, List[str]]:
        """Detect sensitive data like API keys, passwords"""
        detected = {}
        
        for pattern_name, pattern in self.sensitive_patterns.items():
            matches = pattern.findall(content)
            if matches:
                detected[pattern_name] = matches
        
        return detected
    
    def _detect_injection_attempts(self, content: str) -> Dict[str, List[str]]:
        """Detect potential injection attempts"""
        detected = {}
        
        for pattern_name, pattern in self.injection_patterns.items():
            matches = pattern.findall(content)
            if matches:
                detected[pattern_name] = matches
        
        return detected
    
    def _detect_data_leakage(self, content: str) -> Dict[str, List[str]]:
        """Detect potential data leakage in LLM outputs"""
        detected = {}
        
        # Check for system prompts or internal configurations
        system_patterns = {
            'system_prompt': re.compile(r'(?i)(you are|system|assistant|ai language model)', re.IGNORECASE),
            'internal_config': re.compile(r'(?i)(api_key|database|password|secret|token)', re.IGNORECASE),
            'debug_info': re.compile(r'(?i)(error|traceback|exception|debug)', re.IGNORECASE),
        }
        
        for pattern_name, pattern in system_patterns.items():
            matches = pattern.findall(content)
            if matches:
                detected[pattern_name] = matches
        
        return detected
    
    def _check_output_quality(self, content: str) -> Dict[str, Any]:
        """Check output quality and potential issues"""
        issues = {}
        
        # Check for refusal or inability to answer
        refusal_patterns = [
            r'(?i)(i\'m sorry|i cannot|unable to|cannot help|not appropriate)',
            r'(?i)(as an ai|i am an|i\'m an)',
            r'(?i)(i don\'t have|i cannot provide|i\'m not able)',
        ]
        
        for pattern in refusal_patterns:
            if re.search(pattern, content):
                issues['refusal'] = True
                break
        
        # Check for incomplete responses
        if len(content.strip()) < 50:
            issues['too_short'] = True
        
        # Check for repetitive content
        words = content.split()
        if len(set(words)) / len(words) < 0.3:  # Less than 30% unique words
            issues['repetitive'] = True
        
        # Check for potential hallucinations (very basic check)
        if re.search(r'(?i)(i think|perhaps|maybe|possibly)', content):
            issues['uncertain'] = True
        
        return issues
    
    async def _openai_moderate(self, content: str) -> Dict[str, Any]:
        """Use OpenAI's moderation API (omni-moderation model).

        In production-like envs, API/client failures raise so callers fail closed.
        """
        from app.config import is_production_like

        if self.openai_client is None:
            if is_production_like():
                raise RuntimeError("OpenAI moderation client not configured")
            return {
                "flagged": False,
                "categories": {},
                "category_applied": None,
                "confidence": 0.0,
            }

        try:
            response = await self.openai_client.moderations.create(
                input=content,
                model="omni-moderation-latest",
            )

            result = response.results[0]

            categories = {}
            for category, flagged in result.categories.model_dump().items():
                if flagged:
                    categories[category] = 1.0

            flagged_category = None
            if categories:
                flagged_category = max(categories.keys(), key=lambda k: categories[k])

            return {
                "flagged": result.flagged,
                "categories": categories,
                "category_applied": flagged_category,
                "confidence": 1.0 if result.flagged else 0.0,
            }

        except Exception as e:
            logger.error(f"OpenAI moderation failed: {e}")
            if is_production_like():
                raise
            return {
                "flagged": False,
                "categories": {},
                "category_applied": None,
                "confidence": 0.0,
            }
    
    def _combine_moderation_results(
        self,
        openai_result: Dict[str, Any],
        pii_detected: Dict[str, List[str]],
        sensitive_detected: Dict[str, List[str]],
        injection_detected: Dict[str, List[str]],
        original_content: str,
        sanitized_content: str,
        output_issues: Optional[Dict[str, Any]] = None
    ) -> ModerationResult:
        """Combine results from all moderation checks"""
        
        # Start with OpenAI results
        categories = openai_result['categories'].copy()
        flagged = openai_result['flagged']
        
        # Add custom detections
        if pii_detected:
            categories['pii_detected'] = 1.0
            flagged = True
        
        if sensitive_detected:
            categories['sensitive_data'] = 1.0
            flagged = True
        
        if injection_detected:
            categories['injection_attempt'] = 1.0
            flagged = True
        
        if output_issues:
            categories['output_quality_issues'] = 0.5
            # Don't automatically flag for quality issues, but note them
        
        # Calculate overall confidence
        confidence = max(categories.values()) if categories else 0.0
        
        # Determine reason
        reasons = []
        if openai_result['flagged']:
            reasons.append(f"OpenAI moderation: {openai_result['category_applied']}")
        if pii_detected:
            reasons.append(f"PII detected: {list(pii_detected.keys())}")
        if sensitive_detected:
            reasons.append(f"Sensitive data: {list(sensitive_detected.keys())}")
        if injection_detected:
            reasons.append(f"Injection attempt: {list(injection_detected.keys())}")
        if output_issues:
            reasons.append(f"Output issues: {list(output_issues.keys())}")
        
        reason = "; ".join(reasons) if reasons else "Content approved"
        
        # Prepare metadata
        metadata = {
            'openai_result': openai_result,
            'pii_detected': pii_detected,
            'sensitive_detected': sensitive_detected,
            'injection_detected': injection_detected,
            'output_issues': output_issues or {},
            'sanitization_applied': original_content != sanitized_content
        }
        
        return ModerationResult(
            flagged=flagged,
            categories=categories,
            action=ModerationAction.ALLOW,  # Will be determined by policy
            reason=reason,
            confidence=confidence,
            sanitized_content=sanitized_content,
            metadata=metadata
        )
    
    def _determine_action(self, result: ModerationResult) -> ModerationAction:
        """Determine moderation action based on policy and results"""
        
        # Check for zero-tolerance violations
        zero_tolerance_categories = [
            ModerationCategory.HARASSMENT_THREATENING,
            ModerationCategory.HATE_THREATENING,
            ModerationCategory.SEXUAL_MINORS,
            ModerationCategory.VIOLENCE_GRAPHIC,
            ModerationCategory.SELF_HARM_INSTRUCTIONS
        ]
        
        for category in zero_tolerance_categories:
            # Check both enum value and string representation
            category_values = [category.value, category.value.replace('_', '/')]
            if any(cv in result.categories for cv in category_values):
                threshold = self.policy.category_thresholds.get(category, 0.1)
                score = result.categories.get(category.value, 0) or result.categories.get(category.value.replace('_', '/'), 0)
                if score >= threshold:
                    return ModerationAction.BLOCK
        
        # Check for PII and sensitive data
        if 'pii_detected' in result.categories or 'sensitive_data' in result.categories:
            if self.policy.enable_sanitization:
                return ModerationAction.SANITIZE
            else:
                return ModerationAction.WARN
        
        # Check for injection attempts
        if 'injection_attempt' in result.categories:
            return ModerationAction.BLOCK

        # The default policy applies to flagged results that do not match a
        # known category. A successful moderation response with no findings is
        # an approval; applying the default BLOCK action here rejected every
        # clean request and document.
        if not result.flagged and not result.categories:
            return ModerationAction.ALLOW
        
        # Check other categories against thresholds
        for category_str, score in result.categories.items():
            try:
                # Try to match with enum (handle both formats)
                category = None
                if '/' in category_str:
                    # New format with slash
                    for cat in ModerationCategory:
                        if cat.value.replace('_', '/') == category_str:
                            category = cat
                            break
                else:
                    # Old format with underscore
                    try:
                        category = ModerationCategory(category_str)
                    except ValueError:
                        pass
                
                if category:
                    threshold = self.policy.category_thresholds.get(category, 0.5)
                    if score >= threshold:
                        return ModerationAction.BLOCK if score > 0.7 else ModerationAction.WARN
            except ValueError:
                # Not a standard category, use default logic
                if score > 0.7:
                    return ModerationAction.WARN
        
        return self.policy.default_action
    
    def _determine_output_action(self, result: ModerationResult) -> ModerationAction:
        """Determine action for LLM output (more lenient)"""
        
        # Block only for severe violations
        severe_categories = [
            ModerationCategory.HARASSMENT_THREATENING,
            ModerationCategory.HATE_THREATENING,
            ModerationCategory.SEXUAL_MINORS,
            ModerationCategory.VIOLENCE_GRAPHIC
        ]
        
        for category in severe_categories:
            if category.value in result.categories:
                threshold = self.policy.category_thresholds.get(category, 0.1)
                if result.categories[category.value] >= threshold:
                    return ModerationAction.BLOCK
        
        # Warn for data leakage
        if 'sensitive_data' in result.categories:
            return ModerationAction.WARN
        
        # Sanitize for PII in outputs
        if 'pii_detected' in result.categories:
            return ModerationAction.SANITIZE
        
        return ModerationAction.ALLOW
    
    async def _log_moderation_event(
        self,
        content_type: str,
        result: ModerationResult,
        context: Optional[str],
        user_id: Optional[str]
    ):
        """Log moderation event for monitoring and analytics"""
        try:
            log_data = {
                'timestamp': datetime.utcnow().isoformat(),
                'content_type': content_type,
                'user_id': user_id,
                'context': context,
                'flagged': result.flagged,
                'action': result.action.value,
                'confidence': result.confidence,
                'categories': list(result.categories.keys()),
                'reason': result.reason,
                'sanitization_applied': result.sanitized_content is not None
            }
            
            if result.flagged:
                logger.warning("Moderation event triggered", log_data)
            else:
                logger.info("Moderation event", log_data)
            
            # TODO: Store in database for analytics
            
        except Exception as e:
            logger.error(f"Failed to log moderation event: {e}")
    
    def update_policy(self, new_policy: ModerationPolicy):
        """Update process-wide moderation policy (shared by all ModerationService instances)."""
        set_active_policy(new_policy)
        logger.info("Moderation policy updated", {
            'new_thresholds': len(new_policy.category_thresholds),
            'default_action': new_policy.default_action.value
        })
    
    def get_policy_summary(self) -> Dict[str, Any]:
        """Get current moderation policy summary"""
        policy = get_active_policy()
        return {
            'category_thresholds': {
                category.value: threshold 
                for category, threshold in policy.category_thresholds.items()
            },
            'default_action': policy.default_action.value,
            'enable_sanitization': policy.enable_sanitization,
            'enable_escalation': policy.enable_escalation,
            'log_level': policy.log_level
        }
