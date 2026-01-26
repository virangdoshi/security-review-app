"""
Document Classification Service
Classifies and processes different types of engineering documents
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class DocumentType(Enum):
    PRD = "prd"
    DESIGN_DOC = "design_doc"
    ARCHITECTURE_DIAGRAM = "architecture_diagram"
    TECHNICAL_SPEC = "technical_spec"
    API_DOC = "api_doc"
    SECURITY_POLICY = "security_policy"
    COMPLIANCE_DOC = "compliance_doc"
    UNKNOWN = "unknown"

@dataclass
class DocumentMetadata:
    """Metadata extracted from engineering documents"""
    title: str
    document_type: DocumentType
    components: List[str]
    technologies: List[str]
    security_controls: List[str]
    stakeholders: List[str]
    version: Optional[str] = None
    author: Optional[str] = None
    last_reviewed: Optional[str] = None
    compliance_standards: List[str] = None

class DocumentClassifier:
    """Classifies and extracts metadata from engineering documents"""
    
    def __init__(self):
        self.prd_keywords = [
            'product requirements', 'requirements document', 'functional requirements',
            'user stories', 'acceptance criteria', 'business requirements',
            'product specification', 'feature requirements', 'stakeholder requirements'
        ]
        
        self.design_keywords = [
            'design document', 'technical design', 'system design', 'solution design',
            'architecture design', 'high-level design', 'low-level design',
            'design specification', 'technical specification'
        ]
        
        self.architecture_keywords = [
            'architecture diagram', 'system architecture', 'technical architecture',
            'infrastructure architecture', 'application architecture',
            'data architecture', 'security architecture', 'network architecture'
        ]
        
        self.technical_keywords = [
            'technical specification', 'implementation guide', 'engineering document',
            'technical manual', 'system specification', 'interface specification',
            'data model', 'database schema', 'api specification'
        ]
        
        self.security_keywords = [
            'security policy', 'security standard', 'security guideline',
            'security procedure', 'security controls', 'security requirements',
            'threat model', 'risk assessment', 'compliance requirements'
        ]
        
        self.compliance_keywords = [
            'compliance', 'regulation', 'standard', 'audit', 'certification',
            'gdpr', 'soc2', 'iso27001', 'pci-dss', 'hipaa', 'sox'
        ]
        
        # Technology patterns
        self.tech_patterns = [
            r'\b(aws|azure|gcp|kubernetes|docker|terraform|ansible)\b',
            r'\b(java|python|javascript|typescript|go|rust|c\+\+|c#)\b',
            r'\b(react|angular|vue|node\.js|express|django|flask|spring)\b',
            r'\b(postgresql|mysql|mongodb|redis|elasticsearch|cassandra)\b',
            r'\b(kafka|rabbitmq|sqs|sns|eventbus)\b',
            r'\b(jwt|oauth|saml|sso|mfa|2fa)\b'
        ]
        
        # Component patterns
        self.component_patterns = [
            r'\b(api|service|microservice|component|module|library)\b',
            r'\b(database|db|cache|queue|message|event)\b',
            r'\b(server|client|frontend|backend|web|mobile)\b',
            r'\b(load balancer|gateway|proxy|firewall|cdn)\b'
        ]
        
        # Security control patterns
        self.security_patterns = [
            r'\b(authentication|authorization|encryption|hashing)\b',
            r'\b(firewall|waf|ids|ips|siem)\b',
            r'\b(backup|disaster recovery|failover|redundancy)\b',
            r'\b(audit logging|monitoring|alerting)\b',
            r'\b(input validation|sanitization|escaping)\b'
        ]

    def classify_document(self, title: str, content: str, filename: str = "") -> DocumentType:
        """Classify document type based on content and metadata"""
        title_lower = title.lower()
        content_lower = content.lower()
        filename_lower = filename.lower()
        
        # Check for explicit document type indicators (prioritize more specific types)
        # Special case: PRD pattern at start of title
        if title_lower.startswith('prd -') or title_lower.startswith('prd:') or \
           any(keyword in title_lower for keyword in self.prd_keywords) or \
           any(keyword in filename_lower for keyword in ['prd', 'requirements', 'specification']):
            return DocumentType.PRD
            
        if any(keyword in title_lower for keyword in self.design_keywords) or \
           any(keyword in filename_lower for keyword in ['design', 'hld', 'lld']):
            return DocumentType.DESIGN_DOC
            
        if any(keyword in title_lower for keyword in self.architecture_keywords) or \
           any(keyword in filename_lower for keyword in ['architecture', 'diagram', 'infra']):
            return DocumentType.ARCHITECTURE_DIAGRAM
            
        if any(keyword in title_lower for keyword in self.security_keywords) or \
           any(keyword in filename_lower for keyword in ['security', 'policy', 'control']):
            return DocumentType.SECURITY_POLICY
            
        if any(keyword in title_lower for keyword in self.compliance_keywords) or \
           any(keyword in filename_lower for keyword in ['compliance', 'audit', 'standard']):
            return DocumentType.COMPLIANCE_DOC
            
        if any(keyword in title_lower for keyword in self.technical_keywords) or \
           any(keyword in filename_lower for keyword in ['technical', 'spec', 'manual']):
            return DocumentType.TECHNICAL_SPEC
        
        # Content-based classification
        content_score = {
            DocumentType.PRD: self._calculate_content_score(content_lower, self.prd_keywords),
            DocumentType.DESIGN_DOC: self._calculate_content_score(content_lower, self.design_keywords),
            DocumentType.ARCHITECTURE_DIAGRAM: self._calculate_content_score(content_lower, self.architecture_keywords),
            DocumentType.TECHNICAL_SPEC: self._calculate_content_score(content_lower, self.technical_keywords),
            DocumentType.SECURITY_POLICY: self._calculate_content_score(content_lower, self.security_keywords),
            DocumentType.COMPLIANCE_DOC: self._calculate_content_score(content_lower, self.compliance_keywords)
        }
        
        # Return the type with highest score, or unknown if all scores are low
        max_score = max(content_score.values())
        if max_score > 0.1:  # Threshold for classification
            return max(content_score, key=content_score.get)
        
        return DocumentType.UNKNOWN

    def extract_metadata(self, title: str, content: str, document_type: DocumentType) -> DocumentMetadata:
        """Extract structured metadata from document"""
        return DocumentMetadata(
            title=title,
            document_type=document_type,
            components=self._extract_components(content),
            technologies=self._extract_technologies(content),
            security_controls=self._extract_security_controls(content),
            stakeholders=self._extract_stakeholders(content),
            version=self._extract_version(content),
            author=self._extract_author(content),
            last_reviewed=self._extract_review_date(content),
            compliance_standards=self._extract_compliance_standards(content)
        )

    def _calculate_content_score(self, content: str, keywords: List[str]) -> float:
        """Calculate how well content matches a document type"""
        matches = sum(1 for keyword in keywords if keyword in content)
        return matches / len(keywords) if keywords else 0

    def _extract_components(self, content: str) -> List[str]:
        """Extract system components from content"""
        components = set()
        content_lower = content.lower()
        
        for pattern in self.component_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            components.update(matches)
        
        return list(components)

    def _extract_technologies(self, content: str) -> List[str]:
        """Extract technologies from content"""
        technologies = set()
        content_lower = content.lower()
        
        for pattern in self.tech_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            technologies.update(matches)
        
        return list(technologies)

    def _extract_security_controls(self, content: str) -> List[str]:
        """Extract security controls from content"""
        controls = set()
        content_lower = content.lower()
        
        for pattern in self.security_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            controls.update(matches)
        
        return list(controls)

    def _extract_stakeholders(self, content: str) -> List[str]:
        """Extract stakeholders from content"""
        stakeholders = set()
        
        # Look for common stakeholder patterns
        stakeholder_patterns = [
            r'\b(product manager|pm|product owner|po)\b',
            r'\b(technical lead|tech lead|architect|engineering manager)\b',
            r'\b(devops|sre|security team|compliance team)\b',
            r'\b(stakeholder|business owner|client|customer)\b'
        ]
        
        content_lower = content.lower()
        for pattern in stakeholder_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            stakeholders.update(matches)
        
        return list(stakeholders)

    def _extract_version(self, content: str) -> Optional[str]:
        """Extract document version"""
        version_patterns = [
            r'version[:\s]+([0-9]+\.[0-9]+(?:\.[0-9]+)?)',
            r'v([0-9]+\.[0-9]+(?:\.[0-9]+)?)',
            r'revision[:\s]+([0-9]+\.[0-9]+(?:\.[0-9]+)?)'
        ]
        
        for pattern in version_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None

    def _extract_author(self, content: str) -> Optional[str]:
        """Extract document author"""
        author_patterns = [
            r'author[:\s]+([A-Za-z\s]+)',
            r'written by[:\s]+([A-Za-z\s]+)',
            r'created by[:\s]+([A-Za-z\s]+)'
        ]
        
        for pattern in author_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None

    def _extract_review_date(self, content: str) -> Optional[str]:
        """Extract last reviewed date"""
        date_patterns = [
            r'last reviewed[:\s]+(\d{4}-\d{2}-\d{2})',
            r'reviewed on[:\s]+(\d{4}-\d{2}-\d{2})',
            r'updated[:\s]+(\d{4}-\d{2}-\d{2})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None

    def _extract_compliance_standards(self, content: str) -> List[str]:
        """Extract compliance standards mentioned"""
        standards = set()
        compliance_patterns = [
            r'\b(gdpr|soc2|sox|hipaa|pci-dss|iso27001|iso9001|nist|cis)\b',
            r'\b(fips|common criteria|eidas|ccpa|lgpd|pdpa)\b'
        ]
        
        content_lower = content.lower()
        for pattern in compliance_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            standards.update(matches)
        
        return list(standards)

    def get_document_priority(self, document_type: DocumentType) -> int:
        """Get priority score for document type (higher = more important for security analysis)"""
        priority_map = {
            DocumentType.PRD: 10,  # Highest priority - contains requirements
            DocumentType.DESIGN_DOC: 9,  # High priority - technical design
            DocumentType.ARCHITECTURE_DIAGRAM: 8,  # High priority - system architecture
            DocumentType.TECHNICAL_SPEC: 7,  # Medium-high priority - implementation details
            DocumentType.SECURITY_POLICY: 10,  # Highest priority - security requirements
            DocumentType.COMPLIANCE_DOC: 9,  # High priority - compliance requirements
            DocumentType.API_DOC: 6,  # Medium priority - API specifications
            DocumentType.UNKNOWN: 3  # Low priority - unknown document type
        }
        return priority_map.get(document_type, 3)

    def is_security_relevant(self, document_type: DocumentType, metadata: DocumentMetadata) -> bool:
        """Determine if document is relevant for security analysis"""
        # Direct security documents
        if document_type in [DocumentType.SECURITY_POLICY, DocumentType.COMPLIANCE_DOC]:
            return True
        
        # Documents with security controls or compliance standards
        if metadata.security_controls or metadata.compliance_standards:
            return True
        
        # PRDs and design docs with security-relevant content
        if document_type in [DocumentType.PRD, DocumentType.DESIGN_DOC, DocumentType.ARCHITECTURE_DIAGRAM]:
            security_indicators = ['auth', 'security', 'encryption', 'compliance', 'risk', 'threat']
            content_indicators = any(indicator in metadata.title.lower() for indicator in security_indicators)
            return content_indicators
        
        return False
