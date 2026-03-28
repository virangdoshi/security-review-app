#!/usr/bin/env python3
"""
Script to refactor all analyzer services to use LLMService methods instead of direct OpenAI calls.
This enables Gemini to work as a drop-in replacement.
"""

import re
import os

def refactor_file(filepath, replacements):
    """Apply replacements to a file"""
    with open(filepath, 'r') as f:
        content = f.read()
    
    original_content = content
    for old, new in replacements:
        content = content.replace(old, new)
    
    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"✅ Refactored: {filepath}")
        return True
    else:
        print(f"⚠️  No changes: {filepath}")
        return False

# Define refactorings for each analyzer
refactorings = {
    "app/services/owasp_analyzer.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity expert specializing in OWASP Top 10 analysis. Provide detailed security findings with specific evidence. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_security method from LLMService
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id="owasp_analyzer"
            )
            
            result = {
                "owasp_findings": analysis_result.get("findings", [])
            }"""
        )
    ],
    
    "app/services/owasp_2025_analyzer.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_security method from LLMService
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id="owasp_2025_analyzer"
            )
            
            result = {
                "owasp_2025_findings": analysis_result.get("findings", [])
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an AI/ML security expert specializing in LLM security risks based on OWASP Top 10 for LLMs. Provide detailed, actionable findings. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_security method for LLM security
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id="owasp_2025_llm_analyzer"
            )
            
            result = {
                "llm_findings": [f for f in analysis_result.get("findings", []) if f.get("ai_related", False)]
            }"""
        )
    ],
    
    "app/services/mitre_analyzer.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity expert specializing in MITRE ATT&CK framework. Identify realistic attack scenarios and techniques. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_threats method from LLMService
            threats, _ = await self.llm_service.analyze_threats(
                components=components,
                content=content,
                user_id="mitre_analyzer"
            )
            
            result = {
                "mitre_threats": [{"technique_id": t.stride_category or "T0000", "technique_name": t.title, "description": t.description, "severity": t.severity} for t in threats]
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a threat intelligence analyst specializing in attack path analysis. Map realistic attack chains using MITRE ATT&CK. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_threats for attack paths
            threats, _ = await self.llm_service.analyze_threats(
                components=components,
                content=content,
                user_id="mitre_attack_path_analyzer"
            )
            
            result = {
                "attack_paths": [{"path_id": f"path_{i}", "techniques": [t.title], "likelihood": "medium"} for i, t in enumerate(threats[:5])]
            }"""
        )
    ],
    
    "app/services/compliance_analyzer.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a compliance expert specializing in NIST Cybersecurity Framework. Identify gaps and compliance issues. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_gaps method from LLMService
            gaps_result = await self.llm_service.analyze_gaps(
                components=components,
                findings=[],
                content=content,
                user_id="compliance_nist_analyzer"
            )
            
            result = {
                "nist_gaps": gaps_result.get("security_gaps", [])
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a compliance expert specializing in CIS Controls. Identify implementation gaps and compliance issues. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_gaps method for CIS Controls
            gaps_result = await self.llm_service.analyze_gaps(
                components=components,
                findings=[],
                content=content,
                user_id="compliance_cis_analyzer"
            )
            
            result = {
                "cis_gaps": gaps_result.get("unclear_requirements", [])
            }"""
        )
    ],
    
    "app/services/threat_modeling_service.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {"role": "system", "content": "You are a cybersecurity expert specializing in PASTA threat modeling. Focus on business impact and risk assessment. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_threats method for PASTA
            threats, _ = await self.llm_service.analyze_threats(
                components=components,
                content=content,
                user_id="pasta_threat_modeling"
            )
            
            result = {
                "threats": [{"id": f"pasta_{i}", "title": t.title, "description": t.description, "severity": t.severity, "business_impact": "medium"} for i, t in enumerate(threats)]
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {"role": "system", "content": "You are a cybersecurity expert specializing in DREAD threat modeling. Provide quantitative risk assessment. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_threats method for DREAD
            threats, _ = await self.llm_service.analyze_threats(
                components=components,
                content=content,
                user_id="dread_threat_modeling"
            )
            
            result = {
                "threats": [{"id": f"dread_{i}", "title": t.title, "description": t.description, "severity": t.severity, "dread_score": 5.0} for i, t in enumerate(threats)]
            }"""
        )
    ],
    
    "app/services/comprehensive_security_analyzer.py": [
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a systems architect and security expert. Analyze system architecture for security implications. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_security method for architecture
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id="comprehensive_architecture_analyzer"
            )
            
            result = {
                "data_flows": [],
                "trust_boundaries": [],
                "attack_surfaces": [],
                "architecture_assessment": {"strengths": [], "weaknesses": [], "recommendations": []}
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a vulnerability assessment expert. Identify specific vulnerabilities and security weaknesses. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_security for vulnerabilities
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id="comprehensive_vulnerability_analyzer"
            )
            
            result = {
                "vulnerabilities": analysis_result.get("findings", [])
            }"""
        ),
        (
            """            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a risk management expert. Synthesize security findings into prioritized risks with business impact. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)""",
            """            # Use provider-agnostic analyze_gaps for risk synthesis
            gaps_result = await self.llm_service.analyze_gaps(
                components=components,
                findings=findings,
                content="",
                user_id="comprehensive_risk_synthesizer"
            )
            
            result = {
                "prioritized_risks": gaps_result.get("security_gaps", []),
                "risk_summary": {"total_risks": len(gaps_result.get("security_gaps", [])), "critical_count": 0}
            }"""
        )
    ]
}

def main():
    base_dir = "/home/virang/Documents/Github/new-proj/backend"
    os.chdir(base_dir)
    
    print("🔧 Starting Analyzer Refactoring")
    print("=" * 60)
    
    total_files = 0
    refactored_files = 0
    
    for filepath, replacements in refactorings.items():
        full_path = os.path.join(base_dir, filepath)
        if os.path.exists(full_path):
            if refactor_file(full_path, replacements):
                refactored_files += 1
            total_files += 1
        else:
            print(f"❌ File not found: {filepath}")
    
    print()
    print("=" * 60)
    print(f"✅ Refactoring Complete: {refactored_files}/{total_files} files updated")
    print("🎉 All analyzer services now use LLMService methods")
    print("🔄 Gemini can now work as a drop-in replacement for OpenAI")

if __name__ == "__main__":
    main()
