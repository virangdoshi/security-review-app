import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiohttp
from app.credentials_service import IntegrationCredentialsService
from app.models import User
from app.routers.auth import get_current_user
from app.database import get_db
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_jira_credentials_with_fallback(db) -> Optional[Dict[str, Any]]:
    jira_creds = IntegrationCredentialsService.get_credentials(db, "jira-main")
    if jira_creds:
        return jira_creds

    # Fallback: reuse Confluence credentials if Jira credentials not configured
    confluence_creds = IntegrationCredentialsService.get_credentials(db, "confluence-main")
    if not confluence_creds:
        return None

    # Both Jira and Confluence use the same Atlassian account + API token.
    # Try to infer Jira base_url from Confluence base_url.
    base_url = confluence_creds.get("base_url")
    username = confluence_creds.get("username")
    api_token = confluence_creds.get("api_token")

    if not all([base_url, username, api_token]):
        return None

    return {
        "base_url": base_url,
        "username": username,
        "api_token": api_token,
    }

class JiraTicketRequest(BaseModel):
    analysis_id: str
    project_key: str
    findings: List[str]  # List of finding IDs to create tickets for
    priority_mapping: Optional[Dict[str, str]] = None  # Custom priority mapping
    assignee: Optional[str] = None
    labels: Optional[List[str]] = None
    custom_fields: Optional[Dict[str, Any]] = None

class JiraTicketResponse(BaseModel):
    message: str
    tickets_created: List[Dict[str, Any]]
    failed_tickets: List[Dict[str, Any]]
    timestamp: str

@router.post("/create-jira-tickets")
async def create_jira_tickets(
    request: JiraTicketRequest,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """Create Jira tickets for security findings"""
    try:
        # Get analysis data using enhanced service (now includes one-shot optimization)
        from app.services.analysis_service import AnalysisService
        analysis_service = AnalysisService(db, user_id=str(current_user.id))
        analysis = await analysis_service.get_analysis(request.analysis_id)
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Get Jira credentials (fallback to Confluence credentials)
        jira_creds = _get_jira_credentials_with_fallback(db)
        if not jira_creds:
            raise HTTPException(status_code=400, detail="Jira integration not configured")
        
        # Filter findings based on request
        findings_to_create = [
            finding for finding in analysis.get('findings', [])
            if finding.get('id') in request.findings
        ]
        
        if not findings_to_create:
            raise HTTPException(status_code=400, detail="No valid findings found")
        
        # Create Jira tickets
        tickets_created = []
        failed_tickets = []
        
        for finding in findings_to_create:
            try:
                ticket_data = await create_jira_ticket(
                    jira_creds,
                    request.project_key,
                    finding,
                    analysis,
                    request.priority_mapping,
                    request.assignee,
                    request.labels,
                    request.custom_fields
                )
                tickets_created.append(ticket_data)
            except Exception as e:
                logger.error(f"Failed to create ticket for finding {finding.get('id')}: {e}")
                failed_tickets.append({
                    'finding_id': finding.get('id'),
                    'finding_title': finding.get('title'),
                    'error': str(e)
                })
        
        return JiraTicketResponse(
            message=f"Created {len(tickets_created)} Jira tickets successfully",
            tickets_created=tickets_created,
            failed_tickets=failed_tickets,
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Failed to create Jira tickets: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create Jira tickets: {str(e)}")

@router.get("/jira-projects")
async def get_available_jira_projects(
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available Jira projects for ticket creation"""
    try:
        # Get Jira credentials (fallback to Confluence credentials)
        jira_creds = _get_jira_credentials_with_fallback(db)
        if not jira_creds:
            raise HTTPException(status_code=400, detail="Jira integration not configured")
        
        # Fetch projects
        projects = await fetch_jira_projects(jira_creds)
        
        return {"projects": projects}
        
    except Exception as e:
        logger.error(f"Failed to fetch Jira projects: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch projects: {str(e)}")

async def create_jira_ticket(
    credentials: Dict[str, str],
    project_key: str,
    finding: Dict[str, Any],
    analysis: Dict[str, Any],
    priority_mapping: Optional[Dict[str, str]] = None,
    assignee: Optional[str] = None,
    labels: Optional[List[str]] = None,
    custom_fields: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create a Jira ticket for a security finding"""
    
    base_url = credentials.get('base_url')
    username = credentials.get('username')
    api_token = credentials.get('api_token')
    
    if not all([base_url, username, api_token]):
        raise ValueError("Missing required Jira credentials")
    
    api_url = f"{base_url}/rest/api/2/issue"
    
    # Map severity to Jira priority
    severity_priority_map = priority_mapping or {
        'critical': 'Highest',
        'high': 'High',
        'medium': 'Medium',
        'low': 'Low'
    }
    
    jira_priority = severity_priority_map.get(finding.get('severity', 'low'), 'Medium')
    
    # Prepare ticket description
    description = f"""h2. Security Finding Details

*Analysis ID:* {analysis.get('analysis_id', 'N/A')}
*Finding ID:* {finding.get('id', 'N/A')}
*Severity:* {finding.get('severity', 'Unknown').upper()}
*Priority:* {finding.get('priority', 'Unknown')}

h3. Description
{finding.get('description', 'No description available')}

h3. Recommendation
{finding.get('recommendation', 'No recommendation available')}

h3. Analysis Context
*Document:* {analysis.get('document_id', 'N/A')}
*Analysis Date:* {analysis.get('timestamp', 'N/A')}
*Confidence Score:* {(analysis.get('confidence_score', 0) * 100):.1f}%

---
*This ticket was automatically generated by the Security Design Review Assistant*"""
    
    # Prepare ticket data
    ticket_data = {
        "fields": {
            "project": {"key": project_key},
            "summary": f"[Security] {finding.get('title', 'Untitled Finding')}",
            "description": description,
            "issuetype": {"name": "Bug"},
            "priority": {"name": jira_priority},
            "labels": (labels or []) + ["security", "automated-analysis", "security-review"]
        }
    }
    
    # Add assignee if provided
    if assignee:
        ticket_data["fields"]["assignee"] = {"name": assignee}
    
    # Add custom fields if provided
    if custom_fields:
        ticket_data["fields"].update(custom_fields)
    
    async with aiohttp.ClientSession() as session:
        auth = aiohttp.BasicAuth(username, api_token)
        
        async with session.post(
            api_url,
            json=ticket_data,
            auth=auth
        ) as response:
            if response.status == 201:  # Created
                ticket_data = await response.json()
                return {
                    'id': ticket_data.get('id'),
                    'key': ticket_data.get('key'),
                    'url': f"{base_url}/browse/{ticket_data.get('key')}",
                    'finding_id': finding.get('id'),
                    'finding_title': finding.get('title')
                }
            else:
                error_text = await response.text()
                raise Exception(f"Failed to create ticket: {response.status} - {error_text}")

async def fetch_jira_projects(credentials: Dict[str, str]) -> List[Dict[str, Any]]:
    """Fetch available Jira projects"""
    
    base_url = credentials.get('base_url')
    username = credentials.get('username')
    api_token = credentials.get('api_token')
    
    if not all([base_url, username, api_token]):
        raise ValueError("Missing required Jira credentials")
    
    api_url = f"{base_url}/rest/api/2/project"
    
    async with aiohttp.ClientSession() as session:
        auth = aiohttp.BasicAuth(username, api_token)
        
        async with session.get(api_url, auth=auth) as response:
            if response.status == 200:
                projects_data = await response.json()
                
                projects = []
                for project in projects_data:
                    projects.append({
                        'key': project.get('key'),
                        'name': project.get('name'),
                        'projectTypeKey': project.get('projectTypeKey'),
                        'lead': project.get('lead', {}).get('displayName', 'Unknown'),
                        'description': project.get('description', '')
                    })
                
                return projects
            else:
                error_text = await response.text()
                raise Exception(f"Failed to fetch projects: {response.status} - {error_text}")

@router.get("/jira-priority-mapping")
async def get_priority_mapping(
    current_user: User = Depends(get_current_user),
):
    """Get default priority mapping for findings"""
    return {
        "mapping": {
            "critical": "Highest",
            "high": "High", 
            "medium": "Medium",
            "low": "Low"
        },
        "available_priorities": ["Highest", "High", "Medium", "Low", "Lowest"]
    }
