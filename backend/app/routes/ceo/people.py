from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch
from app.models.hr import Attendance, StaffProfile
from app.models.payroll import PayrollRun
from app.utils.auth_system import auth_guard

router = APIRouter(
    prefix="/ceo/people",
    tags=["CEO People & Culture"],
    dependencies=[Depends(auth_guard.require_role(["super_admin"]))],
)


def _table_reference_snapshot(db: Session) -> dict[str, Any]:
    StaffEmployee_count = int(db.query(func.count(StaffProfile.id)).scalar() or 0)
    payroll_run_count = int(db.query(func.count(PayrollRun.id)).scalar() or 0)
    attendance_count = int(db.query(func.count(Attendance.id)).scalar() or 0)
    branch_count = int(db.query(func.count(Branch.id)).scalar() or 0)
    return {
        "staff_profiles_count": StaffEmployee_count,
        "payroll_runs_count": payroll_run_count,
        "attendance_logs_count": attendance_count,
        "branches_count": branch_count,
        "generated_at": datetime.utcnow().isoformat(),
    }


def _ensure_branch_labels(db: Session, minimum: int, fallback: list[str]) -> list[str]:
    labels = [branch.name for branch in db.query(Branch).order_by(Branch.id.asc()).all()]
    for name in fallback:
        if name not in labels:
            labels.append(name)
    while len(labels) < minimum:
        labels.append(f"Branch {len(labels) + 1}")
    return labels[:minimum]


@router.get("/health-score")
def get_people_health_score(db: Session = Depends(get_db)):
    snapshot = _table_reference_snapshot(db)
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "score": None,
        "trend": None,
        "drivers": {},
        "monthly_trend": [],
        "benchmark": {},
        "table_reference": snapshot,
        "reason": "Engagement, attrition, and leadership scores have no approved data source.",
    }


@router.get("/talent-retention")
def get_people_talent_retention(db: Session = Depends(get_db)):
    profiles = db.query(StaffProfile).all()
    active = sum(1 for profile in profiles if profile.is_active)
    by_department: dict[str, int] = {}
    by_branch: dict[str, int] = {}
    for profile in profiles:
        department = profile.department or "Unassigned"
        by_department[department] = by_department.get(department, 0) + 1
        branch = db.query(Branch).filter(Branch.id == profile.branch_id).first()
        branch_name = branch.name if branch else "Unassigned"
        by_branch[branch_name] = by_branch.get(branch_name, 0) + 1
    return {
        "is_mock": False,
        "source_status": "complete" if profiles else "empty",
        "headcount": {
            "total": len(profiles),
            "active": active,
            "inactive": len(profiles) - active,
            "by_branch": [{"name": name, "count": count} for name, count in sorted(by_branch.items())],
            "by_department": [{"name": name, "count": count} for name, count in sorted(by_department.items())],
        },
        "attrition_retention": None,
        "hiring_velocity": None,
        "quality_of_hire": None,
        "open_positions": [],
        "table_reference": _table_reference_snapshot(db),
        "reason": "Retention, hiring velocity, quality-of-hire, and vacancy metrics require approved source tables.",
    }


@router.get("/engagement-culture")
def get_people_engagement_culture(db: Session = Depends(get_db)):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "enps": None,
        "engagement_index": None,
        "recognition_feed": [],
        "pulse_survey_results": [],
        "branch_effect": [],
        "table_reference": _table_reference_snapshot(db),
        "reason": "Engagement and pulse-survey source tables are not approved or available.",
    }


@router.get("/leadership-development")
def get_people_leadership_development(db: Session = Depends(get_db)):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "leadership_pipeline": [],
        "manager_effectiveness": [],
        "internal_promotion_rate_percent": None,
        "skills_gap_analysis": [],
        "hipo_talent_pool": [],
        "table_reference": _table_reference_snapshot(db),
        "reason": "Leadership assessments and promotion pipelines require approved HR assessment records.",
    }


@router.get("/workforce-productivity")
def get_people_workforce_productivity(db: Session = Depends(get_db)):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "revenue_per_employee": None,
        "total_workforce_cost": None,
        "workforce_cost_percent_of_revenue": None,
        "branch_cost_comparison": [],
        "labor_cost_forecast": [],
        "forecast_notes": "No approved financial/revenue model is available.",
        "table_reference": _table_reference_snapshot(db),
        "future_data_mapping": {
            "revenue_per_employee": "Revenue aggregates from finance/analytics tables divided by active headcount from StaffProfile.",
            "workforce_cost": "PayrollRun + payroll transactions + incentives/benefits from payroll subsystem.",
            "branch_cost_comparison": "Branch revenue vs payroll costs joined by branch_id across Branch and PayrollRun.",
            "labor_cost_forecast": "Forecast model using historical PayrollRun trends and planned hiring demand.",
        },
    }


@router.get("/dei")
def get_people_dei(db: Session = Depends(get_db)):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "workforce_demographics": {},
        "dei_scorecard": None,
        "pay_equity_analysis": [],
        "table_reference": _table_reference_snapshot(db),
        "reason": "Demographic and pay-equity data are restricted and no approved source is configured.",
    }


@router.get("/wow-features")
def get_people_wow_features(db: Session = Depends(get_db)):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "ceo_daily_pulse": None,
        "flight_risk_employees": [],
        "culture_heatmap": [],
        "default_what_if": None,
        "table_reference": _table_reference_snapshot(db),
        "future_data_mapping": {
            "flight_risk": "Tenure from StaffProfile + engagement proxies from attendance consistency and manager feedback.",
            "daily_pulse": "Diff engine over day-over-day KPI movements across people analytics endpoints.",
            "culture_heatmap": "Branch x Department engagement aggregate from pulse surveys and eNPS slices.",
            "what_if": "Compensation simulation over PayrollRun costs and attrition sensitivity model.",
        },
    }


@router.get("/what-if-simulator")
def get_people_what_if_simulation(
    role_name: str = Query(default="MRI Technologists"),
    salary_increase_percent: float = Query(default=10.0, ge=0, le=50),
    db: Session = Depends(get_db),
):
    return {
        "is_mock": False,
        "source_status": "unavailable",
        "input": None,
        "role_name": role_name.strip() or None,
        "salary_increase_percent": float(salary_increase_percent),
        "attrition_impact_percent": None,
        "workforce_cost_impact_percent": None,
        "estimated_monthly_cost_increase": None,
        "summary": "Compensation what-if simulation requires an approved payroll and sensitivity model.",
        "table_reference": _table_reference_snapshot(db),
    }
