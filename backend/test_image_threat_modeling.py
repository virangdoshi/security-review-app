#!/usr/bin/env python3
"""
Test script to demonstrate enhanced threat modeling for architecture and network diagrams
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

# Add the project root to the path
sys.path.append('.')

# Load environment variables
load_dotenv()

from app.services.vector_service import VectorService
from app.services.threat_modeling_service import ThreatModelingService

async def test_image_threat_modeling():
    """Test the enhanced image threat modeling capabilities"""
    print("🔍 Testing Enhanced Image Threat Modeling")
    print("=" * 50)
    
    # Initialize vector service
    vector_service = VectorService()
    
    if not vector_service.enabled:
        print("❌ Vector service not enabled - cannot test image threat modeling")
        return
    
    # Test cases for different types of security-relevant images
    test_images = [
        {
            "filename": "network_architecture_diagram.png",
            "description": "Network architecture diagram"
        },
        {
            "filename": "authentication_flow_oauth.png", 
            "description": "OAuth authentication flow diagram"
        },
        {
            "filename": "firewall_configuration_dmz.png",
            "description": "Firewall and DMZ configuration"
        },
        {
            "filename": "microservice_api_gateway.png",
            "description": "Microservice architecture with API gateway"
        },
        {
            "filename": "database_schema_design.png",
            "description": "Database schema design"
        },
        {
            "filename": "dataflow_pipeline_etl.png",
            "description": "ETL data flow pipeline"
        },
        {
            "filename": "company_logo.png",
            "description": "Non-security relevant image"
        }
    ]
    
    print(f"📊 Testing {len(test_images)} image scenarios:")
    print()
    
    # Test each image
    for i, test_image in enumerate(test_images, 1):
        filename = test_image["filename"]
        description = test_image["description"]
        
        print(f"🖼️  Test {i}: {description}")
        print(f"   Filename: {filename}")
        
        # Test security relevance
        is_relevant = vector_service._is_security_relevant_image(filename)
        print(f"   Security Relevant: {'✅ YES' if is_relevant else '❌ NO'}")
        
        if is_relevant:
            # Test security issue identification
            security_issues = vector_service._identify_image_security_issues(filename)
            print(f"   Security Issues: {len(security_issues)} identified")
            
            for issue in security_issues:
                print(f"     - {issue}")
            
            # Test threat modeling recommendations
            threat_recommendations = vector_service.generate_image_threat_recommendations(
                filename, security_issues
            )
            
            risk_level = threat_recommendations.get("risk_level", "unknown")
            stride_threats = threat_recommendations.get("stride_threats", [])
            recommendations = threat_recommendations.get("security_recommendations", [])
            priority_actions = threat_recommendations.get("priority_actions", [])
            
            print(f"   Risk Level: {risk_level.upper()}")
            print(f"   STRIDE Threats: {len(stride_threats)} categories")
            
            for stride_threat in stride_threats:
                threat_type = stride_threat.get("type", "")
                threats = stride_threat.get("threats", [])
                print(f"     {threat_type}: {len(threats)} threats")
                for threat in threats[:2]:  # Show first 2 threats
                    print(f"       - {threat}")
            
            print(f"   Priority Actions: {len(priority_actions)}")
            for action in priority_actions:
                print(f"     - {action}")
            
            print(f"   Security Recommendations: {len(recommendations)}")
            for rec in recommendations[:3]:  # Show first 3 recommendations
                print(f"     - {rec}")
        
        print("   " + "-" * 60)
        print()
    
    # Test comprehensive image threat analysis
    print("🔬 Testing Comprehensive Image Threat Analysis")
    print("=" * 50)
    
    # Create mock image findings
    mock_image_findings = []
    for i, test_image in enumerate(test_images):
        filename = test_image["filename"]
        
        if vector_service._is_security_relevant_image(filename):
            security_issues = vector_service._identify_image_security_issues(filename)
            threat_modeling = vector_service.generate_image_threat_recommendations(
                filename, security_issues
            )
            
            mock_image_findings.append({
                "image_index": i,
                "filename": filename,
                "security_relevant": True,
                "potential_issues": security_issues,
                "threat_modeling": threat_modeling
            })
    
    # Test threat modeling service integration
    threat_service = ThreatModelingService(None)  # LLM service not needed for this test
    
    try:
        image_threat_analysis = await threat_service.analyze_image_threats(mock_image_findings)
        
        print(f"📈 Image Threat Analysis Results:")
        print(f"   Total Image Threats: {image_threat_analysis.get('total_image_threats', 0)}")
        print(f"   Security Relevant Images: {image_threat_analysis.get('security_relevant_images', 0)}")
        print(f"   High Risk Images: {image_threat_analysis.get('high_risk_images', 0)}")
        print(f"   Medium Risk Images: {image_threat_analysis.get('medium_risk_images', 0)}")
        print(f"   Low Risk Images: {image_threat_analysis.get('low_risk_images', 0)}")
        
        # Show sample threats
        image_threats = image_threat_analysis.get("image_threats", [])
        print(f"\n🎯 Sample Image-Based Threats:")
        for i, threat in enumerate(image_threats[:5]):  # Show first 5 threats
            print(f"   {i+1}. {threat.get('title', 'Unknown')}")
            print(f"      Category: {threat.get('category', 'Unknown')}")
            print(f"      Description: {threat.get('description', 'No description')}")
            print(f"      Mitigation: {threat.get('mitigation', 'No mitigation')}")
            print()
        
    except Exception as e:
        print(f"❌ Error in comprehensive threat analysis: {e}")
    
    print("✅ Image threat modeling test completed!")

if __name__ == "__main__":
    # Set required environment variables for testing
    os.environ['PINECONE_API_KEY'] = os.getenv('PINECONE_API_KEY', 'test_key')
    os.environ['OPENAI_API_KEY'] = os.getenv('OPENAI_API_KEY', 'test_key')
    
    asyncio.run(test_image_threat_modeling())
