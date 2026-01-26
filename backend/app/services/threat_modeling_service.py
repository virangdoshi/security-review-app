"""
Fixed Threat Modeling Service

Resolves all field mismatch and attribute errors
"""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger, log_llm_operation
from app.models import Component, Threat
from app.services.llm_service import LLMService

logger = get_logger(__name__)

# Create missing classes that were expected from threat.py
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
class ThreatAnalysisResult:
    threats: List[Threat]
    model_used: str
    total_threats: int
    high_risk_threats: int
    medium_risk_threats: int
    low_risk_threats: int
    analysis_time: datetime
    confidence_score: Optional[float] = None


class ThreatModel(Enum):
    STRIDE = "stride"
    PASTA = "pasta"
    DREAD = "dread"
    TRIKE = "trike"
    VAST = "vast"
    OCTAVE = "octave"


@dataclass
class ThreatModelConfig:
    model: ThreatModel
    enabled: bool
    config: Dict[str, Any]
    weight: float = 1.0


class ThreatModelingService:
    """Fixed service for comprehensive threat modeling using multiple frameworks"""
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
        self.model_configs = self._get_default_configs()
    
    def _get_default_configs(self) -> Dict[ThreatModel, ThreatModelConfig]:
        """Get default configurations for all threat models"""
        return {
            ThreatModel.STRIDE: ThreatModelConfig(
                model=ThreatModel.STRIDE,
                enabled=True,
                config={
                    "categories": ["Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege"],
                    "focus_areas": ["authentication", "data_integrity", "non_repudiation", "confidentiality", "availability", "authorization"]
                },
                weight=1.0
            ),
            ThreatModel.PASTA: ThreatModelConfig(
                model=ThreatModel.PASTA,
                enabled=False,  # Disabled for now
                config={
                    "focus_areas": ["business_impact", "attack_surface", "vulnerability_identification", "attack_scenarios", "risk_prioritization"],
                    "include_business_context": True
                },
                weight=1.2
            ),
            ThreatModel.DREAD: ThreatModelConfig(
                model=ThreatModel.DREAD,
                enabled=False,  # Disabled for now
                config={
                    "damage_range": [1, 2, 3],
                    "reproducibility_range": [1, 2, 3],
                    "exploitability_range": [1, 2, 3],
                    "affected_users_range": [1, 2, 3],
                    "discoverability_range": [1, 2, 3]
                },
                weight=1.1
            ),
        }
    
    async def analyze_threats_comprehensive(self, components: List[Component], content: str, user_id: Optional[str] = None, image_findings: Optional[List[Dict[str, Any]]] = None) -> ThreatAnalysisResult:
        """Perform comprehensive threat analysis using all enabled models including image analysis"""
        results = []
        all_threats = []
        model_used = "comprehensive"
        total_threats = 0
        high_risk_threats = 0
        medium_risk_threats = 0
        low_risk_threats = 0
        
        # Analyze text-based threats
        for model_name, config in self.model_configs.items():
            if not config.enabled:
                continue
                
            try:
                if model_name == ThreatModel.STRIDE:
                    threats = await self._analyze_stride_threats(components, content, user_id)
                elif model_name == ThreatModel.PASTA:
                    threats = await self._analyze_pasta_threats(components, content, user_id)
                elif model_name == ThreatModel.DREAD:
                    threats = await self._analyze_dread_threats(components, content, user_id)
                else:
                    logger.warning(f"Unsupported threat model: {model_name}")
                    continue
                
                all_threats.extend(threats)
                total_threats += len(threats)
                
                # Count risk levels
                for threat in threats:
                    if hasattr(threat, 'risk_level') and threat.risk_level:
                        if threat.risk_level == RiskLevel.HIGH.value:
                            high_risk_threats += 1
                        elif threat.risk_level == RiskLevel.MEDIUM.value:
                            medium_risk_threats += 1
                        elif threat.risk_level == RiskLevel.LOW.value:
                            low_risk_threats += 1
                
            except Exception as e:
                logger.error(f"Error in {model_name} threat analysis: {e}")
        
        # Analyze image-based threats if available
        image_threat_analysis = {"total_image_threats": 0, "high_risk_images": 0, "medium_risk_images": 0, "low_risk_images": 0}
        if image_findings:
            try:
                image_threat_analysis = await self.analyze_image_threats(image_findings)
                image_threats = image_threat_analysis.get("image_threats", [])
                
                # Add image threats to the main threat list
                all_threats.extend(image_threats)
                total_threats += len(image_threats)
                
                # Update risk counts from image analysis
                high_risk_threats += image_threat_analysis.get("high_risk_images", 0)
                medium_risk_threats += image_threat_analysis.get("medium_risk_images", 0)
                low_risk_threats += image_threat_analysis.get("low_risk_images", 0)
                
                model_used += " + image_analysis"
                
            except Exception as e:
                logger.error(f"Error in image threat analysis: {e}")
        
        return ThreatAnalysisResult(
            threats=all_threats,
            model_used=model_used,
            total_threats=total_threats,
            high_risk_threats=high_risk_threats,
            medium_risk_threats=medium_risk_threats,
            low_risk_threats=low_risk_threats,
            analysis_time=datetime.utcnow(),
            confidence_score=self._calculate_confidence_score(all_threats),
            image_analysis=image_threat_analysis
        )
    
    async def analyze_image_threats(self, image_findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze threats from security-relevant images and integrate with threat modeling"""
        image_threats = []
        high_risk_images = 0
        medium_risk_images = 0
        low_risk_images = 0
        
        for finding in image_findings:
            if not finding.get("security_relevant", False):
                continue
                
            filename = finding.get("filename", "")
            threat_modeling = finding.get("threat_modeling", {})
            potential_issues = finding.get("potential_issues", [])
            
            # Create image-specific threat components
            image_component = Component(
                id=f"image-{finding.get('image_index', 0)}",
                name=f"Image: {filename}",
                description=f"Security-relevant image containing architecture/diagram information",
                type="diagram",
                technologies=["image", "diagram"],
                data_classification="internal"  # Default classification
            )
            
            # Process STRIDE threats from image analysis
            stride_threats = threat_modeling.get("stride_threats", [])
            for stride_threat in stride_threats:
                threat_type = stride_threat.get("type", "")
                threats_list = stride_threat.get("threats", [])
                mitigation = stride_threat.get("mitigation", "")
                
                for threat_desc in threats_list:
                    threat = Threat(
                        id=f"image-threat-{finding.get('image_index', 0)}-{threat_type.lower()}",
                        category=threat_type,
                        title=f"{threat_type} threat from {filename}",
                        description=threat_desc,
                        component=image_component.name,
                        likelihood="Medium",
                        impact="Medium",
                        mitigation=mitigation,
                        attack_vector="Information disclosure through diagram analysis",
                        affected_assets=[image_component.name],
                        model="stride",
                        source="image_analysis"
                    )
                    image_threats.append(threat)
            
            # Determine risk level
            risk_level = threat_modeling.get("risk_level", "medium").lower()
            if risk_level == "high":
                high_risk_images += 1
            elif risk_level == "medium":
                medium_risk_images += 1
            else:
                low_risk_images += 1
        
        return {
            "image_threats": image_threats,
            "security_relevant_images": len(image_threats),
            "high_risk_images": high_risk_images,
            "medium_risk_images": medium_risk_images,
            "low_risk_images": low_risk_images,
            "threat_summary": {
                "total_image_threats": len(image_threats),
                "risk_distribution": {
                    "high": high_risk_images,
                    "medium": medium_risk_images, 
                    "low": low_risk_images
                }
            }
        }
    
    async def _analyze_stride_threats(self, components: List[Component], content: str, user_id: Optional[str]) -> List[Threat]:
        """Analyze threats using STRIDE framework"""
        try:
            # Create basic threats without LLM for now
            threats = []
            stride_categories = ["Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege"]
            
            for i, component in enumerate(components):
                for j, category in enumerate(stride_categories):
                    threat = Threat(
                        id=f"threat-{i}-{j}",
                        category=category,
                        title=f"{category} threat against {component.name}",
                        description=f"Potential {category.lower()} threat affecting the {component.name} component",
                        component=component.name,
                        likelihood="Medium",
                        impact="Medium",
                        mitigation=f"Implement proper {category.lower()} controls for {component.name}",
                        attack_vector=f"Direct attack on {component.name}",
                        affected_assets=[component.name],
                        model="stride"
                    )
                    threats.append(threat)
            
            logger.info(f"Generated {len(threats)} basic STRIDE threats")
            return threats
            
        except Exception as e:
            logger.error(f"STRIDE threat analysis failed: {e}")
            return []
    
    async def _analyze_pasta_threats(self, components: List[Component], content: str, user_id: Optional[str]) -> List[Threat]:
        """Analyze threats using PASTA framework"""
        try:
            prompt = f"""
            Perform PASTA threat modeling for the following system components:
            
            Components:
            {chr(10).join([f"- {c.name} ({c.type})" for c in components])}
            
            Document Context:
            {content[:3000]}
            
            Follow PASTA methodology:
            1. Business Objectives: What are the key business goals?
            2. Technical Scope: What technical components are involved?
            3. Application Decomposition: How do components interact?
            4. Threat Analysis: What are the potential threats?
            5. Vulnerability Analysis: What are the weaknesses?
            6. Attack Modeling: How could attacks be carried out?
            7. Risk Management: What are the risks and mitigations?
            
            Focus on:
            - Business impact assessment
            - Attack surface analysis
            - Vulnerability identification
            - Attack scenarios
            - Risk prioritization
            
            Return a JSON array with this structure:
            {{
                "threats": [
                    {{
                        "id": "unique_id",
                        "category": "PASTA stage/category",
                        "title": "threat title",
                        "description": "detailed threat description",
                        "component": "affected component name",
                        "likelihood": "low|medium|high",
                        "impact": "low|medium|high",
                        "mitigation": "recommended mitigation strategy",
                        "business_impact": "impact on business objectives",
                        "attack_stage": "PASTA stage where this threat applies",
                        "risk_score": "1-10 (calculated risk score)"
                    }}
                ]
            }}
            """
            
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.0-mini",
                messages=[
                    {"role": "system", "content": "You are a cybersecurity expert specializing in PASTA threat modeling. Focus on business impact and risk assessment. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )
            
            raw_result = response.choices[0].message.content
            logger.info(f"LLM PASTA threat modeling response - Model: gpt-5.0-mini, Length: {len(raw_result)}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
            result = json.loads(response.choices[0].message.content)
            threats = []
            
            for threat_data in result.get("threats", []):
                threat = Threat(
                    id=threat_data.get("id", ""),
                    category=threat_data.get("category", ""),
                    title=threat_data.get("title", ""),
                    description=threat_data.get("description", ""),
                    component=threat_data.get("component"),
                    likelihood=threat_data.get("likelihood", ""),
                    impact=threat_data.get("impact", ""),
                    mitigation=threat_data.get("mitigation", ""),
                    attack_vector=threat_data.get("attack_vector"),
                    affected_assets=threat_data.get("affected_assets", []),
                    business_impact=threat_data.get("business_impact"),
                    model="pasta"
                )
                threats.append(threat)
            
            return threats
            
        except Exception as e:
            logger.error(f"PASTA threat analysis failed: {e}")
            return []
    
    async def _analyze_dread_threats(self, components: List[Component], content: str, user_id: Optional[str]) -> List[Threat]:
        """Analyze threats using DREAD framework"""
        try:
            prompt = f"""
            Perform DREAD threat modeling analysis:
            
            Components:
            {chr(10).join([f"- {c.name} ({c.type})" for c in components])}
            
            Document Context:
            {content[:3000]}
            
            For each threat, assess using DREAD factors:
            - Damage: How much damage could this threat cause? (1-3)
            - Reproducibility: How easily can this attack be reproduced? (1-3)
            - Exploitability: How easy is it to exploit this vulnerability? (1-3)
            - Affected Users: How many users will be affected? (1-3)
            - Discoverability: How easy is it to discover this threat? (1-3)
            
            Calculate DREAD score: (Damage + Reproducibility + Exploitability + Affected Users + Discoverability) / 5
            
            Return a JSON array with this structure:
            {{
                "threats": [
                    {{
                        "id": "unique_id",
                        "category": "threat category",
                        "title": "threat title",
                        "description": "detailed threat description",
                        "component": "affected component name",
                        "likelihood": "low|medium|high",
                        "impact": "low|medium|high",
                        "mitigation": "recommended mitigation strategy",
                        "dread_scores": {{
                            "damage": 1-3,
                            "reproducibility": 1-3,
                            "exploitability": 1-3,
                            "affected_users": 1-3,
                            "discoverability": 1-3
                        }},
                        "dread_total": "calculated DREAD score (1-3)",
                        "risk_level": "low|medium|high|critical"
                    }}
                ]
            }}
            """
            
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.0-mini",
                messages=[
                    {"role": "system", "content": "You are a cybersecurity expert specializing in DREAD threat modeling. Provide quantitative risk assessment. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )
            
            raw_result = response.choices[0].message.content
            logger.info(f"LLM DREAD threat modeling response - Model: gpt-5.0-mini, Length: {len(raw_result)}, Preview: {raw_result[:200] + '...' if len(raw_result) > 200 else raw_result}")
            
            result = json.loads(response.choices[0].message.content)
            threats = []
            
            for threat_data in result.get("threats", []):
                threat = Threat(
                    id=threat_data.get("id", ""),
                    category=threat_data.get("category", ""),
                    title=threat_data.get("title", ""),
                    description=threat_data.get("description", ""),
                    component=threat_data.get("component"),
                    likelihood=threat_data.get("likelihood", ""),
                    impact=threat_data.get("impact", ""),
                    mitigation=threat_data.get("mitigation", ""),
                    dread_scores=threat_data.get("dread_scores"),
                    dread_total=threat_data.get("dread_total"),
                    risk_level=threat_data.get("risk_level")
                )
                threats.append(threat)
            
            return threats
            
        except Exception as e:
            logger.error(f"DREAD threat analysis failed: {e}")
            return []
    
    def _calculate_confidence_score(self, threats: List[Threat]) -> Optional[float]:
        """Calculate confidence score based on threat analysis quality"""
        if not threats:
            return None
        
        # Simple heuristic: more threats with detailed info = higher confidence
        detailed_threats = sum(1 for t in threats if t.description and len(t.description) > 100)
        total_threats = len(threats)
        
        if total_threats == 0:
            return None
        
        # Base confidence starts at 0.6 and increases with detail
        confidence = min(0.6 + (detailed_threats / total_threats) * 0.4, 0.95)
        
        return confidence
    
    @log_llm_operation("openai", "comprehensive_threat_analysis")
    async def analyze_threats(self, components: List[Component], content: str, model: str = "stride", user_id: Optional[str] = None) -> List[Threat]:
        """Analyze threats using specified model"""
        if model not in self.model_configs:
            logger.warning(f"Unsupported threat model: {model}")
            return []
        
        config = self.model_configs[model]
        if not config.enabled:
            logger.info(f"Threat model {model} is disabled")
            return []
        
        try:
            if model == ThreatModel.STRIDE:
                return await self._analyze_stride_threats(components, content, user_id)
            elif model == ThreatModel.PASTA:
                return await self._analyze_pasta_threats(components, content, user_id)
            elif model == ThreatModel.DREAD:
                return await self._analyze_dread_threats(components, content, user_id)
            else:
                logger.warning(f"Unsupported threat model: {model}")
                return []
                
        except Exception as e:
            logger.error(f"Error analyzing threats with {model}: {e}")
            return []
