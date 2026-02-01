"""
MITRE ATT&CK Framework Analysis Module

Implements threat analysis using MITRE ATT&CK framework
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.services.llm_service import LLMService

logger = get_logger(__name__)

class MitreAnalyzer:
    """Analyzes threats using MITRE ATT&CK framework"""
    
    MITRE_TACTICS = {
        "reconnaissance": {
            "description": "Adversary is trying to gather information",
            "techniques": ["Active Scanning", "Gather Victim Identity Information", "Search Open Websites/Domains"]
        },
        "resource_development": {
            "description": "Adversary is trying to establish resources",
            "techniques": ["Acquire Infrastructure", "Develop Capabilities", "Obtain Capabilities"]
        },
        "initial_access": {
            "description": "Adversary is trying to get into your network",
            "techniques": ["Phishing", "Exploit Public-Facing Application", "Supply Chain Compromise"]
        },
        "execution": {
            "description": "Adversary is trying to run malicious code",
            "techniques": ["Command and Scripting Interpreter", "Exploitation for Client Execution", "User Execution"]
        },
        "persistence": {
            "description": "Adversary is trying to maintain their foothold",
            "techniques": ["Account Manipulation", "Scheduled Task/Job", "Web Shell"]
        },
        "privilege_escalation": {
            "description": "Adversary is trying to gain higher-level permissions",
            "techniques": ["Abuse Elevation Control Mechanism", "Access Token Manipulation", "Exploitation for Privilege Escalation"]
        },
        "defense_evasion": {
            "description": "Adversary is trying to avoid being detected",
            "techniques": ["Masquerading", "Obfuscated Files or Information", "Deobfuscate/Decode Files or Information"]
        },
        "credential_access": {
            "description": "Adversary is trying to steal account names and passwords",
            "techniques": ["Brute Force", "Credential Dumping", "Input Capture"]
        },
        "discovery": {
            "description": "Adversary is trying to figure out your environment",
            "techniques": ["Account Discovery", "Application Window Discovery", "File and Directory Discovery"]
        },
        "lateral_movement": {
            "description": "Adversary is trying to move through your environment",
            "techniques": ["Exploitation of Remote Services", "Lateral Tool Transfer", "Remote Service Session Hijacking"]
        },
        "collection": {
            "description": "Adversary is trying to gather data of interest",
            "techniques": ["Automated Exfiltration", "Data from Local System", "Data Staged"]
        },
        "command_control": {
            "description": "Adversary is trying to communicate with compromised systems",
            "techniques": ["Application Layer Protocol", "Data Obfuscation", "Encrypted Channel"]
        },
        "exfiltration": {
            "description": "Adversary is trying to steal data",
            "techniques": ["Exfiltration Over Alternative Protocol", "Exfiltration Over C2 Channel", "Transfer Data to Cloud Account"]
        },
        "impact": {
            "description": "Adversary is trying to manipulate, interrupt, or destroy systems",
            "techniques": ["Data Destruction", "Data Encrypted for Impact", "Defacement"]
        }
    }
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    async def analyze_attack_vectors(
        self,
        components: List[Any],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive MITRE ATT&CK threat analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing threat analysis and attack paths
        """
        logger.info("Starting MITRE ATT&CK analysis", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        threat_analysis = []
        attack_paths = []
        
        # Analyze attack vectors for each tactic
        for tactic_key, tactic_info in self.MITRE_TACTICS.items():
            try:
                tactic_threats = await self._analyze_tactic(
                    tactic_key,
                    tactic_info,
                    components,
                    content
                )
                threat_analysis.extend(tactic_threats)
            except Exception as e:
                logger.error(f"Error analyzing MITRE tactic {tactic_key}: {e}")
        
        # Identify potential attack chains
        try:
            attack_paths = await self._identify_attack_chains(threat_analysis, components)
        except Exception as e:
            logger.error(f"Error identifying attack chains: {e}")
        
        logger.info("MITRE ATT&CK analysis completed", {
            'total_threats': len(threat_analysis),
            'attack_paths': len(attack_paths),
            'tactics_analyzed': len(self.MITRE_TACTICS)
        })
        
        return {
            "threats": threat_analysis,
            "attack_paths": attack_paths,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "total_threats": len(threat_analysis),
            "critical_threats": len([t for t in threat_analysis if t.get('severity') == 'critical']),
            "attack_chain_count": len(attack_paths),
            "tactics_covered": len([t for t in threat_analysis if t.get('tactic')])
        }
    
    async def _analyze_tactic(
        self,
        tactic_key: str,
        tactic_info: Dict[str, Any],
        components: List[Any],
        content: str
    ) -> List[Dict[str, Any]]:
        """Analyze a specific MITRE ATT&CK tactic"""
        
        prompt = f"""
        Perform threat analysis for MITRE ATT&CK tactic: {tactic_key.replace('_', ' ').title()}
        
        Tactic Description: {tactic_info['description']}
        
        Relevant Techniques:
        {chr(10).join([f"- {tech}" for tech in tactic_info['techniques'][:5]])}
        
        System Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)} ({c.type if hasattr(c, 'type') else 'unknown'})" for c in components])}
        
        Document Context:
        {content[:4000]}
        
        Analyze how an adversary could use this tactic against the described system. Consider:
        1. Which components are vulnerable to this tactic
        2. What attack techniques could be employed
        3. Detection capabilities and gaps
        4. Business impact of successful exploitation
        
        Return a JSON object with this structure:
        {{
            "tactic": "{tactic_key}",
            "tactic_title": "{tactic_key.replace('_', ' ').title()}",
            "threats": [
                {{
                    "id": "unique_threat_id",
                    "technique": "MITRE technique name",
                    "description": "How this technique could be used",
                    "affected_components": ["component1", "component2"],
                    "likelihood": "low|medium|high|critical",
                    "impact": "low|medium|high|critical",
                    "severity": "low|medium|high|critical",
                    "detection_difficulty": "easy|moderate|hard",
                    "mitigation": "How to prevent this attack",
                    "detection": "How to detect this attack"
                }}
            ],
            "overall_risk": "low|medium|high|critical"
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity threat analyst specializing in MITRE ATT&CK framework. Provide detailed threat analysis with specific attack techniques and mitigations. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            threats = []
            
            for threat_data in result.get("threats", []):
                threat = {
                    "id": threat_data.get("id", f"mitre-{tactic_key}-{len(threats)}"),
                    "tactic": tactic_key,
                    "technique": threat_data.get("technique", ""),
                    "description": threat_data.get("description", ""),
                    "affected_components": threat_data.get("affected_components", []),
                    "likelihood": threat_data.get("likelihood", "medium"),
                    "impact": threat_data.get("impact", "medium"),
                    "severity": threat_data.get("severity", "medium"),
                    "detection_difficulty": threat_data.get("detection_difficulty", "moderate"),
                    "mitigation": threat_data.get("mitigation", ""),
                    "detection": threat_data.get("detection", ""),
                    "framework": "mitre_attack"
                }
                threats.append(threat)
            
            logger.info(f"MITRE {tactic_key} analysis found {len(threats)} threats")
            return threats
            
        except Exception as e:
            logger.error(f"Error analyzing MITRE tactic {tactic_key}: {e}")
            return []
    
    async def _identify_attack_chains(
        self,
        threats: List[Dict[str, Any]],
        components: List[Any]
    ) -> List[Dict[str, Any]]:
        """Identify potential attack chains combining multiple tactics"""
        
        if not threats:
            return []
        
        prompt = f"""
        Analyze the following threats and identify potential attack chains (sequences of techniques an adversary might use):
        
        Threats:
        {json.dumps(threats[:10], indent=2)}
        
        Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)}" for c in components])}
        
        Identify realistic attack chains where an adversary could chain multiple techniques together.
        
        Return a JSON object with this structure:
        {{
            "attack_chains": [
                {{
                    "id": "chain_id",
                    "name": "Attack chain name",
                    "description": "Description of the attack chain",
                    "tactics_involved": ["tactic1", "tactic2"],
                    "techniques": ["technique1", "technique2"],
                    "steps": ["Step 1", "Step 2", "Step 3"],
                    "likelihood": "low|medium|high",
                    "impact": "low|medium|high|critical",
                    "detection_gaps": ["Gap 1", "Gap 2"],
                    "mitigation_strategy": "Overall strategy to prevent this chain"
                }}
            ]
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a threat modeling expert. Identify realistic attack chains and sequences. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            return result.get("attack_chains", [])
            
        except Exception as e:
            logger.error(f"Error identifying attack chains: {e}")
            return []
