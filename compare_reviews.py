#!/usr/bin/env python3

import os
import json
from datetime import datetime

import pymysql

# Database connection parameters (MySQL via Cloud SQL proxy)
DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_NAME = "security_review"
DB_USER = os.environ.get("DB_USER", "user")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "password")

# Review IDs to compare
NEW_REVIEW = "e10344d6-f59b-4930-a51b-ea2729b47abc"
OLD_REVIEW = "a4514515-e8b6-476d-9e06-a4253845a1de"

def get_review_details(review_id):
    """Get detailed information about a specific review"""
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
        )
        cursor = conn.cursor()
        
        query = """
        SELECT 
            id,
            document_id,
            timestamp,
            confidence_score,
            status,
            findings,
            summary,
            threats,
            components,
            raw_llm_output
        FROM analyses 
        WHERE id = %s;
        """
        
        cursor.execute(query, (review_id,))
        result = cursor.fetchone()
        
        if result:
            return {
                'id': result[0],
                'document_id': result[1],
                'timestamp': result[2],
                'confidence_score': result[3],
                'status': result[4],
                'findings': result[5],
                'summary': result[6],
                'threats': result[7],
                'components': result[8],
                'raw_llm_output': result[9]
            }
        else:
            return None
            
    except Exception as e:
        print(f"Error querying database: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()

def analyze_review_quality(review):
    """Analyze the quality metrics of a review"""
    if not review:
        return {}
    
    findings = review['findings'] or []
    threats = review['threats'] or []
    components = review['components'] or []
    summary = review['summary'] or {}
    raw_output = review['raw_llm_output'] or ''
    
    return {
        'findings_count': len(findings) if isinstance(findings, list) else 0,
        'threats_count': len(threats) if isinstance(threats, list) else 0,
        'components_count': len(components) if isinstance(components, list) else 0,
        'summary_length': len(str(summary)),
        'raw_output_length': len(raw_output),
        'confidence_score': review['confidence_score'] or 0,
        'findings_detail': findings[:2] if isinstance(findings, list) else [],  # First 2 findings
        'summary_preview': str(summary)[:300] if summary else '',
        'raw_output_preview': raw_output[:500] if raw_output else ''
    }

def compare_reviews():
    """Compare two security reviews"""
    print("🔍 Security Review Quality Comparison")
    print("=====================================")
    print()
    
    # Get both reviews
    print("📊 Retrieving reviews from database...")
    new_review = get_review_details(NEW_REVIEW)
    old_review = get_review_details(OLD_REVIEW)
    
    if not new_review:
        print(f"❌ New review not found: {NEW_REVIEW}")
        return
    
    if not old_review:
        print(f"❌ Old review not found: {OLD_REVIEW}")
        return
    
    print(f"✅ Retrieved both reviews")
    print()
    
    # Analyze quality metrics
    new_metrics = analyze_review_quality(new_review)
    old_metrics = analyze_review_quality(old_review)
    
    # Display comparison
    print("📈 Quality Metrics Comparison:")
    print("==============================")
    print()
    
    print(f"{'Metric':<20} {'New Review':<15} {'Old Review':<15} {'Difference':<15}")
    print("-" * 65)
    
    findings_diff = new_metrics['findings_count'] - old_metrics['findings_count']
    print(f"{'Findings Count':<20} {new_metrics['findings_count']:<15} {old_metrics['findings_count']:<15} {findings_diff:+<15}")
    
    threats_diff = new_metrics['threats_count'] - old_metrics['threats_count']
    print(f"{'Threats Count':<20} {new_metrics['threats_count']:<15} {old_metrics['threats_count']:<15} {threats_diff:+<15}")
    
    components_diff = new_metrics['components_count'] - old_metrics['components_count']
    print(f"{'Components Count':<20} {new_metrics['components_count']:<15} {old_metrics['components_count']:<15} {components_diff:+<15}")
    
    summary_diff = new_metrics['summary_length'] - old_metrics['summary_length']
    print(f"{'Summary Length':<20} {new_metrics['summary_length']:<15} {old_metrics['summary_length']:<15} {summary_diff:+<15}")
    
    raw_diff = new_metrics['raw_output_length'] - old_metrics['raw_output_length']
    print(f"{'Raw Output Length':<20} {new_metrics['raw_output_length']:<15} {old_metrics['raw_output_length']:<15} {raw_diff:+<15}")
    
    conf_diff = new_metrics['confidence_score'] - old_metrics['confidence_score']
    print(f"{'Confidence Score':<20} {new_metrics['confidence_score']:<15.2f} {old_metrics['confidence_score']:<15.2f} {conf_diff:+<15.2f}")
    
    print()
    
    # Show sample findings
    print("📋 Sample Findings Comparison:")
    print("==============================")
    print()
    
    print("New Review Findings:")
    for i, finding in enumerate(new_metrics['findings_detail'][:2]):
        title = finding.get('title', 'No title') if isinstance(finding, dict) else str(finding)
        severity = finding.get('severity', 'Unknown') if isinstance(finding, dict) else 'Unknown'
        print(f"  {i+1}. {title} (Severity: {severity})")
    
    print()
    print("Old Review Findings:")
    for i, finding in enumerate(old_metrics['findings_detail'][:2]):
        title = finding.get('title', 'No title') if isinstance(finding, dict) else str(finding)
        severity = finding.get('severity', 'Unknown') if isinstance(finding, dict) else 'Unknown'
        print(f"  {i+1}. {title} (Severity: {severity})")
    
    print()
    
    # Show summary previews
    print("📝 Summary Preview Comparison:")
    print("==============================")
    print()
    print("New Review Summary:")
    print(new_metrics['summary_preview'])
    print("..." if len(new_metrics['summary_preview']) >= 300 else "")
    print()
    print("Old Review Summary:")
    print(old_metrics['summary_preview'])
    print("..." if len(old_metrics['summary_preview']) >= 300 else "")
    print()
    
    # Show raw output previews
    print("🤖 Raw LLM Output Preview:")
    print("============================")
    print()
    print("New Review Raw Output:")
    print(new_metrics['raw_output_preview'])
    print("..." if len(new_metrics['raw_output_preview']) >= 500 else "")
    print()
    print("Old Review Raw Output:")
    print(old_metrics['raw_output_preview'])
    print("..." if len(old_metrics['raw_output_preview']) >= 500 else "")
    print()
    
    # Quality assessment
    print("🎯 Quality Assessment:")
    print("======================")
    print()
    
    quality_issues = []
    
    if findings_diff < 0:
        quality_issues.append(f"Fewer findings (-{abs(findings_diff)})")
    
    if summary_diff < 0:
        quality_issues.append(f"Shorter summary (-{abs(summary_diff)} chars)")
    
    if raw_diff < 0:
        quality_issues.append(f"Less detailed analysis (-{abs(raw_diff)} chars)")
    
    if conf_diff < 0:
        quality_issues.append(f"Lower confidence score (-{abs(conf_diff):.2f})")
    
    if quality_issues:
        print("❌ Quality Issues Detected:")
        for issue in quality_issues:
            print(f"  • {issue}")
    else:
        print("✅ No obvious quality degradation detected")
    
    print()
    print("🕐 Timestamps:")
    print(f"New Review: {new_review['timestamp']}")
    print(f"Old Review: {old_review['timestamp']}")

if __name__ == "__main__":
    compare_reviews()
