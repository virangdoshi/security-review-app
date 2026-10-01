from datetime import datetime, timedelta
from typing import Any, Dict, List

from app.models import User
from app.routers.auth import get_current_user
from app.database import AnalysisTable, get_db
from fastapi import APIRouter, Depends, HTTPException, Query

router = APIRouter()


def _month_key(dt: datetime) -> str:
    return dt.strftime("%b")


def _month_sort_key(month_abbrev: str) -> int:
    # Sort months in calendar order for the returned trend arrays.
    order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    try:
        return order.index(month_abbrev)
    except ValueError:
        return 99


def _is_critical_finding(finding: Dict[str, Any]) -> bool:
    return (finding.get("severity") == "critical") or (finding.get("priority") == "P0")


def _is_high_finding(finding: Dict[str, Any]) -> bool:
    return (finding.get("severity") == "high") or (finding.get("priority") == "P1")

def _user_id(current_user: User) -> str:
    return str(getattr(current_user, "id", "") or "")


def _analyses_for_user(db, current_user: User):
    """Tenant-scoped analysis query; superusers see all rows."""
    q = db.query(AnalysisTable)
    if getattr(current_user, "is_superuser", False):
        return q
    return q.filter(AnalysisTable.user_id == _user_id(current_user))


@router.get("/metrics")
async def get_security_metrics(
    time_range: str = Query("90d", description="Time range: 30d, 90d, 1y"),
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """Get security metrics and trends (scoped to the current user)."""
    try:
        # Calculate date range
        if time_range == "30d":
            start_date = datetime.now() - timedelta(days=30)
        elif time_range == "90d":
            start_date = datetime.now() - timedelta(days=90)
        elif time_range == "1y":
            start_date = datetime.now() - timedelta(days=365)
        else:
            start_date = datetime.now() - timedelta(days=90)
        
        rows: List[AnalysisTable] = (
            _analyses_for_user(db, current_user)
            .filter(AnalysisTable.timestamp >= start_date)
            .order_by(AnalysisTable.timestamp.asc())
            .all()
        )

        now = datetime.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        confidence_scores: List[float] = [r.confidence_score for r in rows if r.confidence_score is not None]
        avg_confidence = (sum(confidence_scores) / len(confidence_scores)) if confidence_scores else 0.0

        critical_findings = 0
        high_findings = 0
        medium_findings = 0
        low_findings = 0

        monthly_analyses: Dict[str, int] = {}
        monthly_severity: Dict[str, Dict[str, int]] = {}
        monthly_confidence: Dict[str, List[float]] = {}

        threat_counts: Dict[str, int] = {}
        component_findings: Dict[str, int] = {}

        for r in rows:
            ts = r.timestamp or now
            m = _month_key(ts)

            monthly_analyses[m] = monthly_analyses.get(m, 0) + 1

            if r.confidence_score is not None:
                monthly_confidence.setdefault(m, []).append(r.confidence_score)

            findings = r.findings or []
            if not isinstance(findings, list):
                findings = []

            for f in findings:
                if not isinstance(f, dict):
                    continue

                monthly_severity.setdefault(m, {"critical": 0, "high": 0, "medium": 0, "low": 0})

                if _is_critical_finding(f):
                    critical_findings += 1
                    monthly_severity[m]["critical"] += 1
                elif _is_high_finding(f):
                    high_findings += 1
                    monthly_severity[m]["high"] += 1
                elif f.get("severity") == "medium" or f.get("priority") == "P2":
                    medium_findings += 1
                    monthly_severity[m]["medium"] += 1
                else:
                    low_findings += 1
                    monthly_severity[m]["low"] += 1

                component = f.get("component")
                if component:
                    component_findings[component] = component_findings.get(component, 0) + 1

            threats = r.threats or []
            if isinstance(threats, list):
                for t in threats:
                    if not isinstance(t, dict):
                        continue
                    category = t.get("category")
                    if category:
                        threat_counts[category] = threat_counts.get(category, 0) + 1

        months = sorted(set(list(monthly_analyses.keys())), key=_month_sort_key)

        monthly_analyses_list = [{"month": m, "count": monthly_analyses.get(m, 0)} for m in months]
        finding_severity_trend = [
            {
                "month": m,
                "critical": monthly_severity.get(m, {}).get("critical", 0),
                "high": monthly_severity.get(m, {}).get("high", 0),
                "medium": monthly_severity.get(m, {}).get("medium", 0),
                "low": monthly_severity.get(m, {}).get("low", 0),
            }
            for m in months
        ]
        confidence_trend = [
            {
                "month": m,
                "avg_confidence": (
                    sum(monthly_confidence.get(m, [])) / len(monthly_confidence.get(m, []))
                    if monthly_confidence.get(m)
                    else 0.0
                ),
            }
            for m in months
        ]

        total_threats = sum(threat_counts.values())
        top_threats = [
            {
                "category": k,
                "count": v,
                "percentage": (v / total_threats * 100.0) if total_threats else 0.0,
            }
            for k, v in sorted(threat_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
        ]

        component_risk = [
            {
                "component": name,
                "risk_score": min(10.0, 1.0 + (count / 2.0)),
                "findings_count": count,
            }
            for name, count in sorted(component_findings.items(), key=lambda kv: kv[1], reverse=True)[:10]
        ]

        analyses_this_month = (
            _analyses_for_user(db, current_user)
            .filter(AnalysisTable.timestamp >= month_start)
            .count()
        )

        total_analyses = _analyses_for_user(db, current_user).count()

        return {
            "total_analyses": total_analyses,
            "analyses_this_month": analyses_this_month,
            "avg_confidence_score": avg_confidence,
            "critical_findings": critical_findings,
            "high_findings": high_findings,
            "medium_findings": medium_findings,
            "low_findings": low_findings,
            "trends": {
                "monthly_analyses": monthly_analyses_list,
                "finding_severity_trend": finding_severity_trend,
                "confidence_trend": confidence_trend,
            },
            "top_threats": top_threats,
            "component_risk": component_risk,
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch metrics: {str(e)}")

@router.get("/trends")
async def get_security_trends(
    metric_type: str = Query("analyses", description="Type of trend: analyses, findings, confidence"),
    time_range: str = Query("90d", description="Time range: 30d, 90d, 1y"),
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """Get specific security trends"""
    try:
        # For now, return the same shape as /metrics by selecting the relevant portion.
        metrics = await get_security_metrics(
            time_range=time_range, db=db, current_user=current_user
        )
        trends = metrics.get("trends", {})

        if metric_type == "analyses":
            trend = [
                {
                    "date": t["month"],
                    "value": t["count"],
                }
                for t in trends.get("monthly_analyses", [])
            ]
            return {
                "trend": trend,
                "summary": {
                    "total": metrics.get("total_analyses", 0),
                },
            }
        if metric_type == "findings":
            trend = [
                {
                    "date": t["month"],
                    "critical": t.get("critical", 0),
                    "high": t.get("high", 0),
                    "medium": t.get("medium", 0),
                    "low": t.get("low", 0),
                }
                for t in trends.get("finding_severity_trend", [])
            ]
            return {
                "trend": trend,
                "summary": {
                    "total_findings": (
                        metrics.get("critical_findings", 0)
                        + metrics.get("high_findings", 0)
                        + metrics.get("medium_findings", 0)
                        + metrics.get("low_findings", 0)
                    ),
                },
            }
        if metric_type == "confidence":
            trend = [
                {
                    "date": t["month"],
                    "value": t.get("avg_confidence", 0.0),
                }
                for t in trends.get("confidence_trend", [])
            ]
            return {
                "trend": trend,
                "summary": {
                    "average_confidence": metrics.get("avg_confidence_score", 0.0),
                },
            }

        raise HTTPException(status_code=400, detail="Invalid metric type")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch trends: {str(e)}")
