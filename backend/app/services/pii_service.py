import re
from typing import Any, Dict, List


class PIIService:
    def __init__(self):
        # Patterns for PII detection
        self.pii_patterns = {
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'phone': r'\b(?:\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b',
            'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
            'credit_card': r'\b(?:\d{4}[-\s]?){3}\d{4}\b',
            'ip_address': r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b',
            'api_key': r'(?i)(api[_-]?key|apikey)\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{16,})["\']?',
            'password': r'(?i)(password|passwd|pwd)\s*[:=]\s*["\']?([^\s"\']{6,})["\']?',
            'secret': r'(?i)(secret|token)\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{16,})["\']?',
            'aws_key': r'AKIA[0-9A-Z]{16}',
            'github_token': r'ghp_[a-zA-Z0-9]{36}',
            'jwt_token': r'eyJ[a-zA-Z0-9_-]*\.eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*'
        }
        
        # Additional patterns for sensitive information
        self.sensitive_patterns = {
            'database_url': r'(?i)(database[_-]?url|db[_-]?url)\s*[:=]\s*["\']?([^\s"\']+)["\']?',
            'connection_string': r'(?i)(connection[_-]?string|conn[_-]?str)\s*[:=]\s*["\']?([^\s"\']+)["\']?',
            'private_key': r'-----BEGIN (RSA )?PRIVATE KEY-----',
            'certificate': r'-----BEGIN CERTIFICATE-----'
        }

    async def redact_pii(self, text: str) -> str:
        """Redact PII and sensitive information from text"""
        redacted_text = text
        
        # Redact PII patterns
        for pii_type, pattern in self.pii_patterns.items():
            redacted_text = re.sub(pattern, f'[REDACTED_{pii_type.upper()}]', redacted_text, flags=re.IGNORECASE)
        
        # Redact sensitive patterns
        for sensitive_type, pattern in self.sensitive_patterns.items():
            redacted_text = re.sub(pattern, f'[REDACTED_{sensitive_type.upper()}]', redacted_text, flags=re.IGNORECASE)
        
        # Handle multi-line patterns (like private keys)
        redacted_text = self._redact_multiline_patterns(redacted_text)
        
        return redacted_text

    def _redact_multiline_patterns(self, text: str) -> str:
        """Redact multi-line patterns like private keys"""
        lines = text.split('\n')
        redacted_lines = []
        i = 0
        
        while i < len(lines):
            line = lines[i]
            
            # Check for private key headers
            if '-----BEGIN' in line and 'PRIVATE KEY-----' in line:
                redacted_lines.append('[REDACTED_PRIVATE_KEY]')
                # Skip until we find the end
                i += 1
                while i < len(lines) and '-----END' not in lines[i]:
                    i += 1
                if i < len(lines):
                    i += 1  # Skip the END line
                continue
            
            # Check for certificates
            elif '-----BEGIN' in line and 'CERTIFICATE-----' in line:
                redacted_lines.append('[REDACTED_CERTIFICATE]')
                i += 1
                while i < len(lines) and '-----END' not in lines[i]:
                    i += 1
                if i < len(lines):
                    i += 1
                continue
            
            redacted_lines.append(line)
            i += 1
        
        return '\n'.join(redacted_lines)

    async def detect_pii(self, text: str) -> Dict[str, List[str]]:
        """Detect PII in text and return categorized findings"""
        findings = {}
        
        # Check PII patterns
        for pii_type, pattern in self.pii_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                findings[pii_type] = matches
        
        # Check sensitive patterns
        for sensitive_type, pattern in self.sensitive_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                findings[sensitive_type] = matches
        
        return findings

    async def validate_redaction(self, original_text: str, redacted_text: str) -> Dict[str, Any]:
        """Validate that PII has been properly redacted"""
        original_pii = await self.detect_pii(original_text)
        remaining_pii = await self.detect_pii(redacted_text)
        
        validation_result = {
            'original_pii_count': sum(len(matches) for matches in original_pii.values()),
            'remaining_pii_count': sum(len(matches) for matches in remaining_pii.values()),
            'redaction_success': True,
            'remaining_issues': {}
        }
        
        # Check if any PII remains
        if validation_result['remaining_pii_count'] > 0:
            validation_result['redaction_success'] = False
            validation_result['remaining_issues'] = remaining_pii
        
        return validation_result

    async def get_pii_summary(self, text: str) -> Dict[str, Any]:
        """Get a summary of PII found in text"""
        pii_findings = await self.detect_pii(text)
        
        summary = {
            'total_pii_types': len(pii_findings),
            'total_pii_instances': sum(len(matches) for matches in pii_findings.values()),
            'pii_by_type': pii_findings,
            'has_sensitive_data': len(pii_findings) > 0,
            'risk_level': self._assess_risk_level(pii_findings)
        }
        
        return summary

    def _assess_risk_level(self, pii_findings: Dict[str, List[str]]) -> str:
        """Assess the risk level based on types of PII found"""
        high_risk_types = ['ssn', 'credit_card', 'api_key', 'password', 'secret', 'aws_key', 'github_token', 'jwt_token']
        medium_risk_types = ['email', 'phone', 'database_url', 'connection_string', 'private_key', 'certificate']
        
        has_high_risk = any(pii_type in pii_findings for pii_type in high_risk_types)
        has_medium_risk = any(pii_type in pii_findings for pii_type in medium_risk_types)
        
        if has_high_risk:
            return 'HIGH'
        elif has_medium_risk:
            return 'MEDIUM'
        elif pii_findings:
            return 'LOW'
        else:
            return 'NONE'
