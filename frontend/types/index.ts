export interface Document {
  id: string
  filename?: string
  title?: string
  document_type: 'pdf' | 'markdown' | 'google_doc' | 'external_url' | 'indexed' | 'upload' | 'confluence' | 'notion' | 'document'
  content?: string
  file_path?: string
  uploaded_at?: string
  size_bytes?: number
  status?: string
  source_url?: string
  last_modified?: string
  metadata?: {
    source_url?: string
    source_type?: string
    tags?: string[]
    title?: string
    [key: string]: any
  }
  /** Present on upload/fetch responses when auto-analysis was scheduled */
  auto_analysis?: {
    started: boolean
    analysis_id?: string
    status?: string
    message?: string
    error?: string
  }
}

/** Row from GET /api/documents/indexed (documents list API) */
export interface IndexedDocumentRow {
  id: string
  filename: string
  document_type: string
  uploaded_at: string
  size_bytes: number
  status: string
  source_url: string
  pinecone_namespace?: string | null
}

export interface IndexedDocumentsListResponse {
  total: number
  skip: number
  limit: number
  documents: IndexedDocumentRow[]
}

export interface Component {
  name: string
  type: string
  description?: string
  trust_boundary?: string
}

export interface Threat {
  category: string
  description: string
  likelihood: string
  impact: string
  mitigation?: string
  component?: string
}

export interface DetailedRisk {
  risk_id: string
  category: string
  title: string
  description: string
  likelihood: 'very_low' | 'low' | 'medium' | 'high' | 'very_high'
  impact: 'very_low' | 'low' | 'medium' | 'high' | 'very_high'
  risk_score: number
  affected_components: string[]
  vulnerability_details: {
    weakness_type?: string
    cwe_id?: string
    cvss_score?: number
    attack_vector?: string
    complexity?: string
  }
  business_impact: {
    financial_risk?: string
    operational_risk?: string
    compliance_risk?: string
    reputational_risk?: string
  }
  remediation_plan: {
    immediate_actions: string[]
    short_term_actions: string[]
    long_term_actions: string[]
    estimated_effort: 'low' | 'medium' | 'high'
    estimated_cost: 'low' | 'medium' | 'high'
    priority: 'P0' | 'P1' | 'P2' | 'P3'
  }
  recommendations: {
    primary: string[]
    secondary: string[]
    best_practices: string[]
  }
  references: {
    internal_policies?: string[]
    external_standards?: string[]
    tools_and_resources?: string[]
    further_reading?: string[]
  }
}

export interface Finding {
  id: string;
  title: string;
  description: string;
  severity: string;
  priority: string;
  component?: string;
  source_type: string;
  citation_url?: string;
  citation_text?: string;
  recommendation?: string;
  affected_features?: string[];
  stride_categories?: string[];
  owasp_categories?: string[];
  cwe_ids?: string[];
  mitre_techniques?: string[];
  affected_components?: string[];
  unresolved_affected_components?: string[];
  low_confidence?: boolean;
  low_confidence_reasons?: string[];
  verifier_verdict?: string;
  verifier_reason?: string;
  metadata?: {
    risk_classification?: string;
    risk_justification?: string;
    file_path?: string;
    line_numbers?: string;
    asvs_category?: string;
    cwe_id?: string;
    mitre_attack_techniques?: string[];
    estimated_effort?: string;
    estimated_hours?: string;
    attack_vector?: {
      description?: string;
      steps?: string[];
      preconditions?: string[];
      complexity?: string;
      proof_of_concept?: string;
    };
    impact_analysis?: {
      confidentiality?: string;
      integrity?: string;
      availability?: string;
      scope?: string;
      data_sensitivity?: string;
      compliance_impact?: string;
      business_impact?: string;
    };
    recommendation_details?: {
      summary?: string;
      detailed_steps?: string[];
      fix_code?: string;
      configuration_changes?: string;
      testing_guidance?: string;
    };
    nist_functions?: Array<{
      function: string;
      description: string;
      subcategory?: string;
    }>;
    cis_controls?: Array<{
      control_id: string;
      title: string;
      implementation_status: 'implemented' | 'partial' | 'not_implemented';
    }>;
    business_context?: {
      business_unit?: string;
      data_classification?: 'public' | 'internal' | 'confidential' | 'restricted';
      regulatory_requirements?: string[];
    };
    technical_details?: {
      affected_systems?: string[];
      vulnerability_type?: string;
      exploit_maturity?: 'high' | 'medium' | 'low';
    };
    detailed_risk?: {
      risk_score: number;
      likelihood: string;
      impact: string;
      remediation_plan?: {
        priority: string;
      };
    };
  };
}

export interface GapAnalysis {
  missing_information: string[]
  unclear_requirements: string[]
  security_gaps: string[]
}

export interface Analysis {
  analysis_id: string
  document_id: string
  document_title: string
  timestamp: string
  components: Component[]
  threats: Threat[]
  findings: Finding[]
  detailed_risks: DetailedRisk[]
  gap_analysis: GapAnalysis
  summary: {
    executive_summary: string
    key_findings: string[]
    risk_overview: {
      critical_count: number
      high_count: number
      medium_count: number
      low_count: number
      overall_risk_level: 'low' | 'medium' | 'high' | 'critical'
    }
    compliance_status: {
      compliant_areas: string[]
      non_compliant_areas: string[]
      overall_status: 'compliant' | 'partial' | 'non_compliant'
    }
    document_summary?: {
      purpose: string
      scope: {
        in_scope: string[]
        out_of_scope: string[]
      }
      key_components: string[]
      existing_controls: string[]
      stakeholders: string[]
      key_findings: string[]
    }
  }
  confidence_score: number
  analysis_metadata: {
    analysis_version: string
    frameworks_used: string[]
    analysis_duration: number
    reviewer_confidence: string
  }
  raw_llm_output: string  // Raw LLM analysis output for debugging/transparency
  
  // Backend-specific fields from OptimizedSecurityAnalyzer
  architecture_analysis?: {
    data_flows: Array<{
      from: string
      to: string
      data_type: string
      security_level: string
      encryption_required: boolean
      authentication_required: boolean
    }>
    trust_boundaries: Array<{
      name: string
      components: string[]
      security_controls: string[]
      gaps: string[]
    }>
    attack_surfaces: Array<{
      name: string
      components: string[]
      exposure_level: string
      potential_threats: string[]
    }>
    architecture_assessment: {
      strengths: string[]
      weaknesses: string[]
      recommendations: string[]
    }
  }
  framework_analysis?: {
    owasp_findings: any[]
    llm_findings: any[]
    mitre_threats: any[]
    nist_gaps: any[]
    cis_gaps: any[]
    vulnerabilities: any[]
  }
  risk_summary?: {
    top_risks: Array<{
      rank: number
      title: string
      description: string
      risk_score: number
      business_impact: string
      affected_components: string[]
      remediation_priority: string
      estimated_effort: string
      quick_wins: string[]
      frameworks: string[]
    }>
    remediation_roadmap: {
      immediate: string[]
      short_term: string[]
      long_term: string[]
    }
    overall_risk_level: string
    risk_metrics: {
      average_risk_score: number
      critical_count: number
      high_count: number
      medium_count: number
      low_count: number
      total_risks: number
    }
    business_impact_summary: string
  }
  compliance_gaps?: Array<{
    id: string
    function?: string
    category?: string
    control_id?: string
    title: string
    description: string
    compliance_status: 'compliant' | 'partial' | 'non-compliant'
    recommendation: string
    implementation_effort?: 'low' | 'medium' | 'high'
    priority?: string
    estimated_cost?: 'low' | 'medium' | 'high'
    timeline?: string
    evidence?: string
  }>
  analysis_metrics?: {
    total_findings: number
    total_threats: number
    total_compliance_gaps: number
    critical_findings: number
    high_findings: number
    stages_completed: number
    duration_seconds: number
    llm_calls_used: number
    optimization_level: string
  }
  
  // Performance tracking fields (from backend)
  duration_seconds?: number
  processing_duration_seconds?: number
  setup_duration_seconds?: number
  started_at?: string
  completed_at?: string
}

export interface KnowledgeSource {
  id: string
  name: string
  type: string
  url?: string
  source_type: 'internal_mandatory' | 'external_recommended'
  last_updated: string
  status: string
}

export interface ChatMessage {
  id: string
  session_id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  analysis_context?: any
}

export interface Feedback {
  id: string
  finding_id: string
  session_id: string
  feedback_type: 'thumbs_up' | 'thumbs_down'
  comment?: string
  timestamp: string
}

export interface User {
  id: string
  email: string
  name: string
  role: string
  created_at: string
  last_login?: string
  is_superuser?: boolean
}

export interface AnalysisStatus {
  analysis_id: string
  status: string
  progress: number
  findings_count: number
  confidence_score: number
}

export interface UploadResponse {
  success: boolean
  document?: Document
  error?: string
}

export interface AnalysisRequest {
  document_id: string
  analysis_type?: string
  options?: Record<string, any>
}

export interface SearchResult {
  id: string
  score: number
  content: string
  source: string
  source_type: string
  title: string
  url?: string
  created_at: string
}
