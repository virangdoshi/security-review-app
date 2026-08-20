import os
import tempfile
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models import User
from app.routers.auth import get_current_user
from app.database import get_db
from app.services.analysis_service import AnalysisService
from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

router = APIRouter()

class ExportRequest(BaseModel):
    analysis_id: str
    format: str  # 'pdf' or 'docx'
    audience: str  # 'executive', 'technical', 'security', 'compliance'
    include_sections: List[str]  # ['summary', 'findings', 'threats', 'components', 'recommendations']
    custom_options: Optional[Dict[str, Any]] = None

class ExportResponse(BaseModel):
    message: str
    download_url: Optional[str] = None
    file_id: Optional[str] = None
    timestamp: str

# Store for generated files (in production, use proper file storage)
generated_files = {}

@router.post("/export")
async def export_analysis(
    request: ExportRequest,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """Export security analysis to PDF or DOCX with audience customization"""
    try:
        # Get analysis data using enhanced service (now includes one-shot optimization)
        analysis_service = AnalysisService(db, user_id=str(current_user.id))
        analysis = await analysis_service.get_analysis(request.analysis_id)
        
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Convert AnalysisResponse to dict for export functions
        analysis_dict = analysis.dict() if hasattr(analysis, 'dict') else analysis
        
        # Generate file based on format
        if request.format.lower() == 'pdf':
            file_path = await generate_pdf_export(analysis_dict, request)
        elif request.format.lower() == 'docx':
            file_path = await generate_docx_export(analysis_dict, request)
        else:
            raise HTTPException(status_code=400, detail="Unsupported format. Use 'pdf' or 'docx'")
        
        # Store file info
        file_id = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{request.analysis_id}"
        generated_files[file_id] = {
            'file_path': file_path,
            'created_at': datetime.now().isoformat(),
            'format': request.format,
            'analysis_id': request.analysis_id
        }
        
        # Schedule cleanup after 1 hour
        background_tasks.add_task(cleanup_file, file_id)
        
        return ExportResponse(
            message=f"Analysis exported successfully as {request.format.upper()}",
            download_url=f"/api/analysis/download/{file_id}",
            file_id=file_id,
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")

@router.get("/download/{file_id}")
async def download_exported_file(file_id: str, current_user: User = Depends(get_current_user),):
    """Download exported analysis file"""
    if file_id not in generated_files:
        raise HTTPException(status_code=404, detail="File not found or expired")
    
    file_info = generated_files[file_id]
    
    if not os.path.exists(file_info['file_path']):
        raise HTTPException(status_code=404, detail="File not found on disk")
    
    # Determine media type
    media_type = 'application/pdf' if file_info['format'] == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    
    return FileResponse(
        file_info['file_path'],
        media_type=media_type,
        filename=f"security_analysis_{file_info['analysis_id']}.{file_info['format']}"
    )

async def generate_pdf_export(analysis: Dict[str, Any], request: ExportRequest) -> str:
    """Generate PDF export of analysis"""
    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
    temp_file.close()
    
    # Create PDF document
    doc = SimpleDocTemplate(temp_file.name, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        textColor=colors.darkblue,
        alignment=1  # Center
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=12,
        textColor=colors.darkblue
    )
    
    content = []
    
    # Title
    content.append(Paragraph("Security Analysis Report", title_style))
    content.append(Spacer(1, 20))
    
    # Metadata
    content.append(Paragraph(f"<b>Analysis ID:</b> {analysis.get('analysis_id', 'N/A')}", styles['Normal']))
    content.append(Paragraph(f"<b>Date:</b> {datetime.now().strftime('%B %d, %Y')}", styles['Normal']))
    content.append(Paragraph(f"<b>Audience:</b> {request.audience.title()}", styles['Normal']))
    content.append(Spacer(1, 20))
    
    # Executive Summary
    if 'summary' in request.include_sections:
        content.append(Paragraph("Executive Summary", heading_style))
        summary = analysis.get('summary', 'No summary available')
        content.append(Paragraph(summary, styles['Normal']))
        content.append(Spacer(1, 20))
    
    # Components
    if 'components' in request.include_sections and analysis.get('components'):
        content.append(Paragraph("System Components", heading_style))
        
        components_data = [['Component', 'Type', 'Description', 'Trust Boundary']]
        for component in analysis['components']:
            components_data.append([
                component.get('name', 'N/A'),
                component.get('type', 'N/A'),
                component.get('description', 'N/A')[:50] + '...' if len(component.get('description', '')) > 50 else component.get('description', 'N/A'),
                component.get('trust_boundary', 'N/A')
            ])
        
        components_table = Table(components_data)
        components_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        content.append(components_table)
        content.append(Spacer(1, 20))
    
    # Threats
    if 'threats' in request.include_sections and analysis.get('threats'):
        content.append(Paragraph("Security Threats", heading_style))
        
        for i, threat in enumerate(analysis['threats'], 1):
            content.append(Paragraph(f"{i}. {threat.get('category', 'Unknown Threat')}", styles['Heading3']))
            content.append(Paragraph(f"<b>Description:</b> {threat.get('description', 'No description')}", styles['Normal']))
            content.append(Paragraph(f"<b>Likelihood:</b> {threat.get('likelihood', 'Unknown')}", styles['Normal']))
            content.append(Paragraph(f"<b>Impact:</b> {threat.get('impact', 'Unknown')}", styles['Normal']))
            if threat.get('mitigation'):
                content.append(Paragraph(f"<b>Mitigation:</b> {threat.get('mitigation')}", styles['Normal']))
            content.append(Spacer(1, 12))
    
    # Findings
    if 'findings' in request.include_sections and analysis.get('findings'):
        content.append(Paragraph("Security Findings", heading_style))
        
        for i, finding in enumerate(analysis['findings'], 1):
            severity_color = {
                'critical': colors.red,
                'high': colors.orange,
                'medium': colors.yellow,
                'low': colors.green
            }.get(finding.get('severity', 'low'), colors.black)
            
            content.append(Paragraph(f"{i}. {finding.get('title', 'Untitled Finding')}", styles['Heading3']))
            content.append(Paragraph(f"<b>Severity:</b> {finding.get('severity', 'Unknown').upper()}", styles['Normal']))
            content.append(Paragraph(f"<b>Priority:</b> {finding.get('priority', 'Unknown')}", styles['Normal']))
            content.append(Paragraph(f"<b>Description:</b> {finding.get('description', 'No description')}", styles['Normal']))
            if finding.get('recommendation'):
                content.append(Paragraph(f"<b>Recommendation:</b> {finding.get('recommendation')}", styles['Normal']))
            content.append(Spacer(1, 12))
    
    # Recommendations
    if 'recommendations' in request.include_sections:
        content.append(Paragraph("Recommendations", heading_style))
        
        # Generate recommendations based on findings
        recommendations = generate_recommendations(analysis, request.audience)
        for i, rec in enumerate(recommendations, 1):
            content.append(Paragraph(f"{i}. {rec}", styles['Normal']))
            content.append(Spacer(1, 6))
    
    # Build PDF
    doc.build(content)
    return temp_file.name

async def generate_docx_export(analysis: Dict[str, Any], request: ExportRequest) -> str:
    """Generate DOCX export of analysis"""
    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.docx')
    temp_file.close()
    
    # Create Word document
    doc = Document()
    
    # Add title
    title = doc.add_heading('Security Analysis Report', 0)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    
    # Add metadata
    doc.add_paragraph(f'Analysis ID: {analysis.get("analysis_id", "N/A")}')
    doc.add_paragraph(f'Date: {datetime.now().strftime("%B %d, %Y")}')
    doc.add_paragraph(f'Audience: {request.audience.title()}')
    doc.add_paragraph()  # Empty line
    
    # Executive Summary
    if 'summary' in request.include_sections:
        doc.add_heading('Executive Summary', level=1)
        summary = analysis.get('summary', 'No summary available')
        doc.add_paragraph(summary)
        doc.add_paragraph()
    
    # Components
    if 'components' in request.include_sections and analysis.get('components'):
        doc.add_heading('System Components', level=1)
        
        # Create table
        table = doc.add_table(rows=1, cols=4)
        table.style = 'Table Grid'
        
        # Add header row
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Component'
        hdr_cells[1].text = 'Type'
        hdr_cells[2].text = 'Description'
        hdr_cells[3].text = 'Trust Boundary'
        
        # Add component data
        for component in analysis['components']:
            row_cells = table.add_row().cells
            row_cells[0].text = component.get('name', 'N/A')
            row_cells[1].text = component.get('type', 'N/A')
            row_cells[2].text = component.get('description', 'N/A')
            row_cells[3].text = component.get('trust_boundary', 'N/A')
        
        doc.add_paragraph()
    
    # Threats
    if 'threats' in request.include_sections and analysis.get('threats'):
        doc.add_heading('Security Threats', level=1)
        
        for i, threat in enumerate(analysis['threats'], 1):
            doc.add_heading(f'{i}. {threat.get("category", "Unknown Threat")}', level=2)
            doc.add_paragraph(f'Description: {threat.get("description", "No description")}')
            doc.add_paragraph(f'Likelihood: {threat.get("likelihood", "Unknown")}')
            doc.add_paragraph(f'Impact: {threat.get("impact", "Unknown")}')
            if threat.get('mitigation'):
                doc.add_paragraph(f'Mitigation: {threat.get("mitigation")}')
            doc.add_paragraph()
    
    # Findings
    if 'findings' in request.include_sections and analysis.get('findings'):
        doc.add_heading('Security Findings', level=1)
        
        for i, finding in enumerate(analysis['findings'], 1):
            doc.add_heading(f'{i}. {finding.get("title", "Untitled Finding")}', level=2)
            doc.add_paragraph(f'Severity: {finding.get("severity", "Unknown").upper()}')
            doc.add_paragraph(f'Priority: {finding.get("priority", "Unknown")}')
            doc.add_paragraph(f'Description: {finding.get("description", "No description")}')
            if finding.get('recommendation'):
                doc.add_paragraph(f'Recommendation: {finding.get("recommendation")}')
            doc.add_paragraph()
    
    # Recommendations
    if 'recommendations' in request.include_sections:
        doc.add_heading('Recommendations', level=1)
        
        recommendations = generate_recommendations(analysis, request.audience)
        for rec in recommendations:
            doc.add_paragraph(rec, style='List Bullet')
    
    # Save document
    doc.save(temp_file.name)
    return temp_file.name

def generate_recommendations(analysis: Dict[str, Any], audience: str) -> List[str]:
    """Generate audience-specific recommendations"""
    recommendations = []
    
    if audience == 'executive':
        recommendations.extend([
            "Prioritize high-severity findings for immediate remediation",
            "Allocate resources for security improvements based on risk assessment",
            "Establish regular security review cadence with stakeholders",
            "Consider security implications in business decisions"
        ])
    elif audience == 'technical':
        recommendations.extend([
            "Implement secure coding practices and code reviews",
            "Set up automated security testing in CI/CD pipeline",
            "Regularly update dependencies and apply security patches",
            "Implement proper authentication and authorization mechanisms"
        ])
    elif audience == 'security':
        recommendations.extend([
            "Conduct comprehensive threat modeling for all systems",
            "Implement security monitoring and incident response procedures",
            "Regular security assessments and penetration testing",
            "Maintain security documentation and knowledge base"
        ])
    elif audience == 'compliance':
        recommendations.extend([
            "Ensure compliance with relevant security standards and regulations",
            "Maintain audit trails and security logs",
            "Regular compliance assessments and reporting",
            "Document security policies and procedures"
        ])
    
    # Add specific recommendations based on findings
    for finding in analysis.get('findings', []):
        if finding.get('recommendation'):
            recommendations.append(finding['recommendation'])
    
    return recommendations

async def cleanup_file(file_id: str):
    """Clean up exported file after specified time"""
    if file_id in generated_files:
        file_info = generated_files[file_id]
        try:
            if os.path.exists(file_info['file_path']):
                os.unlink(file_info['file_path'])
        except Exception as e:
            print(f"Error cleaning up file {file_id}: {e}")
        finally:
            del generated_files[file_id]
