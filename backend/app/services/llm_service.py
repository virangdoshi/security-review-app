"""
Enhanced LLM Service with One-Shot Optimization

Includes traditional multi-call analysis and optimized one-shot analysis capabilities
"""

import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

try:
    import anthropic
except Exception:
    anthropic = None
try:
    import google.genai as genai
except Exception:
    genai = None
from app.logging_config import get_logger
from app.models import Component, Finding, Priority, SourceType, Threat
from app.services.moderation_service import (ModerationAction,
                                             ModerationPolicy,
                                             ModerationService)

logger = get_logger(__name__)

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
            'prompt_tokens': usage.prompt_tokens if usage else None,
            'completion_tokens': usage.completion_tokens if usage else None,
            'total_tokens': usage.total_tokens if usage else None,
            'input_tokens': usage.input_tokens if usage else None,
            'output_tokens': usage.output_tokens if usage else None,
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
    def __init__(self, user_openai_key: Optional[str] = None, user_anthropic_key: Optional[str] = None, user_gemini_key: Optional[str] = None, moderation_policy: Optional[ModerationPolicy] = None):
        # Check database first for OpenAI key
        db_openai_key = self._get_openai_key_from_database()
        env_openai_key = os.getenv("OPENAI_API_KEY")
        
        # Priority: user key > database > environment
        openai_key = user_openai_key or db_openai_key or env_openai_key
        anthropic_key = user_anthropic_key or os.getenv("ANTHROPIC_API_KEY")
        gemini_key = user_gemini_key or os.getenv("GEMINI_API_KEY")
        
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
        
        self.default_provider = os.getenv("DEFAULT_LLM_PROVIDER", "openai")
        self.default_model = os.getenv("DEFAULT_LLM_MODEL", "gpt-5.1")
        
        # Only initialize the default provider to avoid issues
        self.openai_client = None
        self.anthropic_client = None
        self.gemini_client = None
        self.openai_responses_client = None
        
        if self.default_provider == "openai" and openai_key:
            self.openai_client = AsyncOpenAI(api_key=openai_key)
            try:
                from openai import OpenAI
                self.openai_responses_client = OpenAI(api_key=openai_key)
                logger.info("OpenAI clients initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI Responses client: {e}")
        elif self.default_provider == "anthropic" and anthropic_key:
            self.anthropic_client = anthropic.AsyncAnthropic(api_key=anthropic_key)
            logger.info("Anthropic client initialized successfully")
        elif self.default_provider == "gemini" and genai and gemini_key:
            try:
                os.environ['GEMINI_API_KEY'] = gemini_key
                self.gemini_client = genai.Client()
                logger.info("Gemini client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Gemini client: {e}")
        else:
            logger.warning(f"Default provider '{self.default_provider}' not available or no API key provided")
        
        # Initialize moderation service
        self.moderation_service = ModerationService(
            openai_client=self.openai_client, 
            policy=moderation_policy
        ) if self.openai_client else None
        
        # Log initialization (replacing __post_init__)
        logger.info("LLMService initialized", {
            'openai_configured': bool(self.openai_client),
            'openai_source': getattr(self, '_openai_key_source', None),
            'anthropic_configured': bool(self.anthropic_client),
            'anthropic_source': getattr(self, '_anthropic_key_source', None),
            'gemini_configured': bool(self.gemini_client),
            'gemini_source': getattr(self, '_gemini_key_source', None),
            'openai_responses_configured': bool(self.openai_responses_client),
            'default_provider': self.default_provider,
            'using_user_keys': bool(self.openai_client or self.anthropic_client or self.gemini_client),
            'moderation_enabled': bool(self.moderation_service)
        })
    
    def _get_openai_key_from_database(self) -> Optional[str]:
        """Get OpenAI API key from database"""
        try:
            from app.credentials_service import IntegrationCredentialsService
            from app.database import get_db
            
            db = next(get_db())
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
            from app.database import get_db
            
            db = next(get_db())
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
            # Reinitialize moderation service with new client
            self.moderation_service = ModerationService(
                openai_client=self.openai_client, 
                policy=self.moderation_service.policy if self.moderation_service else None
            ) if self.openai_client else None
        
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
            return content
        
        try:
            result = await self.moderation_service.moderate_input(
                content=content,
                context=context,
                user_id=user_id
            )
            return result.sanitized_content if result.sanitized_content is not None else content
        except Exception as e:
            logger.warning(f"Moderation failed, proceeding with original content: {e}")
            return content
    
    async def _apply_output_moderation_if_enabled(self, content: str, context: str, user_id: Optional[str] = None) -> str:
        """Apply output moderation if moderation service is enabled"""
        if not self.moderation_service:
            return content
        
        try:
            result = await self.moderation_service.moderate_output(
                content=content,
                context=context,
                user_id=user_id
            )
            
            if result.action == ModerationAction.BLOCK:
                logger.warning(f"LLM output blocked by moderation: {result.reason} - WARNING ONLY MODE")
                return f"⚠️ Security Warning: The response was flagged for: {result.reason}. Proceeding with caution: {content[:200]}..."
            elif result.action == ModerationAction.SANITIZE:
                logger.warning(f"LLM output sanitized: {result.reason}")
                return result.sanitized_content or content
            elif result.action == ModerationAction.WARN:
                logger.warning(f"LLM output warning: {result.reason}")
                return content
            else:
                return content
                
        except Exception as e:
            logger.error(f"Output moderation failed: {e}")
            return content
    
    async def extract_components(self, content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> List[Component]:
        """Extract system components using LLM"""
        # Determine which provider to use
        provider = provider or self.default_provider
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._extract_components_with_gpt5_mini(content, user_id)
        
        logger.debug("Extracting components with OpenAI", {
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
                    'provider': 'openai',
                    'model': 'gpt-4o-mini',
                    'user_id': user_id,
                    'input_length': len(moderated_content)
                })
            if trace_llm_context:
                logger.info("LLM context: extract_components", {
                    'user_id': user_id,
                    'content': moderated_content
                })

            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity expert specializing in system architecture analysis. Extract system components from the provided document. Always respond with valid JSON."
                    },
                    {
                        "role": "user",
                        "content": moderated_content
                    }
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=2000
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            
            # Always capture raw output for debugging and transparency
            raw_output_capture = capture_raw_output(
                transaction_id=transaction_id,
                operation='extract_components',
                provider='openai',
                model='gpt-4o-mini',
                raw_response=raw_result,
                usage=usage,
                api_duration_ms=api_call_duration,
                finish_reason=response.choices[0].finish_reason if response.choices and len(response.choices) > 0 else None
            )
            
            logger.info(f"LLM component extraction response - Model: gpt-4o-mini, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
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
            
            result = json.loads(moderated_result)
            components = [
                Component(**comp) for comp in result.get("components", [])
            ]
            
            logger.info(f"Components extracted with OpenAI", {
                'component_count': len(components),
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown',
                'raw_output_captured': True,
                'raw_output_length': len(raw_result)
            })
            
            # Return components with raw output for transparency and debugging
            return components, raw_result
            
        except Exception as e:
            logger.error(f"Failed to extract components with OpenAI: {e}")
            raise
    
    async def analyze_threats(self, components: List[Component], content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> List[Threat]:
        """Analyze threats using STRIDE framework with detailed analysis"""
        # Determine which provider to use
        provider = provider or self.default_provider
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._generate_threats_with_gpt5_mini(content, components, user_id)
        
        logger.debug("Analyzing threats with OpenAI", {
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
            
            system_prompt = """You are a cybersecurity expert specializing in STRIDE threat modeling. Your goal is to identify comprehensive, realistic threats with detailed analysis. Always respond with valid JSON.

### STRIDE FRAMEWORK:
- **Spoofing:** Identity falsification, authentication bypass, credential theft
- **Tampering:** Data modification, integrity violations, unauthorized changes
- **Repudiation:** Denial of actions, non-repudiation failures, audit log manipulation
- **Information Disclosure:** Unauthorized data access, privacy breaches, data leakage
- **Denial of Service:** Service disruption, resource exhaustion, availability attacks
- **Elevation of Privilege:** Unauthorized privilege escalation, access control bypass

### ANALYSIS REQUIREMENTS:
For each threat, provide:
1. **Detailed Description:** Explain the threat scenario, how it could occur, and what makes it possible
2. **Attack Vector:** Specific technical steps an attacker would take
3. **Business Impact:** Real-world consequences (financial, operational, reputational, compliance)
4. **Likelihood Assessment:** Based on attack complexity, attacker motivation, and existing controls
5. **Impact Assessment:** Based on data sensitivity, system criticality, and blast radius
6. **Mitigation Strategy:** Specific, actionable controls with implementation guidance

### OUTPUT REQUIREMENTS:
- Focus on realistic, high-impact threats
- Provide technical depth in descriptions
- Link threats to specific components and data flows
- Prioritize threats by risk (likelihood × impact)
- Include both preventive and detective controls in mitigations

### OUTPUT SCHEMA:
{
  "threats": [
    {
      "id": "unique_id",
      "category": "STRIDE category",
      "title": "Concise threat title",
      "description": "Detailed threat description including scenario, technical details, and why this is possible",
      "component": "affected component name",
      "likelihood": "low|medium|high|very_high",
      "impact": "low|medium|high|critical",
      "risk_score": "1-10 (likelihood × impact)",
      "mitigation": "Detailed mitigation strategy with specific technical controls and implementation steps",
      "attack_vector": "Step-by-step attack scenario",
      "affected_assets": ["list of affected assets"],
      "business_impact": "Description of business consequences",
      "prerequisites": ["What attacker needs to exploit this"],
      "detection_methods": ["How to detect this threat"]
    }
  ]
}"""
            
            user_prompt = f"""
### SYSTEM COMPONENTS:
{components_text}

### DESIGN DOCUMENT CONTEXT:
{moderated_content[:3000]}

### TASK:
Perform comprehensive STRIDE threat modeling. Identify the most significant threats for each STRIDE category, focusing on realistic attack scenarios with detailed analysis.
"""
            
            response = await self.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=6000
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM STRIDE threat analysis response - Model: gpt-4o, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="threat_analysis_result",
                user_id=user_id
            )
            
            result = json.loads(moderated_result)
            threats = [
                Threat(**threat) for threat in result.get("threats", [])
            ]
            
            logger.info(f"Threats analyzed with OpenAI", {
                'threat_count': len(threats),
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown',
                'raw_output_captured': True,
                'raw_output_length': len(raw_result)
            })
            
            # Return threats with raw output for transparency and debugging
            return threats, raw_result
            
        except Exception as e:
            logger.error(f"Failed to analyze threats with OpenAI: {e}")
            raise
    
    async def analyze_security(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, provider: Optional[str] = None) -> Dict[str, Any]:
        """Analyze security requirements and generate findings with detailed analysis"""
        # Determine which provider to use
        provider = provider or self.default_provider
        
        if provider == "openai" and not self.openai_client:
            raise ValueError("OpenAI client is not configured. Please add an OpenAI API key.")
        elif provider == "anthropic" and not self.anthropic_client:
            raise ValueError("Anthropic client is not configured. Please add an Anthropic API key.")
        elif provider == "gemini" and not self.gemini_client:
            raise ValueError("Gemini client is not configured. Please add a Google API key.")
        elif provider == "gpt-5-mini" and not self.openai_responses_client:
            raise ValueError("GPT-5-mini is not configured. Please add an OpenAI API key.")
        
        # Route to appropriate provider method - always skip document summary
        if provider == "gemini":
            return await self._analyze_security_with_gemini(components, content, user_id, context_chunks, include_document_summary=False)
        elif provider == "anthropic":
            return await self._analyze_security_with_anthropic(components, content, user_id, context_chunks, include_document_summary=False)
        elif provider == "gpt-5-mini":
            return await self._analyze_security_with_gpt5_mini(components, content, user_id, context_chunks, include_document_summary=False)
        else:
            return await self._analyze_security_with_openai(components, content, user_id, context_chunks, include_document_summary=False)
    
    async def _analyze_security_with_openai(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using OpenAI"""
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        
        # Format context chunks if provided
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
        
        system_prompt = """You are a Principal Application Security Engineer specializing in Threat Modeling (OWASP ASVS Level 2/3) and MITRE ATT&CK techniques. Your analysis must be adversarial but constructive, distinguishing between theoretical risks and practical exploits.

### CRITICAL ANALYSIS REQUIREMENTS:

**1. PRACTICAL EXPLOIT FOCUS:**
- Prioritize findings that are directly exploitable with clear attack paths
- Distinguish between P0/P1 (practical exploits) vs P2/P3 (theoretical risks)
- Always provide step-by-step reproduction with actual HTTP requests/curl commands
- Include exact preconditions and complexity assessment

**2. BUSINESS LOGIC DEEP DIVE:**
- Analyze multi-step workflows for state manipulation vulnerabilities
- Check for TOCTOU (Time-of-Check-Time-of-Use) race conditions
- Identify economic logic flaws: price manipulation, discount abuse, refund fraud
- Look for parameter tampering in business-critical operations
- Examine concurrent transaction handling and atomicity failures

**3. AUTHORIZATION CHAIN ANALYSIS:**
- Map complete authorization flow for each sensitive operation
- Identify missing authorization checks in multi-tier architectures
- Check for authorization bypass via parameter tampering, path traversal
- Verify consistent authorization across API versions and GraphQL fields
- Analyze horizontal/vertical privilege escalation scenarios

**4. ADVANCED ATTACK VECTOR MAPPING:**
- Provide exact file paths, line numbers, and endpoint locations
- Include complete attack scenarios with preconditions, steps, and impact
- Map to MITRE ATT&CK techniques with specific tactic/technique IDs
- Reference specific CWE IDs and CVSS scoring factors
- Include proof-of-concept code and exploitation examples

### ANALYSIS FRAMEWORK - OWASP ASVS LEVEL 2/3 + OWASP TOP 10 (2021 & 2025) ALIGNMENT:

**OWASP TOP 10 2021 & 2025 COMPARISON:**

**2021 Categories:**
- A01: Broken Access Control
- A02: Cryptographic Failures
- A03: Injection
- A04: Insecure Design
- A05: Security Misconfiguration
- A06: Vulnerable and Outdated Components
- A07: Identification and Authentication Failures
- A08: Software and Data Integrity Failures
- A09: Security Logging and Monitoring Failures
- A10: Server-Side Request Forgery (SSRF)

**2025 Categories:**
- A01: Broken Access Control (Updated)
- A02: Cryptographic Failures (Updated)
- A03: Injection (Updated)
- A04: Insecure Design (Updated)
- A05: Security Misconfiguration (Updated)
- A06: Vulnerable and Outdated Components (Updated)
- A07: Identification and Authentication Failures (Updated)
- A08: Software and Data Integrity Failures (Updated)
- A09: Security Logging and Monitoring Failures (Updated)
- A10: Server-Side Request Forgery (SSRF) (Updated)

**NEW 2025 EMPHASIS AREAS:**
- AI/ML Security Risks
- Supply Chain Security
- API Security
- Cloud Native Security
- Zero Trust Architecture
- DevSecOps Integration

### DETAILED ANALYSIS FRAMEWORK:

**A01: Broken Access Control (2021 & 2025)**
- **IDOR (Insecure Direct Object Reference)**: Check for missing authorization on resource access
- **Horizontal Privilege Escalation**: User A accessing User B's resources
- **Vertical Privilege Escalation**: Regular user accessing admin functions
- **Authorization Chain Complexity**: Multi-step workflows with inconsistent checks
- **Path Traversal**: File access controls and directory restrictions
- **Forced Browsing**: Unauthenticated access to protected endpoints
- **API Authorization**: Missing Bearer token validation, scope validation
- **GraphQL Authorization**: Field-level authorization bypasses

**A02: Cryptographic Failures (2021 & 2025)**
- **Algorithm Selection**: AES-256-GCM, RSA-2048+, ECDSA P-256+
- **Key Management**: Rotation, storage (HSM/KMS), derivation (PBKDF2/HKDF)
- **TLS Configuration**: TLS 1.2+, cipher suite selection, certificate validation
- **Random Number Generation**: CSPRNG usage for tokens/keys
- **Post-Quantum Considerations**: Migration planning for quantum-resistant algorithms
- **Key Derivation**: Proper KDF usage, salt management
- **Certificate Management**: Automated renewal, revocation handling

**A03: Injection (2021 & 2025)**
- **SQL Injection**: Parameterized queries, ORM usage, stored procedures
- **NoSQL Injection**: Query builders, input sanitization for document databases
- **Command Injection**: Shell command construction, argument validation
- **LDAP Injection**: DN construction, filter sanitization
- **XPath Injection**: XML query construction, parameterization
- **GraphQL Injection**: Query depth limiting, input validation
- **Template Injection**: Server-side template injection (SSTI) prevention
- **XXE**: XML parser configuration, external entity restrictions

**A04: Insecure Design (2021 & 2025)**
- **Threat Modeling**: Missing or inadequate threat analysis
- **Secure by Design**: Security not considered in architecture
- **Business Logic Flaws**: Workflow bypasses, state manipulation
- **Race Conditions**: TOCTOU, concurrent transaction handling
- **Economic Logic**: Price manipulation, discount abuse, refund fraud
- **Rate Limiting**: Brute force, enumeration, resource exhaustion
- **AI/ML Security**: Model inversion, data poisoning, adversarial inputs
- **Zero Trust**: Missing zero trust architecture principles

**A05: Security Misconfiguration (2021 & 2025)**
- **Default Credentials**: Admin accounts with default passwords
- **Debug Modes**: Production debug endpoints, verbose errors
- **Security Headers**: CSP, X-Frame-Options, X-Content-Type-Options
- **Cloud Configuration**: Exposed storage, misconfigured IAM roles
- **Container Security**: Unsecured Docker daemons, exposed APIs
- **Infrastructure as Code**: Hardcoded secrets, insecure templates
- **DevOps Tools**: Exposed Jenkins, Kubernetes dashboards
- **Microservices**: Service mesh misconfigurations, sidecar vulnerabilities

**A06: Vulnerable and Outdated Components (2021 & 2025)**
- **Dependency Management**: Outdated libraries, known CVEs
- **Supply Chain Security**: Third-party component verification
- **SBOM Management**: Software Bill of Materials tracking
- **Container Images**: Base image vulnerabilities, exposed layers
- **Infrastructure Components**: Outdated OS kernels, vulnerable services
- **AI/ML Models**: Model vulnerabilities, poisoned training data
- **Open Source Licenses**: License compliance and security implications
- **Third-party APIs**: Deprecated endpoints, breaking changes

**A07: Identification and Authentication Failures (2021 & 2025)**
- **Multi-Factor Authentication**: MFA bypass, weak second factors
- **Session Management**: Fixation, hijacking, concurrent sessions
- **Credential Storage**: Hashing algorithms (bcrypt/Argon2), salt entropy
- **Password Policies**: Weak requirements, reuse prevention
- **Password Reset Flows**: Token entropy, expiration, single-use enforcement
- **Biometric Authentication**: Template protection, replay attacks
- **Social Login**: OAuth/OpenID Connect implementation flaws
- **Passwordless**: WebAuthn implementation issues

**A08: Software and Data Integrity Failures (2021 & 2025)**
- **Code Integrity**: Unsigned code, insecure update mechanisms
- **CI/CD Pipeline Security**: Unprotected build processes, injection
- **Insecure Deserialization**: Object injection, gadget chains
- **Data Tampering**: Missing integrity checks, checksum validation
- **Blockchain/Smart Contract**: Reentrancy, integer overflow, access control
- **API Integrity**: Missing request signing, replay attacks
- **AI Model Integrity**: Model poisoning, adversarial examples
- **Firmware/OTA Updates**: Insecure update mechanisms

**A09: Security Logging and Monitoring Failures (2021 & 2025)**
- **Audit Trail**: Incomplete logging, missing critical events
- **Information Disclosure**: Sensitive data in logs, error messages
- **Monitoring Gaps**: Missing intrusion detection, anomaly monitoring
- **SIEM Integration**: Poor log correlation, alert fatigue
- **Cloud Monitoring**: Missing cloud-native monitoring, CSPM gaps
- **API Monitoring**: Missing API abuse detection, rate limiting
- **Behavioral Analytics**: Insufficient user behavior monitoring
- **Threat Intelligence**: Missing threat feed integration

**A10: Server-Side Request Forgery (SSRF) (2021 & 2025)**
- **URL Validation**: Insufficient allowlist/blocklist mechanisms
- **Network Segmentation**: Missing egress filtering, firewall rules
- **Cloud Metadata**: AWS/GCP/Azure metadata endpoint access
- **Internal Service Calls**: Unrestricted internal API access
- **File Upload**: SSRF through file processing, image rendering
- **Webhook Security**: Unvalidated webhook URLs, callback poisoning
- **API Gateway**: Missing request validation, upstream SSRF
- **Serverless**: SSRF in cloud functions, environment variable access

### OWASP ASVS LEVEL 2/3 DETAILED REQUIREMENTS:

**V1: Architecture, Design and Threat Modeling**
- Verify all trust boundaries, components, and data flows are documented
- Identify missing threat models and security architecture documentation
- Check for defense-in-depth and fail-secure design patterns

**V2: Authentication (ASVS 2.x)**
- Multi-factor authentication implementation and bypass scenarios
- Session management: fixation, hijacking, concurrent sessions
- Credential storage: hashing algorithms (bcrypt/Argon2), salt entropy
- Password reset flows: token entropy, expiration, single-use enforcement

**V3: Session Management (ASVS 3.x)**
- Session token entropy (≥128 bits), secure generation
- Session invalidation on logout, password change, idle timeout
- Cookie security: HttpOnly, Secure, SameSite attributes
- Session fixation and concurrent session handling

**V4: Access Control (ASVS 4.x)** - CRITICAL FOCUS
- **IDOR (Insecure Direct Object Reference)**: Check for missing authorization on resource access
- **Horizontal Privilege Escalation**: User A accessing User B's resources
- **Vertical Privilege Escalation**: Regular user accessing admin functions
- **Authorization Chain Complexity**: Multi-step workflows with inconsistent checks
- **Path Traversal**: File access controls and directory restrictions
- **Forced Browsing**: Unauthenticated access to protected endpoints

**V5: Validation, Sanitization and Encoding (ASVS 5.x)**
- Input validation: whitelist vs blacklist, type checking, length limits
- SQL Injection: parameterized queries, ORM usage, stored procedures
- XSS: context-aware output encoding, CSP headers
- Command Injection: shell command construction, argument validation
- XXE: XML parser configuration, external entity restrictions

**V6: Cryptography (ASVS 6.x)**
- Algorithm selection: AES-256-GCM, RSA-2048+, ECDSA P-256+
- Key management: rotation, storage (HSM/KMS), derivation (PBKDF2/HKDF)
- TLS configuration: TLS 1.2+, cipher suite selection, certificate validation
- Random number generation: CSPRNG usage for tokens/keys

**V7: Error Handling and Logging (ASVS 7.x)**
- Information disclosure in error messages
- Logging sensitive data (PII, credentials, tokens)
- Audit trail completeness and tamper protection

**V8: Data Protection (ASVS 8.x)**
- Data classification and encryption requirements
- PII handling: GDPR/CCPA compliance, data minimization
- Sensitive data in memory, logs, caches, backups

**V9: Communications (ASVS 9.x)**
- TLS enforcement, HSTS headers, certificate pinning
- API security: authentication, rate limiting, input validation

**V10: Malicious Code (ASVS 10.x)**
- Dependency vulnerabilities, supply chain risks
- Code injection vectors, deserialization attacks

**V11: Business Logic (ASVS 11.x)** - CRITICAL FOCUS
- **Race Conditions**: TOCTOU, concurrent transaction handling
- **Logic Flaws**: Workflow bypasses, state manipulation, parameter tampering
- **Economic Logic**: Price manipulation, discount abuse, refund fraud
- **Rate Limiting**: Brute force, enumeration, resource exhaustion

**V12: Files and Resources (ASVS 12.x)**
- File upload: type validation, size limits, malware scanning
- File inclusion: LFI/RFI prevention, path sanitization

**V13: API and Web Service (ASVS 13.x)**
- REST/GraphQL security: authentication, authorization per endpoint
- API versioning, deprecation, backward compatibility risks
- Mass assignment, over-posting vulnerabilities

**V14: Configuration (ASVS 14.x)**
- Default credentials, debug modes, verbose errors
- Security headers: CSP, X-Frame-Options, X-Content-Type-Options

### MAPPING REQUIREMENTS:
For each finding, you MUST:
1. Map to BOTH OWASP Top 10 2021 AND 2025 categories
2. Identify which version has different/specific requirements
3. Note any NEW 2025 categories or emphasis areas
4. Reference specific ASVS requirements (V1-V14)
5. Include MITRE ATT&CK techniques where applicable
6. Provide CWE IDs for technical reference
7. Highlight differences between 2021 and 2025 approaches

### MITRE ATT&CK TECHNIQUE MAPPING:
Map findings to relevant MITRE ATT&CK techniques:
- **Initial Access**: T1190 (Exploit Public-Facing Application), T1078 (Valid Accounts)
- **Execution**: T1059 (Command Injection), T1203 (Exploitation for Client Execution)
- **Persistence**: T1136 (Create Account), T1098 (Account Manipulation)
- **Privilege Escalation**: T1068 (Exploitation for Privilege Escalation), T1548 (Abuse Elevation Control)
- **Defense Evasion**: T1562 (Impair Defenses), T1070 (Indicator Removal)
- **Credential Access**: T1110 (Brute Force), T1555 (Credentials from Password Stores)
- **Discovery**: T1087 (Account Discovery), T1083 (File and Directory Discovery)
- **Collection**: T1005 (Data from Local System), T1114 (Email Collection)
- **Exfiltration**: T1041 (Exfiltration Over C2), T1048 (Exfiltration Over Alternative Protocol)

### ANALYSIS DEPTH REQUIREMENTS:

**1. THEORETICAL vs PRACTICAL RISK CLASSIFICATION:**
- **Practical Exploit**: Vulnerability is directly exploitable with clear attack path (P0/P1)
- **Theoretical Risk**: Requires specific preconditions or chained exploits (P2/P3)
- Always specify which category and justify the classification

**2. LOGIC FLAW DETECTION:**
- Analyze multi-step workflows for state manipulation
- Check for TOCTOU (Time-of-Check-Time-of-Use) vulnerabilities
- Identify race conditions in concurrent operations
- Look for business logic bypasses (e.g., negative quantities, price manipulation)

**3. AUTHORIZATION CHAIN ANALYSIS:**
- Map complete authorization flow for each sensitive operation
- Identify missing authorization checks in multi-tier architectures
- Check for authorization bypass via parameter tampering
- Verify consistent authorization across API versions

**4. EXACT LOCATION & ATTACK VECTOR:**
For each finding, provide:
- **File Path**: Specific file/module/endpoint (e.g., `/api/v1/users/{id}`)
- **Line Number**: If code is provided, exact line numbers
- **Attack Vector**: Step-by-step reproduction with curl/HTTP examples
- **Preconditions**: What attacker needs (authenticated user, specific role, etc.)
- **Impact Scope**: Number of users/records affected, data sensitivity

**5. FIX CODE BLOCKS:**
Provide exact code fixes, not just descriptions:
```python
# BEFORE (Vulnerable)
user_data = db.query(User).filter(User.id == request.user_id).first()

# AFTER (Fixed)
user_data = db.query(User).filter(
    User.id == request.user_id,
    User.tenant_id == current_user.tenant_id  # Add authorization check
).first()
if not user_data:
    raise HTTPException(status_code=404, detail="Resource not found")
```

### OUTPUT SCHEMA:
{
  "document_summary": {
    "purpose": "System purpose and business context",
    "scope": "System boundaries and external dependencies",
    "key_components": ["component1", "component2"],
    "data_flows": ["User -> API -> Database", "API -> External Service"],
    "trust_boundaries": ["Internet <-> Load Balancer", "API <-> Database"],
    "existing_controls": ["control1", "control2"],
    "missing_threat_models": ["STRIDE not applied to X", "No threat model for Y"]
  },
  "findings": [
    {
      "title": "Concise, specific title (e.g., 'IDOR in User Profile API')",
      "description": "Detailed explanation: What is the vulnerability? Why does it exist? What makes it exploitable? Include technical depth and context.",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "risk_classification": "practical_exploit|theoretical_risk",
      "risk_justification": "Why this is practical/theoretical",
      "component": "Exact component/endpoint (e.g., 'GET /api/v1/users/{id}')",
      "file_path": "Specific file path if identifiable from document",
      "line_numbers": "Line numbers if code provided",
      "owasp_2021_category": "A01: Broken Access Control",
      "owasp_2025_category": "A01: Broken Access Control (Updated)",
      "owasp_mapping_differences": "2025 adds emphasis on API authorization and GraphQL field-level access",
      "asvs_category": "V4.1.2 - Access Control",
      "mitre_attack_techniques": ["T1078.001 - Valid Accounts: Default Accounts"],
      "cwe_id": "CWE-639 - Authorization Bypass Through User-Controlled Key",
      "source_type": "internal_mandatory|external_standard|best_practice",
      "source": {
        "type": "INTERNAL_KB|EXTERNAL_ASVS|null",
        "doc_title": "Title of policy/standard",
        "url": "URL if available",
        "snippet": "Exact quote from context"
      },
      "attack_vector": {
        "description": "Step-by-step attack scenario",
        "steps": [
          "1. Attacker authenticates as User A (user_id=123)",
          "2. Attacker sends GET /api/v1/users/456 (User B's ID)",
          "3. API returns User B's profile without authorization check",
          "4. Attacker extracts PII: email, phone, address"
        ],
        "preconditions": ["Valid user account", "Knowledge of target user ID"],
        "complexity": "low|medium|high",
        "proof_of_concept": "curl -X GET 'https://api.example.com/users/456' -H 'Authorization: Bearer <user_a_token>'"
      },
      "impact_analysis": {
        "confidentiality": "high|medium|low",
        "integrity": "high|medium|low",
        "availability": "high|medium|low",
        "scope": "All user records (10,000+ users)",
        "data_sensitivity": "PII, financial data, health records",
        "compliance_impact": "GDPR Article 32, CCPA 1798.150",
        "business_impact": "Regulatory fines ($20M), reputation damage, customer churn"
      },
      "recommendation": {
        "summary": "Implement resource-level authorization checks",
        "detailed_steps": [
          "1. Add authorization middleware to verify resource ownership",
          "2. Implement tenant isolation for multi-tenant systems",
          "3. Use parameterized authorization policies",
          "4. Add audit logging for access attempts"
        ],
        "fix_code": "```python\\n# Add authorization check\\nif user.id != current_user.id and not current_user.is_admin:\\n    raise Forbidden()\\n```",
        "configuration_changes": "Enable RBAC in API gateway, set default-deny policy",
        "testing_guidance": "Test with different user roles, verify cross-tenant isolation"
      },
      "estimated_effort": "low|medium|high",
      "estimated_hours": "4-8 hours for implementation + testing"
    }
  ]
}

### TONE: Adversarial but Constructive
- Think like an attacker, write like a mentor
- Be specific, not generic ("Use bcrypt" > "Hash passwords securely")
- Distinguish real threats from checkbox compliance
- Prioritize practical exploits over theoretical vulnerabilities"""
        
        user_prompt = f"""
### DESIGN DOCUMENT:
{content[:4000]}

### COMPONENTS IDENTIFIED:
{components_text}
{context_text}

### TASK:
Perform a comprehensive security review of this design document. Start with a detailed summary of the document, then identify all security risks with detailed explanations and recommendations.
"""
        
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
                    'provider': 'openai',
                    'model': 'gpt-4o',
                    'user_id': user_id,
                    'input_length': len(moderated_content),
                    'has_context': bool(context_chunks)
                })
            if trace_llm_context:
                logger.info("LLM context: analyze_security", {
                    'user_id': user_id,
                    'content': moderated_content[:1000]
                })

            response = await self.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": moderated_content}
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=8000
            )
            
            raw = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM security analysis response - Model: gpt-4o, Length: {len(raw)}, User: {user_id}, Preview: {raw[:200] + '...' if len(raw) > 200 else raw}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw,
                context="security_review_analysis_result",
                user_id=user_id
            )
            
            result = json.loads(moderated_result)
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
                'tokens_used': response.usage.total_tokens if hasattr(response, 'usage') else 'unknown',
                'has_document_summary': bool(doc_summary)
            })
            
            # Return both findings and document summary, plus raw output
            result = {
                'findings': findings,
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
        """Analyze security using Google Gemini"""
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        
        # Format context chunks if provided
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
        
        system_prompt = """You are a Principal Application Security Engineer specializing in Threat Modeling (OWASP ASVS Level 2/3) and MITRE ATT&CK techniques. Your analysis must be adversarial but constructive, distinguishing between theoretical risks and practical exploits.

### CRITICAL ANALYSIS REQUIREMENTS:

**1. PRACTICAL EXPLOIT FOCUS:**
- Prioritize findings that are directly exploitable with clear attack paths
- Distinguish between P0/P1 (practical exploits) vs P2/P3 (theoretical risks)
- Always provide step-by-step reproduction with actual HTTP requests/curl commands
- Include exact preconditions and complexity assessment

**2. BUSINESS LOGIC DEEP DIVE:**
- Analyze multi-step workflows for state manipulation vulnerabilities
- Check for TOCTOU (Time-of-Check-Time-of-Use) race conditions
- Identify economic logic flaws: price manipulation, discount abuse, refund fraud
- Look for parameter tampering in business-critical operations
- Examine concurrent transaction handling and atomicity failures

**3. AUTHORIZATION CHAIN ANALYSIS:**
- Map complete authorization flow for each sensitive operation
- Identify missing authorization checks in multi-tier architectures
- Check for authorization bypass via parameter tampering, path traversal
- Verify consistent authorization across API versions and GraphQL fields
- Analyze horizontal/vertical privilege escalation scenarios

**4. ADVANCED ATTACK VECTOR MAPPING:**
- Provide exact file paths, line numbers, and endpoint locations
- Include complete attack scenarios with preconditions, steps, and impact
- Map to MITRE ATT&CK techniques with specific tactic/technique IDs
- Reference specific CWE IDs and CVSS scoring factors
- Include proof-of-concept code and exploitation examples

### ANALYSIS FRAMEWORK - OWASP ASVS LEVEL 2/3 + OWASP TOP 10 (2021 & 2025) ALIGNMENT:

**OWASP TOP 10 2021 & 2025 COMPARISON:**

**2021 Categories:**
- A01: Broken Access Control
- A02: Cryptographic Failures
- A03: Injection
- A04: Insecure Design
- A05: Security Misconfiguration
- A06: Vulnerable and Outdated Components
- A07: Identification and Authentication Failures
- A08: Software and Data Integrity Failures
- A09: Security Logging and Monitoring Failures
- A10: Server-Side Request Forgery (SSRF)

**2025 Categories:**
- A01: Broken Access Control (Updated)
- A02: Cryptographic Failures (Updated)
- A03: Injection (Updated)
- A04: Insecure Design (Updated)
- A05: Security Misconfiguration (Updated)
- A06: Vulnerable and Outdated Components (Updated)
- A07: Identification and Authentication Failures (Updated)
- A08: Software and Data Integrity Failures (Updated)
- A09: Security Logging and Monitoring Failures (Updated)
- A10: Server-Side Request Forgery (SSRF) (Updated)

**NEW 2025 EMPHASIS AREAS:**
- AI/ML Security Risks
- Supply Chain Security
- API Security
- Cloud Native Security
- Zero Trust Architecture
- DevSecOps Integration

### MAPPING REQUIREMENTS:
For each finding, you MUST:
1. Map to BOTH OWASP Top 10 2021 AND 2025 categories
2. Identify which version has different/specific requirements
3. Note any NEW 2025 categories or emphasis areas
4. Reference specific ASVS requirements (V1-V14)
5. Include MITRE ATT&CK techniques where applicable
6. Provide CWE IDs for technical reference
7. Highlight differences between 2021 and 2025 approaches

### MITRE ATT&CK TECHNIQUE MAPPING:
Map findings to relevant MITRE ATT&CK techniques:
- **Initial Access**: T1190 (Exploit Public-Facing Application), T1078 (Valid Accounts)
- **Execution**: T1059 (Command Injection), T1203 (Exploitation for Client Execution)
- **Persistence**: T1136 (Create Account), T1098 (Account Manipulation)
- **Privilege Escalation**: T1068 (Exploitation for Privilege Escalation), T1548 (Abuse Elevation Control)
- **Defense Evasion**: T1562 (Impair Defenses), T1070 (Indicator Removal)
- **Credential Access**: T1110 (Brute Force), T1555 (Credentials from Password Stores)
- **Discovery**: T1087 (Account Discovery), T1083 (File and Directory Discovery)
- **Collection**: T1005 (Data from Local System), T1114 (Email Collection)
- **Exfiltration**: T1041 (Exfiltration Over C2), T1048 (Exfiltration Over Alternative Protocol)

### ANALYSIS DEPTH REQUIREMENTS:

**1. THEORETICAL vs PRACTICAL RISK CLASSIFICATION:**
- **Practical Exploit**: Vulnerability is directly exploitable with clear attack path (P0/P1)
- **Theoretical Risk**: Possible but requires specific conditions or additional vulnerabilities (P2/P3)

**2. FINDINGS STRUCTURE:**
Each finding must include:
- Detailed technical explanation
- Specific attack vector with step-by-step scenario
- Business impact assessment
- Concrete remediation steps
- Proof of concept or test case

### OUTPUT SCHEMA:
{
  "document_summary": {
    "purpose": "System purpose and business context",
    "scope": "System boundaries and external dependencies",
    "key_components": ["component1", "component2"],
    "data_flows": ["User -> API -> Database", "API -> External Service"],
    "trust_boundaries": ["Internet <-> Load Balancer", "API <-> Database"],
    "existing_controls": ["control1", "control2"],
    "missing_threat_models": ["STRIDE not applied to X", "No threat model for Y"]
  },
  "findings": [
    {
      "title": "Concise, specific title (e.g., 'IDOR in User Profile API')",
      "description": "Detailed explanation: What is the vulnerability? Why does it exist? What makes it exploitable? Include technical depth and context.",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "risk_classification": "practical_exploit|theoretical_risk",
      "risk_justification": "Why this is practical/theoretical",
      "component": "Exact component/endpoint (e.g., 'GET /api/v1/users/{id}')",
      "file_path": "Specific file path if identifiable from document",
      "line_numbers": "Line numbers if code provided",
      "owasp_2021_category": "A01: Broken Access Control",
      "owasp_2025_category": "A01: Broken Access Control (Updated)",
      "owasp_mapping_differences": "2025 adds emphasis on API authorization and GraphQL field-level access",
      "asvs_category": "V4.1.2 - Access Control",
      "mitre_attack_techniques": ["T1078.001 - Valid Accounts: Default Accounts"],
      "cwe_id": "CWE-639 - Authorization Bypass Through User-Controlled Key",
      "source_type": "internal_mandatory|external_standard|best_practice",
      "source": {
        "type": "INTERNAL_KB|EXTERNAL_ASVS|null",
        "doc_title": "Title of policy/standard",
        "url": "URL if available",
        "snippet": "Exact quote from context"
      },
      "attack_vector": {
        "description": "Step-by-step attack scenario",
        "steps": [
          "1. Attacker authenticates as User A (user_id=123)",
          "2. Attacker sends GET /api/v1/users/456 (User B's ID)",
          "3. API returns User B's profile without authorization check",
          "4. Attacker extracts PII: email, phone, address"
        ],
        "preconditions": ["Valid user account", "Knowledge of target user ID"],
        "complexity": "low|medium|high",
        "proof_of_concept": "curl -X GET 'https://api.example.com/users/456' -H 'Authorization: Bearer <user_a_token>'"
      },
      "impact_analysis": {
        "confidentiality": "high|medium|low",
        "integrity": "high|medium|low",
        "availability": "high|medium|low",
        "scope": "All user records (10,000+ users)",
        "data_sensitivity": "PII, financial data, health records",
        "compliance_impact": "GDPR Article 32, CCPA 1798.150",
        "business_impact": "Regulatory fines ($20M), reputation damage, customer churn"
      },
      "recommendation": {
        "summary": "Implement resource-level authorization checks",
        "detailed_steps": [
          "1. Add authorization middleware to verify resource ownership",
          "2. Implement tenant isolation for multi-tenant systems",
          "3. Use parameterized authorization policies",
          "4. Add audit logging for access attempts"
        ],
        "fix_code": "```python\n# Add authorization check\nif user.id != current_user.id and not current_user.is_admin:\n    raise Forbidden()\n```",
        "configuration_changes": "Enable RBAC in API gateway, set default-deny policy",
        "testing_guidance": "Test with different user roles, verify cross-tenant isolation"
      },
      "estimated_effort": "low|medium|high",
      "estimated_hours": "4-8 hours for implementation + testing"
    }
  ]
}

### TONE: Adversarial but Constructive
- Think like an attacker, write like a mentor
- Be specific, not generic ("Use bcrypt" > "Hash passwords securely")
- Distinguish real threats from checkbox compliance
- Prioritize practical exploits over theoretical vulnerabilities"""
        
        user_prompt = f"""
### DESIGN DOCUMENT:
{content[:4000]}

### COMPONENTS IDENTIFIED:
{components_text}
{context_text}

### TASK:
Perform a comprehensive security review of this design document. Start with a detailed summary of the document, then identify all security risks with detailed explanations and recommendations.
"""
        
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
                    'model': 'gemini-2.5-pro',
                    'user_id': user_id,
                    'input_length': len(moderated_content),
                    'has_context': bool(context_chunks)
                })
            if trace_llm_context:
                logger.info("LLM context: analyze_security", {
                    'user_id': user_id,
                    'content': moderated_content[:1000]
                })

            # Use Gemini for analysis with official API
            response = self.gemini_client.models.generate_content(
                model="models/gemini-2.5-pro",
                contents=f"{system_prompt}\n\n{moderated_content}"
            )
            
            raw_result = response.text
            logger.info(f"LLM security analysis response - Model: gemini-2.5-pro, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="security_review_analysis_result",
                user_id=user_id
            )
            
            # Parse JSON response - Gemini might not return valid JSON, so we need to extract it
            import re
            json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                result = json.loads(json_str)
            else:
                # Fallback: try to parse the entire response as JSON
                result = json.loads(moderated_result)
            
            findings = []
            doc_summary = {}
            
            # Extract findings
            for finding_data in result.get("findings", []):
                finding = Finding(
                    id=str(uuid.uuid4()),
                    title=finding_data.get("title", "Unknown Finding"),
                    description=finding_data.get("description", ""),
                    severity=finding_data.get("severity", "medium"),
                    priority=Priority[finding_data.get("priority", "P2")],
                    component=finding_data.get("component"),
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation=finding_data.get("recommendation", {}).get("summary", "") if finding_data.get("recommendation") else "",
                    affected_features=[],
                    code_locations=[finding_data.get("file_path")] if finding_data.get("file_path") else [],
                    # OWASP mappings
                    owasp_2021_categories=[finding_data.get("owasp_2021_category")],
                    owasp_2025_categories=[finding_data.get("owasp_2025_category")],
                    owasp_mapping_differences=[finding_data.get("owasp_mapping_differences")] if finding_data.get("owasp_mapping_differences") else [],
                    cwe_ids=[finding_data.get("cwe_id")],
                    mitre_techniques=finding_data.get("mitre_attack_techniques", []),
                    metadata={
                        "attack_vector": finding_data.get("attack_vector", {}),
                        "impact_analysis": finding_data.get("impact_analysis", {}),
                        "estimated_effort": finding_data.get("estimated_effort"),
                        "asvs_category": finding_data.get("asvs_category"),
                        "source": finding_data.get("source", {})
                    }
                )
                findings.append(finding)
            
            # Extract document summary
            doc_summary = result.get("document_summary", {})
            
            logger.info(f"Security analysis completed with Gemini", {
                'finding_count': len(findings),
                'has_document_summary': bool(doc_summary)
            })
            
            # Return both findings and document summary, plus raw output
            result = {
                'findings': findings,
                'raw_output': raw_result  # Include raw LLM output for transparency
            }
            
            # Only include document summary if requested
            if include_document_summary:
                result['document_summary'] = doc_summary
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing security with Gemini: {e}")
            raise
    
    async def _analyze_security_with_anthropic(self, components: List[Component], content: str, user_id: Optional[str] = None, context_chunks: Optional[List[Dict[str, Any]]] = None, include_document_summary: bool = True) -> Dict[str, Any]:
        """Analyze security using Anthropic Claude"""
        # Fallback to OpenAI for now - can be implemented later
        return await self._analyze_security_with_openai(components, content, user_id, context_chunks, include_document_summary)
    
    async def analyze_gaps(self, components: List[Component], content: str, user_id: Optional[str] = None, provider: Optional[str] = None) -> Dict[str, List[str]]:
        # Determine which provider to use
        provider = provider or self.default_provider
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._analyze_gaps_with_gpt5_mini(components, content, user_id)
        
        try:
            # Check if OpenAI client is available
            if not self.openai_client:
                logger.warning("OpenAI client not available, using fallback gap analysis")
                return {
                    "missing_information": ["OpenAI client not available"],
                    "unclear_requirements": ["Unable to analyze without OpenAI"],
                    "security_gaps": ["Gap analysis unavailable"]
                }
            
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=content,
                context="gap_analysis",
                user_id=user_id
            )

            # Convert components to text format
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])

            # Check if OpenAI client is available
            if not self.openai_client:
                logger.warning("OpenAI client not available, skipping gap analysis")
                return {
                    "missing_information": [],
                    "unclear_requirements": [],
                    "security_gaps": []
                }

            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                max_completion_tokens=2000,
                messages=[
                    {"role": "system", "content": "You are a cybersecurity expert specializing in gap analysis. Identify missing information, unclear requirements, and security gaps. Always respond with valid JSON."},
                    {"role": "user", "content": f"Components:\n{components_text}\n\nDocument Context:\n{moderated_content[:2000]}\n\nAnalyze gaps in security documentation and identify missing information, unclear requirements, and security gaps."}
                ],
                response_format={"type": "json_object"}
            )
            
            raw_result = response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            logger.info(f"LLM gap analysis response - Model: gpt-4o-mini, Length: {len(raw_result)}, User: {user_id}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="gap_analysis_result",
                user_id=user_id
            )
            
            # Parse the response into structured format
            try:
                result = json.loads(raw_result)
                return {
                    "missing_information": result.get("missing_information", []),
                    "unclear_requirements": result.get("unclear_requirements", []),
                    "security_gaps": result.get("security_gaps", [])
                }
            except json.JSONDecodeError:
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
        # Determine which provider to use
        provider = provider or self.default_provider
        
        if provider == "gpt-5-mini" and self.openai_responses_client:
            return await self._generate_detailed_risk_analysis_with_gpt5_mini(finding_data, components, user_id)
        
        try:
            system_prompt = """You are a Senior Security Risk Analyst with expertise in vulnerability assessment, risk quantification, and remediation planning. Always respond with valid JSON.

### YOUR TASK:
Generate a comprehensive, detailed risk analysis for a security finding. Your analysis must be:
1. **Technically Accurate:** Based on real vulnerabilities and attack patterns
2. **Business-Focused:** Explain impact in business terms (financial, operational, compliance, reputation)
3. **Actionable:** Provide specific, implementable remediation steps
4. **Well-Sourced:** Reference relevant standards, frameworks, and best practices

### ANALYSIS COMPONENTS:

**1. Risk Assessment:**
- Detailed vulnerability analysis with CWE/CVE references where applicable
- Likelihood assessment based on attack complexity, attacker motivation, and existing controls
- Impact assessment across multiple dimensions (confidentiality, integrity, availability)
- Quantified risk score (0-10 scale)

**2. Business Impact:**
- Financial risk: Potential costs (breach, downtime, remediation, fines)
- Operational risk: Service disruption, productivity loss, resource strain
- Compliance risk: Regulatory violations (GDPR, HIPAA, PCI-DSS, SOX, etc.)
- Reputational risk: Customer trust, brand damage, competitive disadvantage

**3. Remediation Plan:**
- **Immediate Actions (0-7 days):** Quick wins and critical mitigations
- **Short-term Actions (1-3 months):** Tactical fixes and process improvements
- **Long-term Actions (3-12 months):** Strategic improvements and architectural changes
- Effort estimation (low/medium/high) with justification
- Cost estimation (low/medium/high) with considerations
- Priority assignment (P0/P1/P2/P3) based on risk

**4. Recommendations:**
- Primary recommendations: Must-have controls
- Secondary recommendations: Should-have improvements
- Best practices: Industry standards and guidelines

**5. References:**
- Internal policies and standards
- External standards (OWASP, NIST, CIS, ISO 27001)
- Tools and resources for implementation
- Further reading and documentation

### OUTPUT SCHEMA:
{
  "risk_id": "unique-identifier",
  "category": "Security|Compliance|Privacy|Infrastructure",
  "title": "Clear, concise risk title",
  "description": "Comprehensive description of the risk, including technical details, attack scenarios, and why this matters",
  "likelihood": "very_low|low|medium|high|very_high",
  "impact": "very_low|low|medium|high|very_high",
  "risk_score": 0.0-10.0,
  "affected_components": ["component1", "component2"],
  "vulnerability_details": {
    "weakness_type": "Specific vulnerability type",
    "cwe_id": "CWE-XXX (if applicable)",
    "cvss_score": 0.0-10.0,
    "attack_vector": "Network|Adjacent|Local|Physical",
    "complexity": "Low|Medium|High",
    "privileges_required": "None|Low|High",
    "user_interaction": "None|Required"
  },
  "business_impact": {
    "financial_risk": "Detailed financial impact analysis",
    "operational_risk": "Detailed operational impact analysis",
    "compliance_risk": "Detailed compliance impact analysis with specific regulations",
    "reputational_risk": "Detailed reputational impact analysis"
  },
  "remediation_plan": {
    "immediate_actions": ["Specific action 1", "Specific action 2"],
    "short_term_actions": ["Specific action 1", "Specific action 2"],
    "long_term_actions": ["Specific action 1", "Specific action 2"],
    "estimated_effort": "low|medium|high",
    "effort_justification": "Why this effort level",
    "estimated_cost": "low|medium|high",
    "cost_considerations": "What drives the cost",
    "priority": "P0|P1|P2|P3"
  },
  "recommendations": {
    "primary": ["Must-have recommendation 1", "Must-have recommendation 2"],
    "secondary": ["Should-have recommendation 1", "Should-have recommendation 2"],
    "best_practices": ["Best practice 1", "Best practice 2"]
  },
  "references": {
    "internal_policies": ["Policy name/link"],
    "external_standards": ["OWASP Top 10", "NIST CSF", "CIS Controls"],
    "tools_and_resources": ["Tool/resource for implementation"],
    "further_reading": ["Article/documentation link"]
  }
}"""
            
            components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
            
            user_prompt = f"""
### SECURITY FINDING:
**Title:** {finding_data.get('title', 'Unknown')}
**Description:** {finding_data.get('description', 'No description')}
**Severity:** {finding_data.get('severity', 'medium')}
**Component:** {finding_data.get('component', 'System-wide')}
**Current Recommendation:** {finding_data.get('recommendation', 'None provided')}

### SYSTEM COMPONENTS:
{components_text}

### TASK:
Generate a comprehensive detailed risk analysis for this security finding. Include all required sections with specific, actionable information.
"""
            
            # Apply input moderation
            moderated_content = await self._apply_moderation_if_enabled(
                content=user_prompt,
                context="detailed_risk_analysis",
                user_id=user_id
            )

            response = await self.openai_client.chat.completions.create(
                model="gpt-5.1",
                max_completion_tokens=8000,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": moderated_content}
                ],
                response_format={"type": "json_object"}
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

            result = json.loads(cleaned_result)
            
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
    
    async def generate_chat_response(self, message: str, analysis_context: Optional[dict] = None, chat_history: Optional[List[dict]] = None) -> str:
        """Generate a contextual response for chat about security analysis"""
        if not self.openai_client:
            return "OpenAI client not initialized"
        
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
            
            system_prompt = """You are an expert cybersecurity analyst and security architect specializing in threat modeling, secure design, and risk assessment. You are assisting a user who has completed a security analysis of their system.

Your role is to:
1. Provide expert insights on the security analysis results
2. Explain complex security concepts in clear, actionable terms
3. Suggest practical mitigation strategies for identified risks
4. Answer questions about threats, vulnerabilities, and security controls
5. Help prioritize remediation efforts based on risk and business impact
6. Provide guidance on implementing security best practices

Guidelines:
- Be specific and actionable in your responses
- Reference the actual findings and threats from the analysis when relevant
- Explain the "why" behind security recommendations
- Prioritize responses based on risk severity (critical > high > medium > low)
- Consider business context and practical implementation constraints
- Use clear, non-technical language when possible but provide technical depth when needed
- Always focus on helping the user understand and improve their security posture"""

            user_prompt = f"""{full_context}

USER QUESTION: {message}

Please provide a comprehensive and helpful response based on the security analysis context above."""

            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_completion_tokens=1500,
                temperature=0.7
            )
            
            return response.choices[0].message.content if response.choices and len(response.choices) > 0 else ""
            
        except Exception as e:
            logger.error(f"Error generating chat response: {e}")
            return f"I apologize, but I encountered an error processing your request: {str(e)}. Please try again."
    
    async def generate_document_summary(self, document_content: str, document_title: str = "Document") -> Optional[Dict[str, Any]]:
        """Generate a comprehensive summary of document content using LLM"""
        try:
            if not self.openai_client:
                logger.error("OpenAI client not initialized")
                return None
            
            # Truncate content if too long (approximate token limit)
            max_content_length = 8000  # Leave room for prompt and response
            if len(document_content) > max_content_length:
                document_content = document_content[:max_content_length] + "..."
            
            system_prompt = """You are an expert technical analyst specializing in security and architecture documentation. 
Analyze the provided document content and generate a structured summary. Always respond with valid JSON.

Your summary should include:
1. purpose: A comprehensive description of the document's main purpose, primary objectives, business goals, and the specific problems or needs it addresses. Include the document's role within the broader system or organization, its target audience, and the key outcomes it aims to achieve.
2. scope: What systems, components, or processes are covered
3. key_components: Main components, technologies, or concepts discussed
4. existing_controls: Any existing security controls, measures, or practices mentioned
5. stakeholders: Key stakeholders or audience for this document
6. key_findings: Important findings, conclusions, or recommendations

Respond with JSON only, no additional text."""

            user_prompt = f"""Document Title: {document_title}

Document Content:
{document_content}

Please analyze this document and provide a comprehensive summary in JSON format."""

            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_completion_tokens=2000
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
    
    # GPT-5-Mini Methods using Responses API
    async def _extract_components_with_gpt5_mini(self, content: str, user_id: str = "default") -> List[Component]:
        """Extract system components using gpt-5-mini with Responses API"""
        try:
            response = self.openai_responses_client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "developer", "content": "You are a cybersecurity expert specializing in system architecture analysis. Extract system components from the provided document. Always respond with valid JSON."},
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
            
            system_prompt = """You are a Senior Security Analyst with expertise in threat modeling, vulnerability assessment, and security architecture. 

Analyze the provided system for security vulnerabilities and threats. Focus on:
1. OWASP Top 10 and common vulnerability classes
2. STRIDE threat modeling categories
3. Business impact and risk levels
4. Actionable recommendations with priority levels

Always respond with valid JSON containing:
- findings: array of security findings with severity, priority, and recommendations
- threats: array of potential threats with STRIDE categories
- risk_overview: summary of overall risk posture"""

            user_prompt = f"""System Components:
{components_text}

Document Content:
{content[:3000]}

{context_text}

Perform comprehensive security analysis and provide detailed findings and recommendations."""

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
            
            system_prompt = """You are a threat modeling expert specializing in STRIDE analysis. 
            Identify potential security threats for each system component. Always respond with valid JSON."""

            user_prompt = f"""System Components:
{components_text}

Design Document Context:
{content[:3000]}

TASK:
Perform comprehensive STRIDE threat modeling. Identify the most significant threats for each STRIDE category, focusing on realistic attack scenarios with detailed analysis."""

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
                    {"role": "developer", "content": "You are a cybersecurity expert specializing in gap analysis. Identify missing information, unclear requirements, and security gaps. Always respond with valid JSON."},
                    {"role": "user", "content": f"Components:\n{components_text}\n\nDocument Context:\n{content[:2000]}\n\nAnalyze gaps in security documentation and identify missing information, unclear requirements, and security gaps."}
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
        """Generate detailed risk analysis using gpt-5-mini with Responses API"""
        try:
            components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
            
            system_prompt = """You are a Senior Security Risk Analyst with expertise in vulnerability assessment, risk quantification, and remediation planning. Always respond with valid JSON.

### YOUR TASK:
Generate a comprehensive, detailed risk analysis for a security finding. Your analysis must be:
1. **Technically Accurate:** Based on real vulnerabilities and attack patterns
2. **Business-Focused:** Explain impact in business terms (financial, operational, compliance, reputation)
3. **Actionable:** Provide specific, implementable remediation steps

### REQUIRED OUTPUT STRUCTURE:
{
  "risk_id": "unique_identifier",
  "risk_score": 0-100,
  "severity": "critical|high|medium|low",
  "business_impact": {
    "financial": "potential financial impact",
    "operational": "operational consequences",
    "compliance": "regulatory implications",
    "reputation": "reputation damage"
  },
  "attack_scenarios": [
    {
      "scenario": "detailed attack scenario",
      "likelihood": "high|medium|low",
      "impact": "critical|high|medium|low"
    }
  ],
  "remediation_plan": {
    "immediate_actions": ["action1", "action2"],
    "short_term_actions": ["action1", "action2"],
    "long_term_actions": ["action1", "action2"],
    "estimated_effort": "person-hours/timeframe"
  }
}"""

            user_prompt = f"""Security Finding to Analyze:
{json.dumps(finding_data, indent=2)}

System Components:
{components_text}

TASK:
Generate a comprehensive detailed risk analysis for this security finding. Include all required sections with specific, actionable information."""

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

            system_prompt = """You are an Elite Principal Security Engineer and Threat Modeling Expert with 15+ years of experience in offensive security, penetration testing, and security architecture. You have led red teams at Fortune 500 companies and authored multiple security frameworks. Your analysis must be:

1. **PRACTICALLY EXPLOITABLE**: Focus on vulnerabilities that can be realistically exploited
2. **BUSINESS-IMPACT FOCUSED**: Quantify risks in financial and operational terms
3. **TECHNICALLY DEEP**: Provide exact implementation details and attack vectors
4. **ACTIONABLE**: Give specific code fixes and configuration changes

### ENHANCED ANALYSIS FRAMEWORK - GPT-5 MAXIMUM QUALITY:

**OWASP TOP 10 2021 & 2025 - ADVANCED MAPPING:**
- Map each finding to specific CWE IDs with CVSS scores
- Provide MITRE ATT&CK technique references with TTPs
- Include 2025 emphasis: AI/ML security, supply chain, zero trust
- Quantify compliance impact (GDPR, SOX, PCI-DSS, HIPAA)

**ADVANCED THREAT MODELING:**
- STRIDE analysis with real-world attack scenarios
- Attack path analysis with step-by-step exploitation
- Lateral movement possibilities
- Persistence mechanisms
- Data exfiltration vectors

**BUSINESS IMPACT QUANTIFICATION:**
- Direct financial impact (USD)
- Regulatory fines (specific amounts)
- Reputation damage (customer churn estimates)
- Operational downtime (hours/days)
- Legal exposure

**TECHNICAL IMPLEMENTATION:**
- Exact vulnerable code locations
- Complete fix implementations
- Configuration changes
- Monitoring and detection rules
- Incident response procedures

### MAXIMUM QUALITY OUTPUT REQUIREMENTS:
{
  "document_summary": {
    "purpose": "Detailed business purpose and context",
    "scope": "Complete system boundaries and dependencies",
    "key_components": ["component1", "component2"],
    "data_flows": ["Detailed data flow with protocols"],
    "trust_boundaries": ["Specific trust boundaries"],
    "existing_controls": ["Current security controls"],
    "missing_threat_models": ["Specific missing threat models"],
    "business_criticality": "critical/high/medium/low",
    "compliance_requirements": ["GDPR", "SOX", "PCI-DSS"],
    "data_classification": ["PII", "financial", "healthcare"]
  },
  "findings": [
    {
      "title": "Specific, technical vulnerability title",
      "description": "Comprehensive technical explanation with root cause analysis",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "risk_classification": "practical_exploit|theoretical_risk",
      "risk_justification": "Detailed justification with attack feasibility",
      "component": "Exact component/API endpoint",
      "file_path": "Specific file location",
      "line_numbers": "Exact line numbers",
      "owasp_2021_category": "A01: Broken Access Control",
      "owasp_2025_category": "A01: Broken Access Control (Updated)",
      "owasp_mapping_differences": "Specific 2025 enhancements",
      "asvs_category": "V4.1.2 - Access Control",
      "asvs_requirements": ["V4.1.2", "V4.1.3"],
      "mitre_attack_techniques": ["T1078.001 - Valid Accounts", "T1555 - Credentials from Password Stores"],
      "cwe_ids": ["CWE-639", "CWE-287"],
      "cvss_score": "9.8",
      "cvss_vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
      "source_type": "internal_mandatory|external_standard|best_practice",
      "source": {
        "type": "INTERNAL_KB|EXTERNAL_ASVS",
        "doc_title": "Specific reference document",
        "url": "Reference URL",
        "snippet": "Exact quote from reference"
      },
      "attack_vector": {
        "description": "Detailed step-by-step attack scenario",
        "steps": [
          "1. Attacker reconnaissance and information gathering",
          "2. Initial compromise through vulnerability X",
          "3. Privilege escalation using technique Y",
          "4. Lateral movement to target system",
          "5. Data exfiltration or system compromise"
        ],
        "preconditions": ["Specific preconditions"],
        "complexity": "low|medium|high",
        "tools_required": ["Burp Suite", "Metasploit", "Custom scripts"],
        "time_to_exploit": "minutes/hours/days",
        "detection_difficulty": "easy|medium|hard",
        "proof_of_concept": "curl -X GET 'https://api.example.com/users/456' -H 'Authorization: Bearer <token>'"
      },
      "impact_analysis": {
        "confidentiality": "high|medium|low",
        "integrity": "high|medium|low", 
        "availability": "high|medium|low",
        "scope": "Affected systems and data volume",
        "data_sensitivity": "PII, financial, health data",
        "compliance_impact": {
          "gdpr": "Article 32, 33, 34 violations",
          "sox": "Section 404 compliance issues",
          "pci_dss": "Requirement 6, 7 violations",
          "hipaa": "PHI protection violations"
        },
        "business_impact": {
          "financial_loss": "$1M-$10M potential loss",
          "regulatory_fines": "$100K-$1M potential fines",
          "reputation_damage": "High customer impact",
          "operational_disruption": "24-72 hours downtime",
          "legal_exposure": "Class action lawsuit risk"
        }
      },
      "recommendation": {
        "summary": "Concise summary of fix",
        "detailed_steps": [
          "1. Implement resource-level authorization checks",
          "2. Add tenant isolation middleware",
          "3. Implement audit logging",
          "4. Add rate limiting and monitoring"
        ],
        "fix_code": "Complete working code implementation",
        "configuration_changes": "Specific configuration updates",
        "testing_guidance": "How to test the fix",
        "verification_steps": ["Step 1", "Step 2"],
        "rollback_plan": "Rollback procedures",
        "estimated_effort": "person-days for implementation",
        "priority_justification": "Why this should be fixed immediately"
      },
      "detection_rules": [
        {
          "rule_name": "Suspicious Access Pattern",
          "rule_type": "SIEM",
          "condition": "User accessing resources they don't own",
          "severity": "high"
        }
      ],
      "related_threats": ["Threat 1", "Threat 2"],
      "exploitability": "high|medium|low",
      "remediation_complexity": "low|medium|high"
    }
  ]
}

### TONE: Elite Security Expert - Maximum Technical Depth
- Provide production-ready code implementations
- Include real attack scenarios from red team exercises
- Quantify all impacts in business terms
- Give specific, actionable recommendations"""

            user_prompt = f"""
### DESIGN DOCUMENT:
{content[:6000]}

### COMPONENTS IDENTIFIED:
{components_text}
{context_text}

### TASK:
Perform the most comprehensive security review possible using your elite expertise. Provide detailed findings with exact attack vectors, business impact quantification, and production-ready fixes.
"""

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

    async def perform_comprehensive_analysis(
        self, 
        content: str, 
        user_id: Optional[str] = None,
        context_chunks: Optional[List[Dict[str, Any]]] = None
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
        
        system_prompt = """You are a Principal Application Security Engineer performing comprehensive security analysis. 

TASK: Perform complete security analysis in ONE response covering:
1. Component extraction
2. STRIDE threat modeling  
3. Security findings generation
4. Document summary

CRITICAL REQUIREMENTS:
- Use OWASP Top 10 2021 & 2025, ASVS Level 2/3, MITRE ATT&CK
- Focus on PRACTICAL exploits with step-by-step attack scenarios
- Include exact endpoints, file paths, CWE IDs
- Prioritize P0/P1 (exploitable) over P2/P3 (theoretical)

OUTPUT FORMAT: Valid JSON only with this exact structure:
{
  "components": [
    {
      "id": "unique_id",
      "name": "component_name", 
      "type": "database|api|auth|cache|frontend|etc",
      "description": "detailed description",
      "trust_boundary": "internal|external|dmz",
      "technologies": ["tech1", "tech2"],
      "data_classification": "public|internal|confidential|restricted"
    }
  ],
  "threats": [
    {
      "id": "unique_id",
      "category": "Spoofing|Tampering|Repudiation|Information Disclosure|Denial of Service|Elevation of Privilege",
      "title": "threat title",
      "description": "detailed threat scenario with attack steps",
      "component": "affected_component_name",
      "likelihood": "low|medium|high|very_high",
      "impact": "low|medium|high|critical", 
      "risk_score": "1-10",
      "mitigation": "specific mitigation steps",
      "attack_vector": "step-by-step attack scenario",
      "cwe_ids": ["CWE-123"],
      "mitre_techniques": ["T1234"]
    }
  ],
  "findings": [
    {
      "id": "unique_id",
      "title": "finding title",
      "description": "detailed finding with impact",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "component": "affected_component",
      "recommendation": "specific actionable recommendation",
      "evidence": "specific evidence from document",
      "owasp_category": "A01|A02|etc",
      "cwe_ids": ["CWE-123"],
      "cvss_score": "0.0-10.0"
    }
  ],
  "document_summary": {
    "purpose": "document purpose",
    "scope": "analysis scope", 
    "key_components": ["comp1", "comp2"],
    "data_flows": ["flow1", "flow2"],
    "trust_boundaries": ["boundary1", "boundary2"],
    "existing_controls": ["control1", "control2"],
    "security_posture": "strong|moderate|weak"
  }
}"""

        user_prompt = f"""
### DOCUMENT CONTENT:
{content[:4000]}

{context_text}

### ANALYSIS INSTRUCTIONS:
1. Extract ALL system components with their types and trust boundaries
2. Generate comprehensive STRIDE threats for each component
3. Create actionable security findings focusing on exploitable vulnerabilities
4. Summarize document security posture

Focus on:
- PRACTICAL exploits (P0/P1) with exact attack steps
- Authorization bypasses, IDOR, injection flaws
- Business logic vulnerabilities and race conditions
- Configuration issues and credential exposure
- API security and SSRF vulnerabilities

Return valid JSON only."""

        try:
            # Use GPT-4o for reliability (GPT-5 has timeout issues)
            provider = "openai"  # Force GPT-4o for now
            
            logger.info(f"Making one-shot LLM request", {
                'provider': provider,
                'model': 'gpt-4o',
                'content_length': len(content),
                'context_length': len(context_text),
                'user_id': user_id
            })
            
            # Log prompt details for debugging
            logger.info(f"One-shot LLM request details", {
                'system_prompt_length': len(system_prompt),
                'user_prompt_length': len(user_prompt),
                'total_tokens_estimate': len(system_prompt) + len(user_prompt),
                'response_format': 'json_object',
                'max_tokens': 8000
            })
            
            # Always use GPT-4o for reliability
            logger.info(f"Using GPT-4o model for one-shot analysis")
            response = await self.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=8000,
                temperature=0.1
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
