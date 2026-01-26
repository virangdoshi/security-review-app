"""
Threat Model Data Classes

Updated to include missing fields for threat analysis
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class ThreatCategory(Enum):
    STRIDE = "stride"
    PASTA = "pasta"
    DREAD = "dread"
    TRIKE = "trike"
    VAST = "vast"
    OCTAVE = "octave"


class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Threat:
    id: str
    category: str
    title: str
    description: str
    component: Optional[str]
    likelihood: str
    impact: str
    mitigation: str
    attack_vector: Optional[str]
    affected_assets: List[str]
    model: Optional[str] = None  # Added for STRIDE compatibility
    business_impact: Optional[str] = None  # Added for PASTA compatibility
    dread_scores: Optional[Dict[str, int]] = None  # Added for DREAD compatibility
    risk_level: Optional[str] = None  # Added for DREAD compatibility
    created_at: datetime = datetime.utcnow()


@dataclass
class ThreatAnalysisResult:
    threats: List[Threat]
    model_used: str
    total_threats: int
    high_risk_threats: int
    medium_risk_threats: int
    low_risk_threats: int
    analysis_time: datetime
    confidence_score: Optional[float] = None
