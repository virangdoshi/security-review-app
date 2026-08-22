from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class DocumentType(str, Enum):
    PDF = "pdf"
    MARKDOWN = "markdown"
    GOOGLE_DOC = "google_doc"
    EXTERNAL_URL = "external_url"
    TEXT = "text"
    CONFLUENCE = "confluence"
    NOTION = "notion"
    DOCUMENT = "document"

class Priority(str, Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"

class SourceType(str, Enum):
    INTERNAL_MANDATORY = "internal_mandatory"
    EXTERNAL_RECOMMENDED = "external_recommended"
    EXTERNAL_STANDARD = "external_standard"
    BEST_PRACTICE = "best_practice"

class AnalysisRequest(BaseModel):
    document_id: str
    analysis_type: str = "security_review"
    options: Optional[Dict[str, Any]] = {}

class Component(BaseModel):
    id: Optional[str] = None
    name: str
    type: str  # database, queue, api, etc.
    description: Optional[str] = None
    trust_boundary: Optional[str] = None
    related_features: Optional[List[str]] = None  # Features from PRD/design doc
    technologies: Optional[List[str]] = None  # Tech stack used
    data_classification: Optional[str] = None  # PII, confidential, public, etc.

class Threat(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = None
    category: str  # STRIDE category
    description: str
    component: Optional[str] = None
    likelihood: str
    impact: str
    mitigation: Optional[str] = None
    attack_vector: Optional[str] = None
    affected_assets: Optional[List[str]] = None
    model: Optional[str] = None  # STRIDE, OWASP, MITRE ATT&CK, etc.
    business_impact: Optional[str] = None
    attack_stage: Optional[str] = None
    risk_score: Optional[float] = None
    dread_scores: Optional[Dict[str, int]] = None
    risk_level: Optional[str] = None
    # Multiple threat model mappings
    stride_category: Optional[str] = None
    owasp_2021_category: Optional[str] = None  # OWASP Top 10 2021
    owasp_2025_category: Optional[str] = None  # OWASP Top 10 2025
    owasp_mapping_differences: Optional[str] = None  # Differences between versions
    cwe_id: Optional[str] = None  # Common Weakness Enumeration
    mitre_technique: Optional[str] = None  # MITRE ATT&CK technique
    affected_features: Optional[List[str]] = None  # Features from PRD impacted
    metadata: Optional[Dict[str, Any]] = None

class EvidenceCitation(BaseModel):
    """Verbatim quote from the design document that supports a finding.

    Populated by the LLM (``quote`` required) and enriched by the review
    pipeline with chunk/doc anchors when possible.
    """

    quote: str
    chunk_id: Optional[str] = None
    doc_id: Optional[str] = None
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    source: Optional[str] = None  # e.g. "llm", "fast_check", "verifier"


class SeverityFactors(BaseModel):
    """Factors elicited from the LLM; scored deterministically in Python.

    See :mod:`app.services.review.severity_scoring` for the formula.
    """

    likelihood: int
    impact: int
    exposure: int
    data_sensitivity: int
    rationale: Optional[str] = None


class Finding(BaseModel):
    id: str
    title: str
    description: str
    severity: str  # low, medium, high, critical
    priority: str  # P0, P1, P2, P3
    component: Optional[str] = None
    source_type: str  # internal_mandatory, external_recommended
    citation_url: Optional[str] = None
    citation_text: Optional[str] = None
    recommendation: Optional[str] = None
    recommendation_raw: Optional[str] = None  # original LLM text pre-catalog
    # Developer-friendly context
    affected_features: Optional[List[str]] = None  # Features from PRD/design doc
    code_locations: Optional[List[str]] = None  # Potential code areas affected
    affected_components: Optional[List[str]] = None  # Validated component ids
    unresolved_affected_components: Optional[List[str]] = None
    # Evidence + severity (populated by the review pipeline)
    evidence_citations: Optional[List[EvidenceCitation]] = None
    severity_factors: Optional[SeverityFactors] = None
    risk_score: Optional[float] = None  # 0..10 from severity_scoring
    # Dedup + taxonomy
    canonical_issue_key: Optional[str] = None
    weakness_family: Optional[str] = None
    source_frameworks: Optional[List[str]] = None
    framework_refs: Optional[List[str]] = None
    merged_finding_ids: Optional[List[str]] = None
    # Mitigation catalog
    mitigation_id: Optional[str] = None
    mitigation_title: Optional[str] = None
    mitigation_refs: Optional[List[str]] = None
    mitigation_catalog_version: Optional[str] = None
    # Verifier output
    verifier_verdict: Optional[str] = None  # supports | contradicts | insufficient | skipped
    verifier_reason: Optional[str] = None
    verifier_version: Optional[str] = None
    low_confidence: Optional[bool] = None
    low_confidence_reasons: Optional[List[str]] = None
    # Reproducibility
    prompt_version: Optional[str] = None
    # Multiple threat model mappings
    stride_categories: Optional[List[str]] = None
    owasp_2021_categories: Optional[List[str]] = None  # OWASP Top 10 2021 mappings
    owasp_2025_categories: Optional[List[str]] = None  # OWASP Top 10 2025 mappings
    owasp_mapping_differences: Optional[List[str]] = None  # Differences between versions
    cwe_ids: Optional[List[str]] = None  # CWE IDs
    mitre_techniques: Optional[List[str]] = None  # MITRE ATT&CK
    metadata: Optional[Dict[str, Any]] = None

    # Property for frontend compatibility - combines OWASP categories
    @property
    def owasp_categories(self) -> Optional[List[str]]:
        """Combine OWASP 2021 and 2025 categories for frontend compatibility"""
        categories = []
        if self.owasp_2021_categories:
            categories.extend(self.owasp_2021_categories)
        if self.owasp_2025_categories:
            categories.extend(self.owasp_2025_categories)
        # Remove duplicates while preserving order
        seen = set()
        result = []
        for cat in categories:
            if cat not in seen:
                seen.add(cat)
                result.append(cat)
        return result if result else None

    # For Pydantic serialization compatibility
    def dict(self, **kwargs) -> Dict[str, Any]:
        """Override dict to include owasp_categories property"""
        data = super().dict(**kwargs)
        data['owasp_categories'] = self.owasp_categories
        return data

    # For Pydantic v2 serialization compatibility
    def model_dump(self, **kwargs) -> Dict[str, Any]:
        """Override model_dump to include owasp_categories property"""
        data = super().model_dump(**kwargs)
        data['owasp_categories'] = self.owasp_categories
        return data

class GapAnalysis(BaseModel):
    missing_information: List[str]
    unclear_requirements: List[str]
    security_gaps: List[str]

class DetailedRisk(BaseModel):
    risk_id: str
    category: str
    title: str
    description: str
    likelihood: str  # very_low, low, medium, high, very_high
    impact: str  # very_low, low, medium, high, very_high
    risk_score: float
    affected_components: List[str]
    vulnerability_details: Optional[Dict[str, Any]] = None
    business_impact: Optional[Dict[str, str]] = None
    remediation_plan: Optional[Dict[str, Any]] = None
    recommendations: Optional[Dict[str, List[str]]] = None
    references: Optional[Dict[str, List[str]]] = None

class AnalysisResponse(BaseModel):
    analysis_id: str
    document_id: str
    document_title: str
    timestamp: datetime
    status: Optional[str] = None  # pending, processing, completed, failed
    components: List[Component]
    threats: List[Threat]
    findings: List[Finding]
    detailed_risks: Optional[List[DetailedRisk]] = []
    gap_analysis: GapAnalysis
    summary: Dict[str, Any]  # Changed from str to Dict to support structured summary
    confidence_score: float
    analysis_metadata: Optional[Dict[str, Any]] = None
    raw_llm_output: str  # Raw LLM analysis output for debugging/transparency
    
    # Performance tracking fields (for frontend compatibility)
    duration_seconds: Optional[float] = None
    processing_duration_seconds: Optional[float] = None
    setup_duration_seconds: Optional[float] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

class DocumentResponse(BaseModel):
    id: str
    filename: str
    document_type: str
    uploaded_at: datetime
    size_bytes: int
    status: str
    source_url: str
    pinecone_namespace: Optional[str] = None


class IndexedDocumentsListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    documents: List[DocumentResponse]

class Document(BaseModel):
    id: str
    filename: str
    document_type: DocumentType
    content: Optional[str] = None
    file_path: Optional[str] = None
    uploaded_at: datetime
    size_bytes: int
    status: str = "uploaded"
    source_url: Optional[str] = None  # KB link (Confluence, Notion, etc.)
    metadata: Optional[Dict[str, Any]] = None  # Additional metadata for frontend compatibility

class KnowledgeSource(BaseModel):
    id: str
    name: str
    type: str  # confluence, git, owasp_asvs
    url: Optional[str] = None
    source_type: SourceType
    last_updated: datetime
    status: str = "active"

class ChatMessage(BaseModel):
    id: str
    session_id: str
    role: str  # user, assistant
    content: str
    timestamp: datetime
    analysis_context: Optional[Dict[str, Any]] = None

class Feedback(BaseModel):
    id: str
    finding_id: str
    session_id: str
    feedback_type: str  # thumbs_up, thumbs_down
    comment: Optional[str] = None
    timestamp: datetime

class User(BaseModel):
    id: str
    email: str
    name: str
    role: str
    created_at: datetime
    last_login: Optional[datetime] = None
    is_superuser: bool = False

class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
