import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiohttp
from app.credentials_service import IntegrationCredentialsService
from app.credentials_service import UserIntegrationCredentialsService
from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger(__name__)

class ConfluenceSaveRequest(BaseModel):
    analysis_id: str
    space_key: str
    page_title: str
    parent_page_id: Optional[str] = None
    include_sections: List[str] = ['summary', 'findings', 'threats', 'components', 'recommendations']
    custom_content: Optional[str] = None

class ConfluenceSaveResponse(BaseModel):
    message: str
    page_id: Optional[str] = None
    page_url: Optional[str] = None
    timestamp: str

@router.post("/save-to-confluence")
async def save_analysis_to_confluence(
    request: ConfluenceSaveRequest,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save security analysis to a Confluence page"""
    try:
        # Get analysis data using enhanced service (now includes one-shot optimization)
        from app.services.analysis_service import AnalysisService
        analysis_service = AnalysisService(db, user_id=str(current_user.id))
        analysis = await analysis_service.get_analysis(request.analysis_id)
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Prefer per-user credentials; legacy confluence-main only for superusers.
        confluence_creds = UserIntegrationCredentialsService.get_credentials(
            db, current_user.id, "confluence"
        )
        if not confluence_creds and getattr(current_user, "is_superuser", False):
            confluence_creds = IntegrationCredentialsService.get_credentials(
                db, "confluence-main"
            )
        if not confluence_creds:
            raise HTTPException(status_code=400, detail="Confluence integration not configured")
        
        # Generate Confluence content
        confluence_content = generate_confluence_content(analysis, request)
        
        # Create or update Confluence page
        page_data = await create_confluence_page(
            confluence_creds,
            request.space_key,
            request.page_title,
            confluence_content,
            request.parent_page_id
        )
        
        return ConfluenceSaveResponse(
            message="Analysis saved to Confluence successfully",
            page_id=page_data.get('id'),
            page_url=page_data.get('_links', {}).get('webui'),
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Failed to save to Confluence: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save to Confluence: {str(e)}")

@router.get("/confluence-spaces")
async def get_available_confluence_spaces(
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available Confluence spaces for saving"""
    try:
        confluence_creds = UserIntegrationCredentialsService.get_credentials(
            db, current_user.id, "confluence"
        )
        if not confluence_creds and getattr(current_user, "is_superuser", False):
            confluence_creds = IntegrationCredentialsService.get_credentials(
                db, "confluence-main"
            )
        if not confluence_creds:
            raise HTTPException(status_code=400, detail="Confluence integration not configured")
        
        # Fetch spaces
        spaces = await fetch_confluence_spaces(confluence_creds)
        
        return {"spaces": spaces}
        
    except Exception as e:
        logger.error(f"Failed to fetch Confluence spaces: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch spaces: {str(e)}")

def generate_confluence_content(analysis: Dict[str, Any], request: ConfluenceSaveRequest) -> str:
    """Generate Confluence storage format content from analysis"""
    
    content_parts = []
    
    # Header
    content_parts.append(f'<h1>Security Analysis Report</h1>')
    content_parts.append(f'<p><strong>Analysis ID:</strong> {analysis.get("analysis_id", "N/A")}</p>')
    content_parts.append(f'<p><strong>Date:</strong> {datetime.now().strftime("%B %d, %Y")}</p>')
    content_parts.append(f'<p><strong>Confidence Score:</strong> {(analysis.get("confidence_score", 0) * 100):.1f}%</p>')
    content_parts.append('<hr />')
    
    # Executive Summary
    if 'summary' in request.include_sections:
        content_parts.append('<h2>Executive Summary</h2>')
        summary = analysis.get('summary', 'No summary available')
        content_parts.append(f'<p>{summary}</p>')
        content_parts.append('<hr />')
    
    # System Components
    if 'components' in request.include_sections and analysis.get('components'):
        content_parts.append('<h2>System Components</h2>')
        content_parts.append('<table><thead><tr><th>Component</th><th>Type</th><th>Description</th><th>Trust Boundary</th></tr></thead><tbody>')
        
        for component in analysis['components']:
            content_parts.append('<tr>')
            content_parts.append(f'<td>{component.get("name", "N/A")}</td>')
            content_parts.append(f'<td>{component.get("type", "N/A")}</td>')
            content_parts.append(f'<td>{component.get("description", "N/A")}</td>')
            content_parts.append(f'<td>{component.get("trust_boundary", "N/A")}</td>')
            content_parts.append('</tr>')
        
        content_parts.append('</tbody></table>')
        content_parts.append('<hr />')
    
    # Security Threats
    if 'threats' in request.include_sections and analysis.get('threats'):
        content_parts.append('<h2>Security Threats</h2>')
        
        for i, threat in enumerate(analysis['threats'], 1):
            content_parts.append(f'<h3>{i}. {threat.get("category", "Unknown Threat")}</h3>')
            content_parts.append(f'<p><strong>Description:</strong> {threat.get("description", "No description")}</p>')
            content_parts.append(f'<p><strong>Likelihood:</strong> {threat.get("likelihood", "Unknown")}</p>')
            content_parts.append(f'<p><strong>Impact:</strong> {threat.get("impact", "Unknown")}</p>')
            if threat.get('mitigation'):
                content_parts.append(f'<p><strong>Mitigation:</strong> {threat.get("mitigation")}</p>')
            content_parts.append('<hr />')
    
    # Security Findings
    if 'findings' in request.include_sections and analysis.get('findings'):
        content_parts.append('<h2>Security Findings</h2>')
        
        for i, finding in enumerate(analysis['findings'], 1):
            severity_color = {
                'critical': 'red',
                'high': 'orange', 
                'medium': 'yellow',
                'low': 'green'
            }.get(finding.get('severity', 'low'), 'grey')
            
            content_parts.append(f'<h3><span style="color: {severity_color};">{i}. {finding.get("title", "Untitled Finding")}</span></h3>')
            content_parts.append(f'<p><strong>Severity:</strong> <span style="color: {severity_color};">{finding.get("severity", "Unknown").upper()}</span></p>')
            content_parts.append(f'<p><strong>Priority:</strong> {finding.get("priority", "Unknown")}</p>')
            content_parts.append(f'<p><strong>Description:</strong> {finding.get("description", "No description")}</p>')
            if finding.get('recommendation'):
                content_parts.append(f'<p><strong>Recommendation:</strong> {finding.get("recommendation")}</p>')
            content_parts.append('<hr />')
    
    # Recommendations
    if 'recommendations' in request.include_sections:
        content_parts.append('<h2>Recommendations</h2>')
        content_parts.append('<ul>')
        
        recommendations = generate_recommendations(analysis)
        for rec in recommendations:
            content_parts.append(f'<li>{rec}</li>')
        
        content_parts.append('</ul>')
    
    # Custom content
    if request.custom_content:
        content_parts.append('<h2>Additional Notes</h2>')
        content_parts.append(f'<p>{request.custom_content}</p>')
    
    # Footer
    content_parts.append('<hr />')
    content_parts.append(f'<p><small><em>Generated by Security Design Review Assistant on {datetime.now().strftime("%B %d, %Y at %I:%M %p")}</em></small></p>')
    
    return ''.join(content_parts)

def generate_recommendations(analysis: Dict[str, Any]) -> List[str]:
    """Generate recommendations based on analysis"""
    recommendations = [
        "Prioritize high-severity findings for immediate remediation",
        "Implement secure coding practices and code reviews",
        "Set up automated security testing in CI/CD pipeline",
        "Regularly update dependencies and apply security patches",
        "Implement proper authentication and authorization mechanisms",
        "Conduct comprehensive threat modeling for all systems",
        "Implement security monitoring and incident response procedures",
        "Regular security assessments and penetration testing"
    ]
    
    # Add specific recommendations based on findings
    for finding in analysis.get('findings', []):
        if finding.get('recommendation'):
            recommendations.append(finding['recommendation'])
    
    return list(set(recommendations))  # Remove duplicates

async def create_confluence_page(
    credentials: Dict[str, str],
    space_key: str,
    title: str,
    content: str,
    parent_page_id: Optional[str] = None
) -> Dict[str, Any]:
    """Create or update a Confluence page"""
    
    base_url = credentials.get('base_url')
    username = credentials.get('username')
    api_token = credentials.get('api_token')
    
    if not all([base_url, username, api_token]):
        raise ValueError("Missing required Confluence credentials")
    
    api_url = f"{base_url}/wiki/rest/api/content"
    
    # Prepare page data
    page_data = {
        "type": "page",
        "title": title,
        "space": {"key": space_key},
        "body": {
            "storage": {
                "value": content,
                "representation": "storage"
            }
        }
    }
    
    if parent_page_id:
        page_data["ancestors"] = [{"id": parent_page_id}]
    
    async with aiohttp.ClientSession() as session:
        auth = aiohttp.BasicAuth(username, api_token)
        
        # Check if page already exists
        existing_page = await find_existing_page(session, auth, api_url, space_key, title)
        
        if existing_page:
            # Update existing page
            page_data["id"] = existing_page["id"]
            page_data["version"] = {"number": existing_page["version"]["number"] + 1}
            
            async with session.put(
                f"{api_url}/{existing_page['id']}",
                json=page_data,
                auth=auth
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error_text = await response.text()
                    raise Exception(f"Failed to update page: {response.status} - {error_text}")
        else:
            # Create new page
            async with session.post(
                api_url,
                json=page_data,
                auth=auth
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error_text = await response.text()
                    raise Exception(f"Failed to create page: {response.status} - {error_text}")

async def find_existing_page(
    session: aiohttp.ClientSession,
    auth: aiohttp.BasicAuth,
    api_url: str,
    space_key: str,
    title: str
) -> Optional[Dict[str, Any]]:
    """Find existing page by title"""
    
    params = {
        'spaceKey': space_key,
        'title': title,
        'expand': 'version'
    }
    
    async with session.get(
        api_url,
        params=params,
        auth=auth
    ) as response:
        if response.status == 200:
            data = await response.json()
            results = data.get('results', [])
            return results[0] if results else None
        else:
            return None

async def fetch_confluence_spaces(credentials: Dict[str, str]) -> List[Dict[str, Any]]:
    """Fetch available Confluence spaces"""
    
    base_url = credentials.get('base_url')
    username = credentials.get('username')
    api_token = credentials.get('api_token')
    
    if not all([base_url, username, api_token]):
        raise ValueError("Missing required Confluence credentials")
    
    api_url = f"{base_url}/wiki/rest/api/space"
    params = {'limit': 100}
    
    async with aiohttp.ClientSession() as session:
        auth = aiohttp.BasicAuth(username, api_token)
        
        async with session.get(api_url, params=params, auth=auth) as response:
            if response.status == 200:
                data = await response.json()
                results = data.get('results', [])
                
                spaces = []
                for space in results:
                    spaces.append({
                        'key': space.get('key'),
                        'name': space.get('name'),
                        'type': space.get('type'),
                        'description': space.get('description', {}).get('plain', {}).get('value', ''),
                        'status': space.get('status')
                    })
                
                return spaces
            else:
                error_text = await response.text()
                raise Exception(f"Failed to fetch spaces: {response.status} - {error_text}")
