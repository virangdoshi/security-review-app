import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiohttp
from app.credentials_service import UserIntegrationCredentialsService
from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user
from app.services.knowledge_integrations import NotionIntegration
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger(__name__)

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"
RICH_TEXT_MAX = 2000


class NotionSaveRequest(BaseModel):
    analysis_id: str
    database_id: Optional[str] = None
    page_title: str
    parent_page_id: Optional[str] = None
    include_sections: List[str] = [
        "summary",
        "findings",
        "threats",
        "components",
        "recommendations",
    ]
    custom_content: Optional[str] = None


class NotionSaveResponse(BaseModel):
    message: str
    page_id: Optional[str] = None
    page_url: Optional[str] = None
    timestamp: str


def _rich_text(content: str) -> List[Dict[str, Any]]:
    text = (content or "")[:RICH_TEXT_MAX]
    return [{"type": "text", "text": {"content": text}}]


def _heading(text: str) -> Dict[str, Any]:
    return {
        "object": "block",
        "type": "heading_2",
        "heading_2": {"rich_text": _rich_text(text)},
    }


def _paragraph(text: str) -> Dict[str, Any]:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": _rich_text(text)},
    }


def _bullet(text: str) -> Dict[str, Any]:
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": _rich_text(text)},
    }


def _summary_text(analysis: Dict[str, Any]) -> str:
    summary = analysis.get("summary")
    if isinstance(summary, dict):
        return (
            summary.get("executive_summary")
            or summary.get("summary")
            or str(summary)
        )
    if isinstance(summary, str):
        return summary
    return "No summary available"


def generate_recommendations(analysis: Dict[str, Any]) -> List[str]:
    recommendations = [
        "Prioritize high-severity findings for immediate remediation",
        "Implement secure coding practices and code reviews",
        "Set up automated security testing in CI/CD pipeline",
        "Regularly update dependencies and apply security patches",
        "Implement proper authentication and authorization mechanisms",
        "Conduct comprehensive threat modeling for all systems",
        "Implement security monitoring and incident response procedures",
        "Regular security assessments and penetration testing",
    ]
    for finding in analysis.get("findings", []) or []:
        if finding.get("recommendation"):
            recommendations.append(finding["recommendation"])
    return list(dict.fromkeys(recommendations))


def generate_notion_blocks(
    analysis: Dict[str, Any], request: NotionSaveRequest
) -> List[Dict[str, Any]]:
    """Build Notion block children from analysis sections."""
    blocks: List[Dict[str, Any]] = []
    blocks.append(_heading("Security Analysis Report"))
    blocks.append(
        _paragraph(
            f"Analysis ID: {analysis.get('analysis_id', 'N/A')} | "
            f"Date: {datetime.now().strftime('%B %d, %Y')} | "
            f"Confidence: {(analysis.get('confidence_score', 0) * 100):.1f}%"
        )
    )

    if "summary" in request.include_sections:
        blocks.append(_heading("Executive Summary"))
        blocks.append(_paragraph(_summary_text(analysis)))

    if "components" in request.include_sections and analysis.get("components"):
        blocks.append(_heading("System Components"))
        for component in analysis["components"]:
            blocks.append(
                _bullet(
                    f"{component.get('name', 'N/A')} "
                    f"({component.get('type', 'N/A')}): "
                    f"{component.get('description', 'N/A')} "
                    f"[trust: {component.get('trust_boundary', 'N/A')}]"
                )
            )

    if "threats" in request.include_sections and analysis.get("threats"):
        blocks.append(_heading("Security Threats"))
        for i, threat in enumerate(analysis["threats"], 1):
            blocks.append(
                _paragraph(
                    f"{i}. {threat.get('category', 'Unknown Threat')}: "
                    f"{threat.get('description', 'No description')} "
                    f"(likelihood={threat.get('likelihood', 'Unknown')}, "
                    f"impact={threat.get('impact', 'Unknown')})"
                )
            )
            if threat.get("mitigation"):
                blocks.append(_bullet(f"Mitigation: {threat['mitigation']}"))

    if "findings" in request.include_sections and analysis.get("findings"):
        blocks.append(_heading("Security Findings"))
        for i, finding in enumerate(analysis["findings"], 1):
            blocks.append(
                _paragraph(
                    f"{i}. [{str(finding.get('severity', 'unknown')).upper()}] "
                    f"{finding.get('title', 'Untitled Finding')}: "
                    f"{finding.get('description', 'No description')}"
                )
            )
            if finding.get("recommendation"):
                blocks.append(
                    _bullet(f"Recommendation: {finding['recommendation']}")
                )

    if "recommendations" in request.include_sections:
        blocks.append(_heading("Recommendations"))
        for rec in generate_recommendations(analysis):
            blocks.append(_bullet(rec))

    if request.custom_content:
        blocks.append(_heading("Additional Notes"))
        blocks.append(_paragraph(request.custom_content))

    blocks.append(
        _paragraph(
            f"Generated by Security Design Review Assistant on "
            f"{datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
        )
    )
    # Notion allows at most 100 children on create
    return blocks[:100]


async def create_notion_page(
    api_key: str,
    title: str,
    children: List[Dict[str, Any]],
    database_id: Optional[str] = None,
    parent_page_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a Notion page under a database or optional parent page."""
    if parent_page_id:
        parent: Dict[str, Any] = {"type": "page_id", "page_id": parent_page_id}
        properties: Dict[str, Any] = {
            "title": {"title": [{"type": "text", "text": {"content": title[:RICH_TEXT_MAX]}}]}
        }
    elif database_id:
        parent = {"type": "database_id", "database_id": database_id}
        properties = await _title_properties_for_database(api_key, database_id, title)
    else:
        raise ValueError("Either database_id or parent_page_id is required")

    payload = {
        "parent": parent,
        "properties": properties,
        "children": children,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }

    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.post(f"{NOTION_API_BASE}/pages", json=payload) as response:
            data = await response.json()
            if response.status not in (200, 201):
                raise Exception(
                    f"Failed to create Notion page: {response.status} - {data}"
                )
            return data


async def _title_properties_for_database(
    api_key: str, database_id: str, title: str
) -> Dict[str, Any]:
    """Resolve the database title property name and build properties payload."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    title_prop_name = "Name"
    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.get(f"{NOTION_API_BASE}/databases/{database_id}") as response:
            if response.status == 200:
                db = await response.json()
                for name, prop in (db.get("properties") or {}).items():
                    if prop.get("type") == "title":
                        title_prop_name = name
                        break
    return {
        title_prop_name: {
            "title": [{"type": "text", "text": {"content": title[:RICH_TEXT_MAX]}}]
        }
    }


@router.post("/save-to-notion")
async def save_analysis_to_notion(
    request: NotionSaveRequest,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save security analysis to a Notion page."""
    try:
        from app.services.analysis_service import AnalysisService

        analysis_service = AnalysisService(db, user_id=str(current_user.id))
        analysis = await analysis_service.get_analysis(request.analysis_id)
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")

        notion_creds = UserIntegrationCredentialsService.get_credentials(
            db, current_user.id, "notion"
        )
        if not notion_creds or not notion_creds.get("api_key"):
            raise HTTPException(
                status_code=400, detail="Notion integration not configured"
            )

        if not request.database_id and not request.parent_page_id:
            raise HTTPException(
                status_code=400,
                detail="database_id is required (or provide parent_page_id)",
            )

        children = generate_notion_blocks(analysis, request)
        page_data = await create_notion_page(
            notion_creds["api_key"],
            request.page_title,
            children,
            database_id=request.database_id,
            parent_page_id=request.parent_page_id,
        )

        return NotionSaveResponse(
            message="Analysis saved to Notion successfully",
            page_id=page_data.get("id"),
            page_url=page_data.get("url"),
            timestamp=datetime.now().isoformat(),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save to Notion: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to save to Notion: {str(e)}"
        )


@router.get("/notion-databases")
async def get_available_notion_databases(
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available Notion databases for saving."""
    try:
        notion_creds = UserIntegrationCredentialsService.get_credentials(
            db, current_user.id, "notion"
        )
        if not notion_creds or not notion_creds.get("api_key"):
            raise HTTPException(
                status_code=400, detail="Notion integration not configured"
            )

        notion = NotionIntegration()
        try:
            if not await notion.authenticate(notion_creds):
                raise HTTPException(
                    status_code=401, detail="Notion authentication failed"
                )
            spaces = await notion.list_spaces()
        finally:
            try:
                await notion.close()
            except Exception:
                pass

        databases = [
            {
                "id": s.get("key") or s.get("id"),
                "name": s.get("name") or s.get("title") or "Untitled",
                "type": s.get("type", "database"),
            }
            for s in spaces
        ]
        return {"databases": databases}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch Notion databases: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch databases: {str(e)}"
        )
