from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from math import sqrt
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Branch, Company, User
from app.models.hr import EmployeeProfile
from app.models.performance import (
    CoachingRecord,
    DailyPerformanceSnapshot,
    EmployeeScorecard,
    PerformanceCycle,
)
from app.models.training import (
    CompetencyFramework,
    Course,
    EmployeeCompetency,
    TrainingProgress,
)


_HIGH_POTENTIAL_SCORE = 85
_TURNOVER_COST_PER_READY_EMPLOYEE_INR = 15000


def _outlet_id(user: User) -> int | None:
    return user.outlet_id or user.branch_id


def _staff_name(user: User) -> str:
    return user.display_name or f"{user.first_name} {user.last_name}".strip()


def _current_cycle(
    cycles: list[PerformanceCycle],
    *,
    company_id: int,
    outlet_id: int,
    role_name: str,
    on_date: date,
) -> PerformanceCycle | None:
    applicable = [
        cycle
        for cycle in cycles
        if cycle.company_id == company_id
        and cycle.status == "active"
        and cycle.start_date <= on_date <= cycle.end_date
        and cycle.outlet_id in (None, outlet_id)
        and (
            cycle.role_name is None
            or cycle.role_name.strip().casefold() == role_name.casefold()
        )
    ]
    return max(
        applicable,
        key=lambda cycle: (
            cycle.outlet_id is not None,
            cycle.role_name is not None,
            cycle.start_date,
            cycle.id,
        ),
        default=None,
    )


def _scope_data(db: Session, company_ids: list[int]) -> dict[str, Any]:
    companies = (
        db.query(Company)
        .filter(
            Company.id.in_(company_ids),
            Company.is_active.is_(True),
            Company.is_deleted.is_(False),
        )
        .order_by(Company.name, Company.id)
        .all()
        if company_ids
        else []
    )
    scoped_company_ids = [company.id for company in companies]
    outlets = (
        db.query(Branch)
        .filter(
            Branch.company_id.in_(scoped_company_ids),
            Branch.is_active.is_(True),
            Branch.is_deleted.is_(False),
        )
        .order_by(Branch.name, Branch.id)
        .all()
        if scoped_company_ids
        else []
    )
    outlet_ids = [outlet.id for outlet in outlets]
    staff = (
        db.query(User)
        .filter(
            User.company_id.in_(scoped_company_ids),
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id).in_(outlet_ids),
        )
        .order_by(User.id)
        .all()
        if outlet_ids
        else []
    )
    profiles = (
        db.query(EmployeeProfile)
        .filter(EmployeeProfile.user_id.in_([user.id for user in staff]))
        .all()
        if staff
        else []
    )
    cycles = (
        db.query(PerformanceCycle)
        .filter(
            PerformanceCycle.company_id.in_(scoped_company_ids),
            PerformanceCycle.status == "active",
        )
        .all()
        if scoped_company_ids
        else []
    )
    return {
        "companies": companies,
        "company_names": {company.id: company.name for company in companies},
        "outlets": outlets,
        "outlet_by_id": {outlet.id: outlet for outlet in outlets},
        "staff": staff,
        "staff_by_id": {user.id: user for user in staff},
        "profiles_by_user": {profile.user_id: profile for profile in profiles},
        "cycles": cycles,
        "company_ids": scoped_company_ids,
        "outlet_ids": outlet_ids,
    }


def _performance_records(
    db: Session,
    scope: dict[str, Any],
    *,
    today: date,
) -> tuple[dict[int, PerformanceCycle], dict[int, EmployeeScorecard]]:
    cycle_by_user: dict[int, PerformanceCycle] = {}
    for user in scope["staff"]:
        cycle = _current_cycle(
            scope["cycles"],
            company_id=user.company_id,
            outlet_id=_outlet_id(user) or 0,
            role_name=(user.staff_role or user.role or "").strip(),
            on_date=today,
        )
        if cycle is not None:
            cycle_by_user[user.id] = cycle
    cycle_ids = {cycle.id for cycle in cycle_by_user.values()}
    cards = (
        db.query(EmployeeScorecard)
        .filter(
            EmployeeScorecard.company_id.in_(scope["company_ids"]),
            EmployeeScorecard.cycle_id.in_(cycle_ids),
            EmployeeScorecard.user_id.in_(list(cycle_by_user)),
            EmployeeScorecard.overall_score.is_not(None),
        )
        .all()
        if cycle_ids
        else []
    )
    scorecard_by_user: dict[int, EmployeeScorecard] = {}
    cycles_by_user = {user_id: cycle.id for user_id, cycle in cycle_by_user.items()}
    for card in cards:
        user = scope["staff_by_id"].get(card.user_id)
        if (
            user is None
            or card.company_id != user.company_id
            or card.outlet_id != _outlet_id(user)
            or card.cycle_id != cycles_by_user.get(user.id)
        ):
            continue
        scorecard_by_user[card.user_id] = card
    return cycle_by_user, scorecard_by_user


def _productivity_by_user(
    db: Session,
    scope: dict[str, Any],
    *,
    start_date: date,
    end_date: date,
) -> dict[int, dict[str, float | None]]:
    if not scope["staff"]:
        return {}
    rows = (
        db.query(
            DailyPerformanceSnapshot.user_id,
            func.sum(DailyPerformanceSnapshot.sales_handled),
            func.sum(DailyPerformanceSnapshot.covers_handled),
            func.sum(DailyPerformanceSnapshot.hours_worked),
        )
        .filter(
            DailyPerformanceSnapshot.company_id.in_(scope["company_ids"]),
            DailyPerformanceSnapshot.outlet_id.in_(scope["outlet_ids"]),
            DailyPerformanceSnapshot.user_id.in_(
                [user.id for user in scope["staff"]]
            ),
            DailyPerformanceSnapshot.date >= start_date,
            DailyPerformanceSnapshot.date <= end_date,
        )
        .group_by(DailyPerformanceSnapshot.user_id)
        .all()
    )
    result: dict[int, dict[str, float | None]] = {}
    for user_id, sales, covers, hours in rows:
        hours_value = float(hours or 0)
        result[user_id] = {
            "splh": round(float(sales or 0) / hours_value, 2) if hours_value else None,
            "cplh": round(float(covers or 0) / hours_value, 2) if hours_value else None,
        }
    return result


def _average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _staff_row(
    user: User,
    scope: dict[str, Any],
    scorecard: EmployeeScorecard | None,
    productivity: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    outlet = scope["outlet_by_id"].get(_outlet_id(user))
    result: dict[str, Any] = {
        "user_id": user.id,
        "staff_name": _staff_name(user),
        "role_name": (user.staff_role or user.role or "").strip(),
        "company_id": user.company_id,
        "company_name": scope["company_names"].get(user.company_id),
        "outlet_id": outlet.id if outlet else None,
        "outlet_name": outlet.name if outlet else None,
        "performance_score": (
            round(float(scorecard.overall_score), 2) if scorecard else None
        ),
        "cycle_name": (
            scope["cycle_by_user"][user.id].name
            if user.id in scope["cycle_by_user"]
            else None
        ),
    }
    if productivity is not None:
        result.update(productivity)
    return result


def _average_outlet_metric(
    staff: list[User],
    metrics: dict[int, dict[str, float | None]],
    key: str,
) -> float | None:
    return _average(
        [
            float(metrics[user.id][key])
            for user in staff
            if user.id in metrics and metrics[user.id][key] is not None
        ]
    )


def build_performance_analytics(
    db: Session,
    company_ids: list[int],
    *,
    scope_level: str,
    today: date | None = None,
) -> dict[str, Any]:
    today = today or date.today()
    scope = _scope_data(db, company_ids)
    cycle_by_user, scorecard_by_user = _performance_records(db, scope, today=today)
    scope["cycle_by_user"] = cycle_by_user
    productivity = _productivity_by_user(
        db,
        scope,
        start_date=today - timedelta(days=29),
        end_date=today,
    )
    staff_by_outlet: dict[int, list[User]] = defaultdict(list)
    for user in scope["staff"]:
        outlet_id = _outlet_id(user)
        if outlet_id is not None:
            staff_by_outlet[outlet_id].append(user)

    outlets = []
    for outlet in scope["outlets"]:
        outlet_staff = staff_by_outlet.get(outlet.id, [])
        scores = [
            float(scorecard_by_user[user.id].overall_score)
            for user in outlet_staff
            if user.id in scorecard_by_user
        ]
        outlets.append(
            {
                "outlet_id": outlet.id,
                "outlet_name": outlet.name,
                "company_id": outlet.company_id,
                "company_name": scope["company_names"].get(outlet.company_id),
                "staff_count": len(outlet_staff),
                "avg_splh": _average_outlet_metric(outlet_staff, productivity, "splh"),
                "avg_cplh": _average_outlet_metric(outlet_staff, productivity, "cplh"),
                "avg_performance_score": _average(scores),
                "scorecard_count": len(scores),
            }
        )
    outlets.sort(
        key=lambda item: (
            item["avg_performance_score"] is None,
            -(item["avg_performance_score"] or 0),
            item["outlet_name"].casefold(),
        )
    )

    scored_users = [
        user for user in scope["staff"] if user.id in scorecard_by_user
    ]
    top_performers = sorted(
        scored_users,
        key=lambda user: (
            -float(scorecard_by_user[user.id].overall_score),
            _staff_name(user).casefold(),
        ),
    )[:5]
    bottom_performers = sorted(
        scored_users,
        key=lambda user: (
            float(scorecard_by_user[user.id].overall_score),
            _staff_name(user).casefold(),
        ),
    )[:5]

    department_scores: dict[str, list[float]] = defaultdict(list)
    for user in scored_users:
        profile = scope["profiles_by_user"].get(user.id)
        department = (profile.department if profile else None) or "Unassigned"
        department_scores[department.strip() or "Unassigned"].append(
            float(scorecard_by_user[user.id].overall_score)
        )
    department_averages = [
        {
            "department": department,
            "avg_performance_score": _average(scores),
            "scorecard_count": len(scores),
        }
        for department, scores in sorted(
            department_scores.items(), key=lambda item: item[0].casefold()
        )
    ]

    return {
        "scope": {
            "level": scope_level,
            "company_count": len(scope["company_ids"]),
            "company_names": [company.name for company in scope["companies"]],
        },
        "period": {
            "start_date": (today - timedelta(days=29)).isoformat(),
            "end_date": today.isoformat(),
            "performance_cycle": "Current active cycle",
        },
        "outlet_comparison": outlets,
        "top_performers": [
            _staff_row(user, scope, scorecard_by_user[user.id], productivity.get(user.id))
            for user in top_performers
        ],
        "bottom_performers": [
            _staff_row(user, scope, scorecard_by_user[user.id], productivity.get(user.id))
            for user in bottom_performers
        ],
        "department_averages": department_averages,
        "summary": {
            "outlet_count": len(outlets),
            "staff_count": len(scope["staff"]),
            "scored_staff_count": len(scored_users),
            "avg_performance_score": _average(
                [
                    float(scorecard_by_user[user.id].overall_score)
                    for user in scored_users
                ]
            ),
        },
    }


def build_performance_talent_pipeline(
    db: Session,
    company_ids: list[int],
    *,
    scope_level: str,
    today: date | None = None,
) -> dict[str, Any]:
    today = today or date.today()
    scope = _scope_data(db, company_ids)
    cycle_by_user, scorecard_by_user = _performance_records(db, scope, today=today)
    scope["cycle_by_user"] = cycle_by_user

    frameworks = (
        db.query(CompetencyFramework)
        .filter(
            CompetencyFramework.company_id.in_(scope["company_ids"]),
            (CompetencyFramework.outlet_id.is_(None))
            | CompetencyFramework.outlet_id.in_(scope["outlet_ids"]),
        )
        .all()
        if scope["company_ids"]
        else []
    )
    competencies = (
        db.query(EmployeeCompetency)
        .filter(
            EmployeeCompetency.company_id.in_(scope["company_ids"]),
            EmployeeCompetency.user_id.in_(
                [user.id for user in scope["staff"]]
            ),
        )
        .all()
        if scope["company_ids"] and scope["staff"]
        else []
    )
    competency_by_user = {
        (item.company_id, item.user_id, item.skill_name.casefold()): item
        for item in competencies
    }
    courses = (
        db.query(Course)
        .filter(
            Course.company_id.in_(scope["company_ids"]),
            Course.is_mandatory.is_(True),
            (Course.outlet_id.is_(None)) | Course.outlet_id.in_(scope["outlet_ids"]),
        )
        .all()
        if scope["company_ids"]
        else []
    )
    completed_progress = (
        db.query(
            TrainingProgress.company_id,
            TrainingProgress.user_id,
            TrainingProgress.course_id,
        )
        .filter(
            TrainingProgress.company_id.in_(scope["company_ids"]),
            TrainingProgress.user_id.in_(
                [user.id for user in scope["staff"]]
            ),
        )
        .distinct()
        .all()
        if scope["company_ids"] and scope["staff"]
        else []
    )
    completed_pairs = {
        (company_id, user_id, course_id)
        for company_id, user_id, course_id in completed_progress
    }

    def applicable(rows, *, company_id: int, outlet_id: int, role_name: str):
        matching = [
            row
            for row in rows
            if row.company_id == company_id
            and row.role_name.strip().casefold() == role_name.casefold()
            and row.outlet_id in (None, outlet_id)
        ]
        return sorted(
            matching,
            key=lambda row: (row.outlet_id is not None, row.id),
            reverse=True,
        )

    ready_items: list[dict[str, Any]] = []
    manager_targets: set[str] = set()
    for user in scope["staff"]:
        scorecard = scorecard_by_user.get(user.id)
        if scorecard is None or float(scorecard.overall_score) < _HIGH_POTENTIAL_SCORE:
            continue
        outlet_id = _outlet_id(user)
        if outlet_id is None:
            continue
        current_role = (user.staff_role or "").strip()
        if not current_role:
            continue
        current_frameworks = applicable(
            frameworks,
            company_id=user.company_id,
            outlet_id=outlet_id,
            role_name=current_role,
        )
        next_roles = sorted(
            {
                framework.next_role_name.strip()
                for framework in current_frameworks
                if framework.next_role_name and framework.next_role_name.strip()
            },
            key=str.casefold,
        )
        for next_role in next_roles:
            if "manager" in next_role.casefold():
                manager_targets.add(next_role)
            target_frameworks = applicable(
                frameworks,
                company_id=user.company_id,
                outlet_id=outlet_id,
                role_name=next_role,
            )
            target_framework_by_skill = {}
            for framework in sorted(
                target_frameworks,
                key=lambda row: row.outlet_id is not None,
            ):
                target_framework_by_skill[framework.skill_name.casefold()] = framework
            required_skill_names = {
                skill.strip().casefold()
                for framework in current_frameworks
                if framework.next_role_name
                and framework.next_role_name.strip().casefold()
                == next_role.casefold()
                for skill in framework.required_competencies or []
                if isinstance(skill, str) and skill.strip()
            }
            if not required_skill_names:
                required_skill_names = set(target_framework_by_skill)
            if not required_skill_names:
                continue
            required_skills = [
                (name, target_framework_by_skill[name])
                for name in sorted(required_skill_names)
                if name in target_framework_by_skill
            ]
            if not required_skills:
                continue

            required_courses = [
                course
                for course in courses
                if course.company_id == user.company_id
                and course.outlet_id in (None, outlet_id)
                and (course.target_role or "All").strip().casefold()
                in {"all", next_role.casefold()}
            ]
            if not required_courses:
                continue
            met_skills = 0
            for skill_name, requirement in required_skills:
                competency = competency_by_user.get(
                    (user.company_id, user.id, skill_name)
                )
                if (
                    competency is not None
                    and competency.current_level >= requirement.required_level
                ):
                    met_skills += 1
            completed_courses = sum(
                (user.company_id, user.id, course.id) in completed_pairs
                for course in required_courses
            )
            if (
                met_skills != len(required_skills)
                or completed_courses != len(required_courses)
            ):
                continue
            outlet = scope["outlet_by_id"].get(outlet_id)
            ready_items.append(
                {
                    "user_id": user.id,
                    "staff_name": _staff_name(user),
                    "current_role": current_role,
                    "next_role": next_role,
                    "company_id": user.company_id,
                    "company_name": scope["company_names"].get(user.company_id),
                    "outlet_id": outlet_id,
                    "outlet_name": outlet.name if outlet else None,
                    "performance_score": round(float(scorecard.overall_score), 2),
                    "cycle_name": scope["cycle_by_user"][user.id].name,
                    "competencies_met": len(required_skills),
                    "required_competencies": len(required_skills),
                    "training_completed": completed_courses,
                    "required_training": len(required_courses),
                    "status": "ready",
                }
            )

    ready_items.sort(
        key=lambda item: (
            -item["performance_score"],
            item["staff_name"].casefold(),
        )
    )
    manager_roles = {
        role for role in manager_targets if "manager" in role.casefold()
    } or {"Manager"}
    ready_managers_by_outlet = {
        item["outlet_id"]
        for item in ready_items
        if any(item["next_role"].casefold() == role.casefold() for role in manager_roles)
    }
    succession_risks = [
        {
            "outlet_id": outlet.id,
            "outlet_name": outlet.name,
            "company_id": outlet.company_id,
            "company_name": scope["company_names"].get(outlet.company_id),
            "successor_role": sorted(manager_roles, key=str.casefold)[0],
            "ready_successor_count": 0,
            "risk_status": "no_ready_successor",
        }
        for outlet in scope["outlets"]
        if outlet.id not in ready_managers_by_outlet
    ]
    return {
        "scope": {
            "level": scope_level,
            "company_count": len(scope["company_ids"]),
        },
        "items": ready_items,
        "succession_risk_outlets": succession_risks,
        "summary": {
            "ready_count": len(ready_items),
            "outlets_at_succession_risk": len(succession_risks),
            "high_potential_score_threshold": _HIGH_POTENTIAL_SCORE,
        },
    }


def _pearson_correlation(first: list[float], second: list[float]) -> float | None:
    if len(first) < 2 or len(first) != len(second):
        return None
    first_mean = sum(first) / len(first)
    second_mean = sum(second) / len(second)
    first_variance = sum((value - first_mean) ** 2 for value in first)
    second_variance = sum((value - second_mean) ** 2 for value in second)
    if not first_variance or not second_variance:
        return None
    covariance = sum(
        (left - first_mean) * (right - second_mean)
        for left, right in zip(first, second)
    )
    return round(covariance / sqrt(first_variance * second_variance), 3)


def build_performance_labor_roi(
    db: Session,
    company_ids: list[int],
    *,
    scope_level: str,
    today: date | None = None,
) -> dict[str, Any]:
    today = today or date.today()
    scope = _scope_data(db, company_ids)
    if not scope["company_ids"]:
        return {
            "scope": {"level": scope_level, "company_count": 0},
            "splh_improvement_percentage": None,
            "estimated_turnover_cost_saved_inr": 0,
            "coaching_revenue_correlation": None,
            "status": "no_data",
        }

    current_period_start = today - timedelta(days=29)
    previous_period_start = today - timedelta(days=59)
    productivity_rows = (
        db.query(
            DailyPerformanceSnapshot.date,
            func.sum(DailyPerformanceSnapshot.sales_handled),
            func.sum(DailyPerformanceSnapshot.hours_worked),
        )
        .filter(
            DailyPerformanceSnapshot.company_id.in_(scope["company_ids"]),
            DailyPerformanceSnapshot.outlet_id.in_(scope["outlet_ids"]),
            DailyPerformanceSnapshot.date >= previous_period_start,
            DailyPerformanceSnapshot.date <= today,
        )
        .group_by(DailyPerformanceSnapshot.date)
        .all()
        if scope["outlet_ids"]
        else []
    )
    current_sales = current_hours = previous_sales = previous_hours = 0.0
    for snapshot_date, sales, hours in productivity_rows:
        if snapshot_date >= current_period_start:
            current_sales += float(sales or 0)
            current_hours += float(hours or 0)
        else:
            previous_sales += float(sales or 0)
            previous_hours += float(hours or 0)
    current_splh = current_sales / current_hours if current_hours else None
    previous_splh = previous_sales / previous_hours if previous_hours else None
    splh_improvement = (
        round((current_splh - previous_splh) * 100 / previous_splh, 2)
        if current_splh is not None and previous_splh
        else None
    )

    coaching_rows = (
        db.query(CoachingRecord.outlet_id, func.count(CoachingRecord.id))
        .filter(
            CoachingRecord.company_id.in_(scope["company_ids"]),
            CoachingRecord.outlet_id.in_(scope["outlet_ids"]),
            CoachingRecord.date >= today - timedelta(days=89),
            CoachingRecord.date <= today,
        )
        .group_by(CoachingRecord.outlet_id)
        .all()
        if scope["outlet_ids"]
        else []
    )
    snapshot_revenue = (
        db.query(
            DailyPerformanceSnapshot.outlet_id,
            func.sum(DailyPerformanceSnapshot.sales_handled),
        )
        .filter(
            DailyPerformanceSnapshot.company_id.in_(scope["company_ids"]),
            DailyPerformanceSnapshot.outlet_id.in_(scope["outlet_ids"]),
            DailyPerformanceSnapshot.date >= today - timedelta(days=89),
            DailyPerformanceSnapshot.date <= today,
        )
        .group_by(DailyPerformanceSnapshot.outlet_id)
        .all()
        if scope["outlet_ids"]
        else []
    )
    coaching_by_outlet = {outlet_id: int(count) for outlet_id, count in coaching_rows}
    revenue_by_outlet = {
        outlet_id: float(sales or 0) for outlet_id, sales in snapshot_revenue
    }
    correlation_outlets = [
        outlet_id
        for outlet_id in scope["outlet_ids"]
        if outlet_id in revenue_by_outlet
    ]
    coaching_revenue_correlation = (
        _pearson_correlation(
            [
                float(coaching_by_outlet.get(outlet_id, 0))
                for outlet_id in correlation_outlets
            ],
            [revenue_by_outlet[outlet_id] for outlet_id in correlation_outlets],
        )
        if len(correlation_outlets) >= 2
        else None
    )

    pipeline = build_performance_talent_pipeline(
        db,
        scope["company_ids"],
        scope_level=scope_level,
        today=today,
    )
    estimated_savings = (
        pipeline["summary"]["ready_count"] * _TURNOVER_COST_PER_READY_EMPLOYEE_INR
    )
    return {
        "scope": {
            "level": scope_level,
            "company_count": len(scope["company_ids"]),
        },
        "splh_improvement_percentage": splh_improvement,
        "current_period_splh": round(current_splh, 2) if current_splh is not None else None,
        "previous_period_splh": round(previous_splh, 2) if previous_splh is not None else None,
        "estimated_turnover_cost_saved_inr": estimated_savings,
        "turnover_savings_status": "illustrative_mock",
        "turnover_savings_basis": (
            f"₹{_TURNOVER_COST_PER_READY_EMPLOYEE_INR:,} modeled per promotion-ready employee; "
            "this is an estimate, not audited savings."
        ),
        "coaching_revenue_correlation": coaching_revenue_correlation,
        "coaching_revenue_correlation_status": (
            "measured_non_causal" if coaching_revenue_correlation is not None else "insufficient_data"
        ),
        "coaching_revenue_correlation_note": (
            "Pearson correlation across outlet coaching-session counts and recorded sales "
            "over the last 90 days for outlets with sales data; correlation does not establish causation."
        ),
    }
