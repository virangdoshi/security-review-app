"""
Threat Model Mapper - Maps security findings to multiple threat modeling frameworks
Supports: STRIDE, OWASP Top 10, CWE, MITRE ATT&CK
"""

import re
from typing import Dict, List


class ThreatModelMapper:
    """Maps threats and findings to multiple security frameworks"""
    
    # STRIDE to OWASP Top 10 2021 mappings
    STRIDE_TO_OWASP_2021 = {
        "Spoofing": ["A07:2021-Identification and Authentication Failures"],
        "Tampering": ["A08:2021-Software and Data Integrity Failures", "A04:2021-Insecure Design"],
        "Repudiation": ["A09:2021-Security Logging and Monitoring Failures"],
        "Information Disclosure": ["A01:2021-Broken Access Control", "A02:2021-Cryptographic Failures"],
        "Denial of Service": ["A04:2021-Insecure Design", "A05:2021-Security Misconfiguration"],
        "Elevation of Privilege": ["A01:2021-Broken Access Control", "A03:2021-Injection"]
    }
    
    # STRIDE to OWASP Top 10 2025 mappings (with updated emphasis)
    STRIDE_TO_OWASP_2025 = {
        "Spoofing": ["A07:2025-Identification and Authentication Failures (Updated)"],
        "Tampering": ["A08:2025-Software and Data Integrity Failures (Updated)", "A04:2025-Insecure Design (Updated)"],
        "Repudiation": ["A09:2025-Security Logging and Monitoring Failures (Updated)"],
        "Information Disclosure": ["A01:2025-Broken Access Control (Updated)", "A02:2025-Cryptographic Failures (Updated)"],
        "Denial of Service": ["A04:2025-Insecure Design (Updated)", "A05:2025-Security Misconfiguration (Updated)"],
        "Elevation of Privilege": ["A01:2025-Broken Access Control (Updated)", "A03:2025-Injection (Updated)"]
    }
    
    # Legacy mapping for backward compatibility
    STRIDE_TO_OWASP = STRIDE_TO_OWASP_2021
    
    # Common CWE mappings for security issues
    SECURITY_ISSUE_TO_CWE = {
        "authentication": ["CWE-287", "CWE-306", "CWE-798"],
        "authorization": ["CWE-285", "CWE-284", "CWE-862"],
        "injection": ["CWE-89", "CWE-79", "CWE-78", "CWE-94"],
        "xss": ["CWE-79", "CWE-80"],
        "sql injection": ["CWE-89"],
        "csrf": ["CWE-352"],
        "session": ["CWE-384", "CWE-613"],
        "encryption": ["CWE-327", "CWE-326", "CWE-311"],
        "password": ["CWE-521", "CWE-916", "CWE-798"],
        "access control": ["CWE-285", "CWE-284", "CWE-862"],
        "input validation": ["CWE-20", "CWE-129"],
        "buffer overflow": ["CWE-120", "CWE-119"],
        "path traversal": ["CWE-22"],
        "xxe": ["CWE-611"],
        "deserialization": ["CWE-502"],
        "logging": ["CWE-778", "CWE-532"],
        "rate limiting": ["CWE-770", "CWE-307"],
        "cors": ["CWE-942"],
        "redirect": ["CWE-601"],
        "file upload": ["CWE-434", "CWE-616"]
    }
    
    # MITRE ATT&CK technique mappings
    ATTACK_TO_MITRE = {
        "credential theft": ["T1110", "T1555", "T1552"],
        "privilege escalation": ["T1068", "T1548", "T1134"],
        "data exfiltration": ["T1041", "T1048", "T1567"],
        "lateral movement": ["T1021", "T1550", "T1563"],
        "persistence": ["T1053", "T1136", "T1098"],
        "defense evasion": ["T1070", "T1112", "T1027"],
        "discovery": ["T1083", "T1046", "T1087"],
        "execution": ["T1059", "T1203", "T1106"],
        "initial access": ["T1190", "T1133", "T1566"],
        "impact": ["T1485", "T1486", "T1491"]
    }
    
    @staticmethod
    def map_stride_to_owasp_2021(stride_category: str) -> List[str]:
        """Map STRIDE category to OWASP Top 10 2021"""
        return ThreatModelMapper.STRIDE_TO_OWASP_2021.get(stride_category, [])
    
    @staticmethod
    def map_stride_to_owasp_2025(stride_category: str) -> List[str]:
        """Map STRIDE category to OWASP Top 10 2025"""
        return ThreatModelMapper.STRIDE_TO_OWASP_2025.get(stride_category, [])
    
    @staticmethod
    def map_stride_to_owasp(stride_category: str) -> List[str]:
        """Map STRIDE category to OWASP Top 10 (legacy method)"""
        return ThreatModelMapper.STRIDE_TO_OWASP_2021.get(stride_category, [])
    
    @staticmethod
    def map_to_cwe(description: str, title: str = "") -> List[str]:
        """Map finding description to relevant CWE IDs"""
        text = (title + " " + description).lower()
        cwes = []
        
        for keyword, cwe_list in ThreatModelMapper.SECURITY_ISSUE_TO_CWE.items():
            if keyword in text:
                cwes.extend(cwe_list)
        
        # Remove duplicates while preserving order
        return list(dict.fromkeys(cwes))
    
    @staticmethod
    def map_to_mitre(description: str, title: str = "") -> List[str]:
        """Map finding description to MITRE ATT&CK techniques"""
        text = (title + " " + description).lower()
        techniques = []
        
        for keyword, technique_list in ThreatModelMapper.ATTACK_TO_MITRE.items():
            if keyword in text:
                techniques.extend(technique_list)
        
        # Remove duplicates while preserving order
        return list(dict.fromkeys(techniques))
    
    @staticmethod
    def enrich_threat(threat_dict: Dict) -> Dict:
        """Enrich threat with multiple framework mappings"""
        if threat_dict is None:
            return {}
            
        category = threat_dict.get("category", "")
        description = threat_dict.get("description", "")
        title = threat_dict.get("title", "")
        
        # Map to OWASP Top 10 2021 and 2025
        owasp_2021_categories = ThreatModelMapper.map_stride_to_owasp_2021(category)
        owasp_2025_categories = ThreatModelMapper.map_stride_to_owasp_2025(category)
        
        # Map to CWE
        cwe_ids = ThreatModelMapper.map_to_cwe(description, title)
        
        # Map to MITRE ATT&CK
        mitre_techniques = ThreatModelMapper.map_to_mitre(description, title)
        
        # Add mappings to threat
        threat_dict["stride_category"] = category
        if owasp_2021_categories:
            threat_dict["owasp_2021_category"] = owasp_2021_categories[0]  # Primary mapping
        if owasp_2025_categories:
            threat_dict["owasp_2025_category"] = owasp_2025_categories[0]  # Primary mapping
        
        # Add mapping differences if they exist
        if owasp_2021_categories and owasp_2025_categories:
            if owasp_2021_categories[0] != owasp_2025_categories[0]:
                threat_dict["owasp_mapping_differences"] = f"2021: {owasp_2021_categories[0]} vs 2025: {owasp_2025_categories[0]}"
        if cwe_ids:
            threat_dict["cwe_id"] = cwe_ids[0]  # Primary CWE
        if mitre_techniques:
            threat_dict["mitre_technique"] = mitre_techniques[0]  # Primary technique
        
        # Store all mappings in metadata
        if "metadata" not in threat_dict or threat_dict["metadata"] is None:
            threat_dict["metadata"] = {}
        
        threat_dict["metadata"]["all_owasp_2021_mappings"] = owasp_2021_categories
        threat_dict["metadata"]["all_owasp_2025_mappings"] = owasp_2025_categories
        threat_dict["metadata"]["all_cwe_mappings"] = cwe_ids
        threat_dict["metadata"]["all_mitre_mappings"] = mitre_techniques
        
        return threat_dict
    
    @staticmethod
    def enrich_finding(finding_dict: Dict) -> Dict:
        """Enrich finding with multiple framework mappings"""
        description = finding_dict.get("description", "")
        title = finding_dict.get("title", "")
        component = finding_dict.get("component", "")
        
        # Determine STRIDE categories
        stride_categories = []
        text = (title + " " + description).lower()
        
        if any(word in text for word in ["authentication", "identity", "impersonat", "spoof"]):
            stride_categories.append("Spoofing")
        if any(word in text for word in ["tamper", "modify", "alter", "integrity"]):
            stride_categories.append("Tampering")
        if any(word in text for word in ["log", "audit", "repudiat", "non-repudiation"]):
            stride_categories.append("Repudiation")
        if any(word in text for word in ["disclosure", "leak", "expose", "confidential", "pii", "sensitive"]):
            stride_categories.append("Information Disclosure")
        if any(word in text for word in ["denial", "dos", "ddos", "availability", "exhaust"]):
            stride_categories.append("Denial of Service")
        if any(word in text for word in ["privilege", "escalat", "elevat", "permission", "authorization"]):
            stride_categories.append("Elevation of Privilege")
        
        # Map to OWASP Top 10 2021 and 2025
        owasp_2021_categories = []
        owasp_2025_categories = []
        for stride in stride_categories:
            owasp_2021_categories.extend(ThreatModelMapper.map_stride_to_owasp_2021(stride))
            owasp_2025_categories.extend(ThreatModelMapper.map_stride_to_owasp_2025(stride))
        owasp_2021_categories = list(dict.fromkeys(owasp_2021_categories))  # Remove duplicates
        owasp_2025_categories = list(dict.fromkeys(owasp_2025_categories))  # Remove duplicates
        
        # Map to CWE
        cwe_ids = ThreatModelMapper.map_to_cwe(description, title)
        
        # Map to MITRE ATT&CK
        mitre_techniques = ThreatModelMapper.map_to_mitre(description, title)
        
        # Add mappings to finding
        finding_dict["stride_categories"] = stride_categories if stride_categories else None
        finding_dict["owasp_2021_categories"] = owasp_2021_categories if owasp_2021_categories else None
        finding_dict["owasp_2025_categories"] = owasp_2025_categories if owasp_2025_categories else None
        
        # Add mapping differences if they exist
        if owasp_2021_categories and owasp_2025_categories:
            differences = []
            for i, (cat_2021, cat_2025) in enumerate(zip(owasp_2021_categories, owasp_2025_categories)):
                if cat_2021 != cat_2025:
                    differences.append(f"2021: {cat_2021} vs 2025: {cat_2025}")
            if differences:
                finding_dict["owasp_mapping_differences"] = differences
        finding_dict["cwe_ids"] = cwe_ids if cwe_ids else None
        finding_dict["mitre_techniques"] = mitre_techniques if mitre_techniques else None
        
        return finding_dict
    
    @staticmethod
    def extract_features_from_content(content: str) -> List[str]:
        """Extract feature/requirement names from PRD or design doc"""
        features = []
        
        # Look for common feature patterns
        patterns = [
            r"(?:Feature|Requirement|User Story|Epic)[\s:]+([A-Z][A-Za-z0-9\s-]+?)(?:\n|$|\.)",
            r"(?:FR|NFR|US)[-\s]?\d+[\s:]+([A-Za-z0-9\s-]+?)(?:\n|$|\.)",
            r"##\s+([A-Z][A-Za-z0-9\s-]+?)(?:\n|$)",
            r"\*\*([A-Z][A-Za-z0-9\s-]+?)\*\*",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content)
            features.extend([m.strip() for m in matches if len(m.strip()) > 3])
        
        # Remove duplicates and limit
        features = list(dict.fromkeys(features))[:20]
        
        return features
    
    @staticmethod
    def map_component_to_features(component_name: str, component_desc: str, features: List[str]) -> List[str]:
        """Map a component to related features based on text similarity"""
        if not features:
            return []
        
        component_text = (component_name + " " + (component_desc or "")).lower()
        related = []
        
        for feature in features:
            feature_lower = feature.lower()
            # Simple keyword matching
            feature_words = set(feature_lower.split())
            component_words = set(component_text.split())
            
            # If there's word overlap, consider it related
            if feature_words & component_words:
                related.append(feature)
        
        return related[:5]  # Limit to 5 most relevant
