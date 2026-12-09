from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Company, User
from app.models.performance import (
    CoachingAlert,
    CoachingRecord,
    EmployeeGoal,
    EmployeeScorecard,
    GuestFeedback,
    PeerFeedback,
    PerformanceCycle,
    RecognitionRecord,
    RoleKPI,
)
from app.services.performance_analytics import (
    build_performance_analytics,
    build_performance_labor_roi,
    build_performance_talent_pipeline,
)
from app.services.performance_anomaly import (
    MetricComparison,
    PerformanceAnomalyDetector,
    simulated_comparison,
)
from app.services.performance import (
    PerformanceCalculator,
    UnsupportedPerformanceKPI,
)
from app.utils.guards import (
    CompanyCeoContext,
    OutletManagerContext,
    StaffContext,
    company_ceo_context,
    outlet_manager_context,
    staff_context,
)
from app.utils.auth_system import require_super_admin


router = APIRouter(tags=["Performance Management"])


class GoalCreatePayload(BaseModel):
    user_id: int = Field(gt=0)
    title: str = Field(min_length=2, max_length=200)
    target_value: Decimal = Field(gt=0)
    deadline: date | None = None
    description: str | None = Field(default=None, max_length=2000)


class CoachingCreatePayload(BaseModel):
    user_id: int = Field(gt=0)
    feedback_type: Literal["positive", "constructive"]
    notes: str = Field(min_length=2, max_length=5000)
    follow_up_date: date | None = None


class RoleKPIPayload(BaseModel):
    role_name: str = Field(min_length=1, max_length=80)
    kpi_name: str = Field(min_length=1, max_length=120)
    weight_percentage: Decimal = Field(gt=0, le=100)
    target_value: Decimal = Field(gt=0)
    unit: str = Field(min_length=1, max_length=40)


class PerformanceCyclePayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    start_date: date
    end_date: date


class SimulateAnomalyPayload(BaseModel):
    user_id: int = Field(gt=0)
    metric_name: Literal["splh", "cplh"] = "splh"
    drop_percentage: Decimal = Field(default=Decimal("18"), gt=15, le=100)


def _role_name(user: User) -> str:
    return (user.staff_role or user.role or "").strip()


def _current_cycle(
    db: Session,
    *,
    company_id: int,
    outlet_id: int,
    role_name: str,
    on_date: date,
) -> PerformanceCycle | None:
    candidates = (
        db.query(PerformanceCycle)
        .filter(
            PerformanceCycle.company_id == company_id,
            PerformanceCycle.status == "active",
            PerformanceCycle.start_date <= on_date,
            PerformanceCycle.end_date >= on_date,
            or_(
                PerformanceCycle.outlet_id.is_(None),
                PerformanceCycle.outlet_id == outlet_id,
            ),
            or_(
                PerformanceCycle.role_name.is_(None),
                func.lower(PerformanceCycle.role_name) == role_name.casefold(),
            ),
        )
        .all()
    )
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda cycle: (
            cycle.outlet_id is not None,
            cycle.role_name is not None,
            cycle.start_date,
            cycle.id,
        ),
    )


def _date_range(
    *,
    cycle: PerformanceCycle | None,
    start_date: date | None,
    end_date: date | None,
    today: date,
) -> tuple[date, date]:
    if start_date is None and end_date is None and cycle is not None:
        return cycle.start_date, cycle.end_date
    if end_date is None:
        end_date = today
    if start_date is None:
        start_date = end_date - timedelta(days=29)
    if start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="start_date must be on or before end_date",
        )
    return start_date, end_date


def _as_float(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _cycle_response(cycle: PerformanceCycle | None) -> dict[str, object] | None:
    if cycle is None:
        return None
    return {
        "id": cycle.id,
        "name": cycle.name,
        "start_date": cycle.start_date.isoformat(),
        "end_date": cycle.end_date.isoformat(),
        "status": cycle.status,
    }


def _goal_response(goal: EmployeeGoal) -> dict[str, object]:
    target = Decimal(goal.target_value)
    current = Decimal(goal.current_value)
    return {
        "id": goal.id,
        "title": goal.title,
        "description": goal.description,
        "target_value": float(target),
        "current_value": float(current),
        "progress_percentage": round(float(current / target * 100), 2),
        "deadline": goal.deadline.isoformat() if goal.deadline else None,
        "status": goal.status,
    }


def _calculation_response(calculation) -> dict[str, object]:
    return {
        "overall_score": _as_float(calculation.overall_score),
        "kpi_breakdown": [
            {
                **item,
                "weight_percentage": float(item["weight_percentage"]),
                "target_value": float(item["target_value"]),
                "actual_value": _as_float(item["actual_value"]),
                "contribution": _as_float(item["contribution"]),
            }
            for item in calculation.kpi_breakdown
        ],
    }


def _calculate_scorecard(
    calculator: PerformanceCalculator,
    *,
    user_id: int,
    company_id: int,
    outlet_id: int,
    role_name: str,
    cycle: PerformanceCycle,
):
    try:
        return calculator.calculate_scorecard(
            user_id=user_id,
            company_id=company_id,
            outlet_id=outlet_id,
            role_name=role_name,
            cycle=cycle,
        )
    except UnsupportedPerformanceKPI as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _score_for_period(
    calculator: PerformanceCalculator,
    *,
    user_id: int,
    company_id: int,
    outlet_id: int,
    role_name: str,
    start_date: date,
    end_date: date,
):
    cycle = PerformanceCycle(
        company_id=company_id,
        outlet_id=outlet_id,
        role_name=role_name,
        name="Performance trend window",
        start_date=start_date,
        end_date=end_date,
        status="active",
    )
    return _calculate_scorecard(
        calculator,
        user_id=user_id,
        company_id=company_id,
        outlet_id=outlet_id,
        role_name=role_name,
        cycle=cycle,
    )


def _goal_query(db: Session, context: StaffContext):
    return (
        db.query(EmployeeGoal)
        .filter(
            EmployeeGoal.company_id == context.company_id,
            EmployeeGoal.outlet_id == context.outlet_id,
            EmployeeGoal.user_id == context.user.id,
            func.lower(EmployeeGoal.role_name) == _role_name(context.user).casefold(),
        )
    )


@router.get("/staff/me/performance/dashboard")
def staff_performance_dashboard(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    today = date.today()
    role_name = _role_name(context.user)
    cycle = _current_cycle(
        db,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=role_name,
        on_date=today,
    )
    period_start, period_end = _date_range(
        cycle=cycle,
        start_date=start_date,
        end_date=end_date,
        today=today,
    )
    calculator = PerformanceCalculator(db)
    try:
        productivity = calculator.calculate_productivity(
            user_id=context.user.id,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            start_date=period_start,
            end_date=period_end,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    calculation_response = {"overall_score": None, "kpi_breakdown": []}
    if cycle is not None:
        calculation_response = _calculation_response(
            _calculate_scorecard(
                calculator,
                user_id=context.user.id,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
                role_name=role_name,
                cycle=cycle,
            )
        )

    active_goals = (
        _goal_query(db, context)
        .filter(EmployeeGoal.status.in_(("pending", "in_progress")))
        .order_by(EmployeeGoal.deadline.asc(), EmployeeGoal.id.asc())
        .all()
    )
    outlet_productivity = calculator.calculate_outlet_productivity(
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=role_name,
        start_date=period_start,
        end_date=period_end,
    )
    return {
        "period": {
            "start_date": period_start.isoformat(),
            "end_date": period_end.isoformat(),
        },
        "cycle": _cycle_response(cycle),
        "splh": _as_float(productivity.splh),
        "cplh": _as_float(productivity.cplh),
        "outlet_average": {
            "splh": _as_float(outlet_productivity.splh),
            "cplh": _as_float(outlet_productivity.cplh),
        },
        "overall_score": calculation_response["overall_score"],
        "active_goals": [_goal_response(goal) for goal in active_goals],
    }


@router.get("/staff/me/performance/scorecard")
def staff_performance_scorecard(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    role_name = _role_name(context.user)
    cycle = _current_cycle(
        db,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=role_name,
        on_date=date.today(),
    )
    if cycle is None:
        return {"cycle": None, "overall_score": None, "kpi_breakdown": []}

    calculation = _calculate_scorecard(
        PerformanceCalculator(db),
        user_id=context.user.id,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=role_name,
        cycle=cycle,
    )
    stored_scorecard = (
        db.query(EmployeeScorecard)
        .filter(
            EmployeeScorecard.company_id == context.company_id,
            EmployeeScorecard.outlet_id == context.outlet_id,
            EmployeeScorecard.user_id == context.user.id,
            EmployeeScorecard.cycle_id == cycle.id,
            func.lower(EmployeeScorecard.role_name) == role_name.casefold(),
        )
        .first()
    )
    return {
        "cycle": _cycle_response(cycle),
        **_calculation_response(calculation),
        "status": stored_scorecard.status if stored_scorecard else "draft",
        "manager_remarks": (
            stored_scorecard.manager_remarks if stored_scorecard else None
        ),
    }


@router.get("/staff/me/performance/goals")
def staff_performance_goals(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    goals = _goal_query(db, context).order_by(EmployeeGoal.id.desc()).all()
    return {"goals": [_goal_response(goal) for goal in goals]}


@router.get("/staff/me/performance/coaching")
def staff_performance_coaching(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    scope = (
        CoachingRecord.company_id == context.company_id,
        CoachingRecord.outlet_id == context.outlet_id,
        CoachingRecord.user_id == context.user.id,
        func.lower(CoachingRecord.role_name) == _role_name(context.user).casefold(),
    )
    coaching = (
        db.query(CoachingRecord)
        .filter(*scope)
        .order_by(CoachingRecord.date.desc(), CoachingRecord.id.desc())
        .all()
    )
    feedback = (
        db.query(PeerFeedback)
        .filter(
            PeerFeedback.company_id == context.company_id,
            PeerFeedback.outlet_id == context.outlet_id,
            PeerFeedback.user_id == context.user.id,
            func.lower(PeerFeedback.role_name) == _role_name(context.user).casefold(),
        )
        .order_by(PeerFeedback.date.desc(), PeerFeedback.id.desc())
        .all()
    )
    return {
        "coaching_records": [
            {
                "id": item.id,
                "manager_id": item.manager_id,
                "date": item.date.isoformat(),
                "feedback_type": item.feedback_type,
                "notes": item.notes,
                "follow_up_date": (
                    item.follow_up_date.isoformat() if item.follow_up_date else None
                ),
                "role_name": item.role_name,
            }
            for item in coaching
        ],
        "peer_feedback": [
            {
                "id": item.id,
                "given_by": item.given_by,
                "date": item.date.isoformat(),
                "feedback_text": item.feedback_text,
                "role_name": item.role_name,
            }
            for item in feedback
        ],
    }


@router.get("/staff/me/performance/recognition")
def staff_performance_recognition(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    records = (
        db.query(RecognitionRecord)
        .filter(
            RecognitionRecord.company_id == context.company_id,
            RecognitionRecord.outlet_id == context.outlet_id,
            RecognitionRecord.user_id == context.user.id,
            func.lower(RecognitionRecord.role_name)
            == _role_name(context.user).casefold(),
        )
        .order_by(RecognitionRecord.date.desc(), RecognitionRecord.id.desc())
        .all()
    )
    return {
        "recognition": [
            {
                "id": item.id,
                "badge_name": item.badge_name,
                "date": item.date.isoformat(),
                "reason": item.reason,
                "awarded_by": item.awarded_by,
            }
            for item in records
        ]
    }


@router.get("/staff/me/performance/guest-feedback")
def staff_performance_guest_feedback(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    today = date.today()
    start_date = today - timedelta(days=29)
    filters = (
        GuestFeedback.company_id == context.company_id,
        GuestFeedback.outlet_id == context.outlet_id,
        GuestFeedback.user_id == context.user.id,
        GuestFeedback.date >= start_date,
        GuestFeedback.date <= today,
    )
    count, average = (
        db.query(func.count(GuestFeedback.id), func.avg(GuestFeedback.csat_score))
        .filter(*filters)
        .one()
    )
    records = (
        db.query(GuestFeedback)
        .filter(*filters)
        .order_by(GuestFeedback.date.desc(), GuestFeedback.id.desc())
        .limit(8)
        .all()
    )
    return {
        "period": {"start_date": start_date.isoformat(), "end_date": today.isoformat()},
        "feedback_count": count,
        "average_csat": round(float(average), 2) if average is not None else None,
        "items": [
            {
                "id": item.id,
                "csat_score": item.csat_score,
                "comment": item.comment,
                "date": item.date.isoformat(),
            }
            for item in records
        ],
    }


@router.get("/manager/performance/team")
def manager_performance_team(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(User)
        .filter(
            User.company_id == context.company_id,
            User.outlet_id == context.outlet_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.lower(User.role).in_(("staff", "staffemployee")),
        )
        .order_by(User.id)
        .all()
    )
    today = date.today()
    period_end = end_date or today
    period_start = start_date or (period_end - timedelta(days=29))
    if period_start > period_end:
        raise HTTPException(
            status_code=422,
            detail="start_date must be on or before end_date",
        )
    calculator = PerformanceCalculator(db)
    team = []
    recent_start = today - timedelta(days=13)
    previous_start = today - timedelta(days=27)
    previous_end = today - timedelta(days=14)
    for user in staff:
        role_name = _role_name(user)
        cycle = _current_cycle(
            db,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            on_date=today,
        )
        try:
            productivity = calculator.calculate_productivity(
                user_id=user.id,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
                role_name=role_name,
                start_date=period_start,
                end_date=period_end,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        scorecard = None
        if cycle is not None:
            scorecard = _calculate_scorecard(
                calculator,
                user_id=user.id,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
                role_name=role_name,
                cycle=cycle,
            )
        recent_trend = _score_for_period(
            calculator,
            user_id=user.id,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            start_date=recent_start,
            end_date=today,
        )
        previous_trend = _score_for_period(
            calculator,
            user_id=user.id,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            start_date=previous_start,
            end_date=previous_end,
        )
        recent_productivity = calculator.calculate_productivity(
            user_id=user.id,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            start_date=recent_start,
            end_date=today,
        )
        previous_productivity = calculator.calculate_productivity(
            user_id=user.id,
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            role_name=role_name,
            start_date=previous_start,
            end_date=previous_end,
        )
        recent_score = recent_trend.overall_score
        previous_score = previous_trend.overall_score
        if recent_score is not None and previous_score is not None:
            performance_dropping = recent_score < previous_score
            trend_basis = "score"
            trend_change = recent_score - previous_score
        elif (
            recent_productivity.splh is not None
            and previous_productivity.splh is not None
        ):
            performance_dropping = (
                recent_productivity.splh < previous_productivity.splh
            )
            trend_basis = "splh"
            trend_change = recent_productivity.splh - previous_productivity.splh
        else:
            performance_dropping = None
            trend_basis = None
            trend_change = None
        team.append(
            {
                "user_id": user.id,
                "name": (
                    user.display_name
                    or " ".join(
                        part
                        for part in (user.first_name, user.last_name)
                        if part
                    )
                    or user.username
                ),
                "role_name": role_name,
                "cycle": _cycle_response(cycle),
                "splh": _as_float(productivity.splh),
                "cplh": _as_float(productivity.cplh),
                "overall_score": (
                    _as_float(scorecard.overall_score) if scorecard else None
                ),
                "performance_dropping": performance_dropping,
                "trend_basis": trend_basis,
                "trend_change": _as_float(trend_change),
                "recent_trend_score": _as_float(recent_score),
                "previous_trend_score": _as_float(previous_score),
            }
        )
    return {
        "outlet_id": context.outlet_id,
        "company_id": context.company_id,
        "period": {
            "start_date": period_start.isoformat(),
            "end_date": period_end.isoformat(),
        },
        "staff": team,
    }


def _manager_staff_target(
    db: Session,
    context: OutletManagerContext,
    user_id: int,
) -> User:
    staff = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.company_id == context.company_id,
            User.outlet_id == context.outlet_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.lower(User.role).in_(("staff", "staffemployee")),
        )
        .first()
    )
    if staff is None:
        raise HTTPException(status_code=404, detail="Active outlet staff member not found")
    return staff


@router.post("/manager/performance/goals", status_code=201)
def manager_create_performance_goal(
    payload: GoalCreatePayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = _manager_staff_target(db, context, payload.user_id)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Goal title is required")
    goal = EmployeeGoal(
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=_role_name(staff),
        user_id=staff.id,
        assigned_by=context.user.id,
        title=title,
        description=payload.description.strip() if payload.description else None,
        target_value=payload.target_value,
        current_value=Decimal("0"),
        deadline=payload.deadline,
        status="pending",
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return {"goal": _goal_response(goal)}


@router.post("/manager/performance/coaching", status_code=201)
def manager_create_performance_coaching(
    payload: CoachingCreatePayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = _manager_staff_target(db, context, payload.user_id)
    notes = payload.notes.strip()
    if not notes:
        raise HTTPException(status_code=422, detail="Coaching notes are required")
    record = CoachingRecord(
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        role_name=_role_name(staff),
        user_id=staff.id,
        manager_id=context.user.id,
        date=date.today(),
        feedback_type=payload.feedback_type,
        notes=notes,
        follow_up_date=payload.follow_up_date,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "coaching_record": {
            "id": record.id,
            "user_id": record.user_id,
            "date": record.date.isoformat(),
            "feedback_type": record.feedback_type,
            "notes": record.notes,
            "follow_up_date": (
                record.follow_up_date.isoformat() if record.follow_up_date else None
            ),
        }
    }


def _coaching_alert_response(alert: CoachingAlert, staff: User) -> dict[str, object]:
    return {
        "id": alert.id,
        "user_id": alert.user_id,
        "staff_name": staff.display_name or f"{staff.first_name} {staff.last_name}".strip(),
        "role_name": _role_name(staff),
        "metric_name": alert.metric_name,
        "drop_percentage": _as_float(Decimal(alert.drop_percentage)),
        "baseline_value": _as_float(Decimal(alert.baseline_value)),
        "recent_value": _as_float(Decimal(alert.recent_value)),
        "baseline_start_date": alert.baseline_start_date.isoformat(),
        "baseline_end_date": alert.baseline_end_date.isoformat(),
        "recent_start_date": alert.recent_start_date.isoformat(),
        "recent_end_date": alert.recent_end_date.isoformat(),
        "source": alert.source,
        "status": alert.status,
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
    }


def _store_coaching_alert(
    db: Session,
    *,
    context: OutletManagerContext,
    staff: User,
    comparison: MetricComparison,
    source: Literal["detected", "simulated"],
) -> CoachingAlert:
    if (
        comparison.drop_percentage is None
        or comparison.baseline_value is None
        or comparison.recent_value is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Anomaly comparison is missing valid productivity values",
        )
    alert = (
        db.query(CoachingAlert)
        .filter(
            CoachingAlert.company_id == context.company_id,
            CoachingAlert.outlet_id == context.outlet_id,
            CoachingAlert.user_id == staff.id,
            CoachingAlert.metric_name == comparison.metric_name,
            CoachingAlert.status == "pending",
        )
        .first()
    )
    if alert is None:
        alert = CoachingAlert(
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            user_id=staff.id,
            metric_name=comparison.metric_name,
            drop_percentage=comparison.drop_percentage,
            baseline_value=comparison.baseline_value,
            recent_value=comparison.recent_value,
            baseline_start_date=comparison.baseline_start_date,
            baseline_end_date=comparison.baseline_end_date,
            recent_start_date=comparison.recent_start_date,
            recent_end_date=comparison.recent_end_date,
            source=source,
            status="pending",
        )
        db.add(alert)
    else:
        alert.drop_percentage = comparison.drop_percentage
        alert.baseline_value = comparison.baseline_value
        alert.recent_value = comparison.recent_value
        alert.baseline_start_date = comparison.baseline_start_date
        alert.baseline_end_date = comparison.baseline_end_date
        alert.recent_start_date = comparison.recent_start_date
        alert.recent_end_date = comparison.recent_end_date
        alert.source = source
        alert.created_at = datetime.utcnow()
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/manager/performance/simulate-anomaly", status_code=201)
def manager_simulate_performance_anomaly(
    payload: SimulateAnomalyPayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = _manager_staff_target(db, context, payload.user_id)
    detector = PerformanceAnomalyDetector(db)
    observed = next(
        (
            comparison
            for comparison in detector.detect(
                user_id=staff.id,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
            )
            if comparison.metric_name == payload.metric_name
        ),
        None,
    )
    is_simulated = observed is None
    comparison = observed or simulated_comparison(
        metric_name=payload.metric_name,
        drop_percentage=payload.drop_percentage,
        observed=next(
            (
                item
                for item in detector.compare(
                    user_id=staff.id,
                    company_id=context.company_id,
                    outlet_id=context.outlet_id,
                )
                if item.metric_name == payload.metric_name
            ),
            None,
        ),
    )
    alert = _store_coaching_alert(
        db,
        context=context,
        staff=staff,
        comparison=comparison,
        source="simulated" if is_simulated else "detected",
    )
    return {"alert": _coaching_alert_response(alert, staff), "simulated": is_simulated}


@router.get("/manager/performance/alerts")
def manager_performance_alerts(
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    records = (
        db.query(CoachingAlert, User)
        .join(User, User.id == CoachingAlert.user_id)
        .filter(
            CoachingAlert.company_id == context.company_id,
            CoachingAlert.outlet_id == context.outlet_id,
            CoachingAlert.status == "pending",
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        )
        .order_by(CoachingAlert.drop_percentage.desc(), CoachingAlert.created_at.desc())
        .all()
    )
    return {
        "alerts": [
            _coaching_alert_response(alert, staff)
            for alert, staff in records
        ]
    }


@router.put("/manager/performance/alerts/{alert_id}/resolve")
def manager_resolve_performance_alert(
    alert_id: int,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(CoachingAlert)
        .filter(
            CoachingAlert.id == alert_id,
            CoachingAlert.company_id == context.company_id,
            CoachingAlert.outlet_id == context.outlet_id,
            CoachingAlert.status == "pending",
        )
        .first()
    )
    if alert is None:
        raise HTTPException(status_code=404, detail="Pending coaching alert not found")
    staff = db.query(User).filter(User.id == alert.user_id).first()
    if staff is None:
        raise HTTPException(status_code=404, detail="Alert staff member not found")
    alert.status = "resolved"
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = context.user.id
    db.commit()
    db.refresh(alert)
    return {"alert": _coaching_alert_response(alert, staff)}


def _company_kpis(db: Session, company_id: int) -> list[RoleKPI]:
    return (
        db.query(RoleKPI)
        .filter(RoleKPI.company_id == company_id, RoleKPI.outlet_id.is_(None))
        .order_by(func.lower(RoleKPI.role_name), RoleKPI.id)
        .all()
    )


def _kpi_response(kpi: RoleKPI) -> dict[str, object]:
    return {
        "id": kpi.id,
        "role_name": kpi.role_name,
        "kpi_name": kpi.kpi_name,
        "weight_percentage": float(kpi.weight_percentage),
        "target_value": float(kpi.target_value),
        "unit": kpi.unit,
    }


def _kpi_collection(db: Session, company_id: int) -> dict[str, object]:
    kpis = _company_kpis(db, company_id)
    roles = sorted({item.role_name for item in kpis}, key=str.casefold)
    return {
        "company_id": company_id,
        "roles": roles,
        "kpis": [_kpi_response(item) for item in kpis],
    }


def _save_role_kpi(
    db: Session,
    *,
    company_id: int,
    payload: RoleKPIPayload,
) -> dict[str, object]:
    role_name = payload.role_name.strip()
    kpi_name = payload.kpi_name.strip()
    unit = payload.unit.strip()
    if not role_name or not kpi_name or not unit:
        raise HTTPException(status_code=422, detail="Role, KPI name, and unit are required")

    role_kpis = (
        db.query(RoleKPI)
        .filter(
            RoleKPI.company_id == company_id,
            RoleKPI.outlet_id.is_(None),
            func.lower(RoleKPI.role_name) == role_name.casefold(),
        )
        .all()
    )
    existing = next(
        (item for item in role_kpis if item.kpi_name.casefold() == kpi_name.casefold()),
        None,
    )
    total_weight = sum(
        (
            Decimal(item.weight_percentage)
            for item in role_kpis
            if item is not existing
        ),
        Decimal("0"),
    ) + payload.weight_percentage
    if total_weight > Decimal("100"):
        raise HTTPException(
            status_code=422,
            detail=f"Role KPI weights cannot exceed 100% (current total would be {total_weight}%).",
        )

    if existing is None:
        existing = RoleKPI(
            company_id=company_id,
            outlet_id=None,
            role_name=role_name,
            kpi_name=kpi_name,
            weight_percentage=payload.weight_percentage,
            target_value=payload.target_value,
            unit=unit,
        )
        db.add(existing)
    else:
        existing.weight_percentage = payload.weight_percentage
        existing.target_value = payload.target_value
        existing.unit = unit
    db.commit()
    db.refresh(existing)
    return {
        "kpi": _kpi_response(existing),
        "total_weight_percentage": float(total_weight),
        "weights_complete": total_weight == Decimal("100"),
    }


def _company_cycles(db: Session, company_id: int) -> list[PerformanceCycle]:
    return (
        db.query(PerformanceCycle)
        .filter(
            PerformanceCycle.company_id == company_id,
            PerformanceCycle.outlet_id.is_(None),
            PerformanceCycle.role_name.is_(None),
        )
        .order_by(PerformanceCycle.start_date.desc(), PerformanceCycle.id.desc())
        .all()
    )


def _cycle_collection(db: Session, company_id: int) -> dict[str, object]:
    cycles = _company_cycles(db, company_id)
    today = date.today()
    current = next(
        (
            item for item in cycles
            if item.status == "active"
            and item.start_date <= today <= item.end_date
        ),
        None,
    )
    return {
        "company_id": company_id,
        "current_cycle": _cycle_response(current),
        "cycles": [_cycle_response(item) for item in cycles],
    }


def _create_company_cycle(
    db: Session,
    *,
    company_id: int,
    payload: PerformanceCyclePayload,
) -> dict[str, object]:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Cycle name is required")
    if payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=422,
            detail="end_date must be on or after start_date",
        )
    duplicate = (
        db.query(PerformanceCycle)
        .filter(
            PerformanceCycle.company_id == company_id,
            PerformanceCycle.outlet_id.is_(None),
            PerformanceCycle.role_name.is_(None),
            func.lower(PerformanceCycle.name) == name.casefold(),
        )
        .first()
    )
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="A cycle with this name already exists")
    cycle = PerformanceCycle(
        company_id=company_id,
        outlet_id=None,
        role_name=None,
        name=name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="active",
    )
    db.add(cycle)
    db.commit()
    db.refresh(cycle)
    return {"cycle": _cycle_response(cycle)}


def _super_company(db: Session, company_id: int) -> Company:
    company = (
        db.query(Company)
        .filter(
            Company.id == company_id,
            Company.is_active.is_(True),
            Company.is_deleted.is_(False),
        )
        .first()
    )
    if company is None:
        raise HTTPException(status_code=404, detail="Active company not found")
    return company


def _active_performance_company_ids(db: Session) -> list[int]:
    return [
        row[0]
        for row in db.query(Company.id)
        .filter(Company.is_active.is_(True), Company.is_deleted.is_(False))
        .order_by(Company.id)
        .all()
    ]


@router.get("/company-ceo/performance/analytics")
def company_ceo_performance_analytics(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return build_performance_analytics(
        db,
        [context.company_id],
        scope_level="company",
    )


@router.get("/company-ceo/performance/talent-pipeline")
def company_ceo_performance_talent_pipeline(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return build_performance_talent_pipeline(
        db,
        [context.company_id],
        scope_level="company",
    )


@router.get("/company-ceo/performance/labor-roi")
def company_ceo_performance_labor_roi(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return build_performance_labor_roi(
        db,
        [context.company_id],
        scope_level="company",
    )


@router.get(
    "/super-ceo/performance/analytics",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_analytics(db: Session = Depends(get_db)):
    return build_performance_analytics(
        db,
        _active_performance_company_ids(db),
        scope_level="group",
    )


@router.get(
    "/super-ceo/performance/talent-pipeline",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_talent_pipeline(db: Session = Depends(get_db)):
    return build_performance_talent_pipeline(
        db,
        _active_performance_company_ids(db),
        scope_level="group",
    )


@router.get(
    "/super-ceo/performance/labor-roi",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_labor_roi(db: Session = Depends(get_db)):
    return build_performance_labor_roi(
        db,
        _active_performance_company_ids(db),
        scope_level="group",
    )


@router.get("/company-ceo/performance/kpis")
def company_ceo_performance_kpis(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _kpi_collection(db, context.company_id)


@router.post("/company-ceo/performance/kpis")
def company_ceo_save_performance_kpi(
    payload: RoleKPIPayload,
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _save_role_kpi(db, company_id=context.company_id, payload=payload)


@router.get("/company-ceo/performance/cycles")
def company_ceo_performance_cycles(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _cycle_collection(db, context.company_id)


@router.post("/company-ceo/performance/cycles", status_code=201)
def company_ceo_create_performance_cycle(
    payload: PerformanceCyclePayload,
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _create_company_cycle(db, company_id=context.company_id, payload=payload)


@router.get(
    "/super-ceo/performance/companies",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_companies(db: Session = Depends(get_db)):
    companies = (
        db.query(Company)
        .filter(Company.is_active.is_(True), Company.is_deleted.is_(False))
        .order_by(Company.name)
        .all()
    )
    return {"companies": [{"id": item.id, "name": item.name} for item in companies]}


@router.get(
    "/super-ceo/performance/kpis",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_kpis(
    company_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    company = _super_company(db, company_id)
    return {**_kpi_collection(db, company.id), "company_name": company.name}


@router.post(
    "/super-ceo/performance/kpis",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_save_performance_kpi(
    payload: RoleKPIPayload,
    company_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    company = _super_company(db, company_id)
    return _save_role_kpi(db, company_id=company.id, payload=payload)


@router.get(
    "/super-ceo/performance/cycles",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_performance_cycles(
    company_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    company = _super_company(db, company_id)
    return {**_cycle_collection(db, company.id), "company_name": company.name}


@router.post(
    "/super-ceo/performance/cycles",
    status_code=201,
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_create_performance_cycle(
    payload: PerformanceCyclePayload,
    company_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    company = _super_company(db, company_id)
    return _create_company_cycle(db, company_id=company.id, payload=payload)
