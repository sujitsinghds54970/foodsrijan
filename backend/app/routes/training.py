from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import ceil
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, Company, User
from app.models.training import (
    Assessment,
    AssessmentResult,
    Badge,
    Certification,
    CompetencyFramework,
    Course,
    CourseCompetency,
    CourseModule,
    EmployeeCompetency,
    ProgramCourse,
    TrainingAssignment,
    TrainingAutomationRule,
    TrainingCategory,
    TrainingProgram,
    TrainingProgress,
    TrainingSession,
    UserBadge,
)
from app.utils.guards import (
    CompanyCeoContext,
    OutletManagerContext,
    StaffContext,
    company_ceo_context,
    outlet_manager_context,
    staff_context,
)
from app.utils.auth_system import (
    get_current_user,
    is_super_ceo_user,
    require_super_admin,
)


router = APIRouter(tags=["FoodSrijan Academy"])
_EXPIRING_WITHIN_DAYS = 30
_COURSE_COMPLETION_XP = 50
_XP_PER_LEVEL = 100
_ROLE_SUCCESSION = {
    "commis chef": "Chef",
    "chef": "Sous Chef",
    "sous chef": "Head Chef",
    "waiter": "Captain",
    "captain": "Restaurant Supervisor",
    "barista": "Senior Barista",
}


class CourseProgressPayload(BaseModel):
    module_id: int | None = Field(default=None, gt=0)


class TrainingAssignmentPayload(BaseModel):
    user_id: int | None = Field(default=None, gt=0)
    whole_outlet: bool = False
    course_id: int | None = Field(default=None, gt=0)
    program_id: int | None = Field(default=None, gt=0)
    due_date: date | None = None

    @model_validator(mode="after")
    def validate_assignment_target(self) -> TrainingAssignmentPayload:
        if self.whole_outlet == (self.user_id is not None):
            raise ValueError("Choose either one staff member or the entire outlet")
        if (self.course_id is None) == (self.program_id is None):
            raise ValueError("Choose exactly one course or training program")
        return self


class PracticalChecklistResult(BaseModel):
    label: str = Field(min_length=3, max_length=255)
    passed: bool


class PracticalSignoffPayload(BaseModel):
    user_id: int = Field(gt=0)
    skill_name: str = Field(min_length=2, max_length=120)
    checklist: list[PracticalChecklistResult] = Field(min_length=1, max_length=20)


@dataclass(frozen=True)
class TrainingAdminContext:
    user: User
    company: Company | None
    is_super_ceo: bool

    @property
    def company_id(self) -> int | None:
        return self.company.id if self.company is not None else None


class TrainingCoursePayload(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    category_name: str = Field(min_length=2, max_length=120)
    is_mandatory: bool = False
    target_role: str = Field(default="All", min_length=2, max_length=80)
    duration_minutes: int = Field(default=0, ge=0, le=100000)


class TrainingModulePayload(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    content_type: Literal["video", "pdf", "text"]
    content_url: str | None = Field(default=None, max_length=2048)


class TrainingProgramPayload(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    course_ids: list[int] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def ensure_unique_courses(self) -> TrainingProgramPayload:
        if len(set(self.course_ids)) != len(self.course_ids):
            raise ValueError("A course can only appear once in a program")
        return self


class TrainingAutomationRulePayload(BaseModel):
    role_name: str = Field(min_length=2, max_length=80)
    program_id: int = Field(gt=0)
    due_days: int = Field(default=30, ge=0, le=365)


class TrainingAutomationTriggerPayload(BaseModel):
    event: Literal["employee_joined"]
    user_id: int = Field(gt=0)
    role: str = Field(min_length=2, max_length=80)


def training_admin_context(
    company_id: int | None = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrainingAdminContext:
    if not current_user.is_active or getattr(current_user, "is_deleted", False):
        raise HTTPException(status_code=403, detail="Active training administrator access required")

    normalized_role = re.sub(r"[^a-z0-9]", "", (current_user.role or "").casefold())
    is_super_ceo = is_super_ceo_user(current_user)
    company_admin_roles = {
        "hr",
        "hrmanager",
        "humanresources",
        "departmenthead",
    }
    is_company_ceo = (
        normalized_role == "companyceo"
        and bool(getattr(current_user, "is_company_ceo", False))
    )
    is_company_admin = is_company_ceo or normalized_role in company_admin_roles

    if not is_super_ceo and not is_company_admin:
        raise HTTPException(
            status_code=403,
            detail="Company CEO, HR, Department Head, or Super CEO access required",
        )

    if is_super_ceo:
        if company_id is None:
            return TrainingAdminContext(
                user=current_user,
                company=None,
                is_super_ceo=True,
            )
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
        return TrainingAdminContext(
            user=current_user,
            company=company,
            is_super_ceo=True,
        )

    if not current_user.company_id:
        raise HTTPException(status_code=403, detail="No company assigned")
    if company_id is not None and company_id != current_user.company_id:
        raise HTTPException(status_code=403, detail="Company scope cannot be changed")
    company = (
        db.query(Company)
        .filter(
            Company.id == current_user.company_id,
            Company.is_active.is_(True),
            Company.is_deleted.is_(False),
        )
        .first()
    )
    if company is None:
        raise HTTPException(status_code=403, detail="The assigned company is not active")
    return TrainingAdminContext(
        user=current_user,
        company=company,
        is_super_ceo=False,
    )


def _require_training_admin_company(context: TrainingAdminContext) -> Company:
    if context.company is None:
        raise HTTPException(status_code=422, detail="Select a company before managing its Academy")
    return context.company


def _outlet_scope(model: Any, outlet_id: int):
    return or_(model.outlet_id.is_(None), model.outlet_id == outlet_id)


def _course_is_complete(
    db: Session,
    *,
    company_id: int,
    outlet_id: int,
    user_id: int,
    course_id: int,
    progress_rows: list[TrainingProgress] | None = None,
) -> bool:
    progress = progress_rows
    if progress is None:
        progress = (
            db.query(TrainingProgress)
            .filter(
                TrainingProgress.company_id == company_id,
                TrainingProgress.user_id == user_id,
                TrainingProgress.course_id == course_id,
            )
            .all()
        )
    if any(row.module_id is None for row in progress):
        return True

    modules = {
        row[0]
        for row in db.query(CourseModule.id)
        .join(Course, Course.id == CourseModule.course_id)
        .filter(
            Course.id == course_id,
            Course.company_id == company_id,
            _outlet_scope(Course, outlet_id),
        )
        .all()
    }
    if not modules:
        return False
    completed_modules = {row.module_id for row in progress if row.module_id is not None}
    return modules.issubset(completed_modules)


def _course_progress(
    db: Session,
    *,
    company_id: int,
    outlet_id: int,
    user_id: int,
    course: Course,
    progress_rows: list[TrainingProgress] | None = None,
) -> dict[str, Any]:
    modules = (
        db.query(CourseModule)
        .filter(CourseModule.course_id == course.id)
        .order_by(CourseModule.module_order, CourseModule.id)
        .all()
    )
    progress = progress_rows
    if progress is None:
        progress = (
            db.query(TrainingProgress)
            .filter(
                TrainingProgress.company_id == company_id,
                TrainingProgress.user_id == user_id,
                TrainingProgress.course_id == course.id,
            )
            .all()
        )
    completed_modules = {row.module_id for row in progress if row.module_id is not None}
    is_complete = _course_is_complete(
        db,
        company_id=company_id,
        outlet_id=outlet_id,
        user_id=user_id,
        course_id=course.id,
        progress_rows=progress,
    )
    if any(row.module_id is None for row in progress):
        completed_count = len(modules)
    else:
        completed_count = sum(module.id in completed_modules for module in modules)
    percent = 100 if is_complete else (
        round(completed_count * 100 / len(modules)) if modules else 0
    )
    return {
        "is_complete": is_complete,
        "completion_percent": percent,
        "completed_modules": completed_count,
        "total_modules": len(modules),
        "modules": [
            {
                "id": module.id,
                "title": module.title,
                "content_type": module.content_type,
                "content_url": module.content_url,
                "order": module.module_order,
                "completed": is_complete or module.id in completed_modules,
            }
            for module in modules
        ],
    }


def _effective_assignment_status(assignment: TrainingAssignment) -> str:
    if assignment.status != "completed" and assignment.due_date and assignment.due_date < date.today():
        return "overdue"
    return assignment.status


def _catalogue_courses(db: Session, context: StaffContext) -> list[Course]:
    role = (context.user.staff_role or "").strip().casefold()
    return (
        db.query(Course)
        .filter(
            Course.company_id == context.company_id,
            _outlet_scope(Course, context.outlet_id),
            or_(func.lower(Course.target_role) == "all", func.lower(Course.target_role) == role),
        )
        .order_by(Course.title, Course.id)
        .all()
    )


def _career_pathway(
    db: Session,
    context: StaffContext,
    frameworks: list[CompetencyFramework],
    employee_competencies: dict[str, EmployeeCompetency],
) -> dict[str, Any]:
    current_role = (context.user.staff_role or "").strip()
    current_role_frameworks = sorted(
        frameworks,
        key=lambda item: (
            (item.role_name or "").casefold() == "all",
            item.outlet_id is None,
            item.skill_name.casefold(),
        ),
    )
    next_role_name = next(
        (
            (item.next_role_name or "").strip()
            for item in current_role_frameworks
            if (item.next_role_name or "").strip()
        ),
        None,
    )
    if next_role_name is None:
        next_role_name = _ROLE_SUCCESSION.get(current_role.casefold())

    required_skill_names: list[str] = []
    if next_role_name:
        for framework in current_role_frameworks:
            if (framework.next_role_name or "").strip().casefold() != next_role_name.casefold():
                continue
            for skill_name in framework.required_competencies or []:
                if isinstance(skill_name, str) and skill_name.strip():
                    normalized = skill_name.strip()
                    if normalized.casefold() not in {name.casefold() for name in required_skill_names}:
                        required_skill_names.append(normalized)

    target_frameworks: list[CompetencyFramework] = []
    if next_role_name:
        target_frameworks = (
            db.query(CompetencyFramework)
            .filter(
                CompetencyFramework.company_id == context.company_id,
                _outlet_scope(CompetencyFramework, context.outlet_id),
                func.lower(CompetencyFramework.role_name) == next_role_name.casefold(),
            )
            .order_by(
                CompetencyFramework.outlet_id.is_(None),
                CompetencyFramework.skill_name,
            )
            .all()
        )
        if not required_skill_names:
            required_skill_names = [framework.skill_name for framework in target_frameworks]

    target_levels = {
        framework.skill_name.casefold(): framework.required_level
        for framework in reversed(target_frameworks)
    }
    current_levels = {
        framework.skill_name.casefold(): framework.required_level
        for framework in current_role_frameworks
    }
    skills = []
    for skill_name in required_skill_names:
        competency = employee_competencies.get(skill_name.casefold())
        current_level = competency.current_level if competency else 0
        required_level = target_levels.get(
            skill_name.casefold(),
            current_levels.get(skill_name.casefold(), 1),
        )
        skills.append(
            {
                "skill_name": skill_name,
                "current_level": current_level,
                "required_level": required_level,
                "complete": current_level >= required_level,
            }
        )

    completed_count = sum(skill["complete"] for skill in skills)
    total_count = len(skills)
    return {
        "current_role": current_role or None,
        "next_role_name": next_role_name,
        "completed_skills": completed_count,
        "required_skills": total_count,
        "progress_percent": round(completed_count * 100 / total_count) if total_count else 0,
        "is_configured": bool(total_count),
        "skills": skills,
    }


@router.get("/staff/me/training/catalogue")
def get_training_catalogue(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    courses = _catalogue_courses(db, context)
    categories = {
        row.id: row
        for row in db.query(TrainingCategory)
        .filter(
            TrainingCategory.company_id == context.company_id,
            _outlet_scope(TrainingCategory, context.outlet_id),
            TrainingCategory.id.in_([course.category_id for course in courses] or [-1]),
        )
        .all()
    }
    return {
        "items": [
            {
                "id": course.id,
                "title": course.title,
                "description": course.description,
                "duration_minutes": course.duration_minutes,
                "is_mandatory": course.is_mandatory,
                "content_url": course.content_url,
                "target_role": course.target_role,
                "category": (
                    {
                        "id": categories[course.category_id].id,
                        "name": categories[course.category_id].name,
                    }
                    if course.category_id in categories
                    else None
                ),
            }
            for course in courses
            if course.category_id in categories
        ]
    }


@router.get("/staff/me/training/certifications")
def get_my_training_certifications(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    certifications = (
        db.query(Certification)
        .filter(
            Certification.company_id == context.company_id,
            Certification.user_id == context.user.id,
        )
        .order_by(Certification.expiry_date.is_(None), Certification.expiry_date, Certification.id)
        .all()
    )
    today = date.today()
    return {
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "issued_date": item.issued_date.isoformat() if item.issued_date else None,
                "expiry_date": item.expiry_date.isoformat() if item.expiry_date else None,
                "certificate_url": item.certificate_url,
                "days_until_expiry": (
                    (item.expiry_date - today).days if item.expiry_date else None
                ),
            }
            for item in certifications
        ]
    }


@router.get("/staff/me/training/dashboard")
def get_my_training_dashboard(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    assignments = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.company_id == context.company_id,
            TrainingAssignment.outlet_id == context.outlet_id,
            TrainingAssignment.user_id == context.user.id,
        )
        .order_by(TrainingAssignment.due_date, TrainingAssignment.id)
        .all()
    )
    progress_rows = (
        db.query(TrainingProgress)
        .filter(
            TrainingProgress.company_id == context.company_id,
            TrainingProgress.user_id == context.user.id,
        )
        .all()
    )
    progress_by_course: dict[int, list[TrainingProgress]] = {}
    for row in progress_rows:
        progress_by_course.setdefault(row.course_id, []).append(row)

    assigned_courses = []
    for assignment in assignments:
        if assignment.course_id is not None:
            courses = (
                db.query(Course)
                .filter(
                    Course.id == assignment.course_id,
                    Course.company_id == context.company_id,
                    _outlet_scope(Course, context.outlet_id),
                )
                .all()
            )
        else:
            courses = (
                db.query(Course)
                .join(ProgramCourse, ProgramCourse.course_id == Course.id)
                .join(TrainingProgram, TrainingProgram.id == ProgramCourse.program_id)
                .filter(
                    TrainingProgram.id == assignment.program_id,
                    TrainingProgram.company_id == context.company_id,
                    _outlet_scope(TrainingProgram, context.outlet_id),
                    Course.company_id == context.company_id,
                    _outlet_scope(Course, context.outlet_id),
                )
                .order_by(ProgramCourse.sequence, Course.id)
                .all()
            )
        for course in courses:
            progress = _course_progress(
                db,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
                user_id=context.user.id,
                course=course,
                progress_rows=progress_by_course.get(course.id, []),
            )
            assigned_courses.append(
                {
                    "assignment_id": assignment.id,
                    "course_id": course.id,
                    "title": course.title,
                    "description": course.description,
                    "is_mandatory": course.is_mandatory,
                    "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
                    "status": (
                        "completed"
                        if progress["is_complete"]
                        else _effective_assignment_status(assignment)
                    ),
                    "completion_percent": progress["completion_percent"],
                    "modules": progress["modules"],
                }
            )

    total_courses = len(assigned_courses)
    completed_courses = sum(item["status"] == "completed" for item in assigned_courses)
    completion_percent = round(completed_courses * 100 / total_courses) if total_courses else 0
    today = date.today()
    certs = (
        db.query(Certification)
        .filter(
            Certification.company_id == context.company_id,
            Certification.user_id == context.user.id,
            Certification.expiry_date.is_not(None),
            Certification.expiry_date <= today + timedelta(days=_EXPIRING_WITHIN_DAYS),
        )
        .order_by(Certification.expiry_date, Certification.id)
        .all()
    )

    role = (context.user.staff_role or "").strip()
    frameworks = (
        db.query(CompetencyFramework)
        .filter(
            CompetencyFramework.company_id == context.company_id,
            _outlet_scope(CompetencyFramework, context.outlet_id),
            func.lower(CompetencyFramework.role_name).in_([role.casefold(), "all"]),
        )
        .order_by(CompetencyFramework.skill_name)
        .all()
    )
    employee_competencies = {
        row.skill_name.casefold(): row
        for row in db.query(EmployeeCompetency)
        .filter(
            EmployeeCompetency.company_id == context.company_id,
            EmployeeCompetency.user_id == context.user.id,
        )
        .all()
    }
    user = (
        db.query(User)
        .filter(User.id == context.user.id, User.company_id == context.company_id)
        .first()
    )
    xp_points = int(user.xp_points or 0) if user else 0
    earned_badges = (
        db.query(UserBadge, Badge)
        .join(Badge, Badge.id == UserBadge.badge_id)
        .filter(
            UserBadge.user_id == context.user.id,
            Badge.company_id == context.company_id,
        )
        .order_by(UserBadge.earned_at.desc(), UserBadge.id.desc())
        .all()
    )
    catalog = _catalogue_courses(db, context)
    catalog_by_id = {course.id: course for course in catalog}
    skill_gaps = []
    competency_matrix = []
    for framework in frameworks:
        competency = employee_competencies.get(framework.skill_name.casefold())
        current_level = competency.current_level if competency else 0
        gap = framework.required_level - current_level
        recommendations = []
        if gap > 0:
            recommended_ids = {
                row[0]
                for row in db.query(CourseCompetency.course_id)
                .join(Course, Course.id == CourseCompetency.course_id)
                .filter(
                    func.lower(CourseCompetency.skill_name) == framework.skill_name.casefold(),
                    Course.company_id == context.company_id,
                    _outlet_scope(Course, context.outlet_id),
                    Course.id.in_(list(catalog_by_id) or [-1]),
                )
                .all()
            }
            recommendations = [
                {"id": course.id, "title": course.title}
                for course in catalog
                if course.id in recommended_ids
            ]
            if not recommendations:
                recommendations = [
                    {"id": course.id, "title": course.title}
                    for course in catalog
                    if course.is_mandatory
                ]
        competency = {
            "skill_name": framework.skill_name,
            "required_level": framework.required_level,
            "current_level": current_level,
            "gap": max(gap, 0),
            "recommended_courses": recommendations,
        }
        competency_matrix.append(competency)
        if gap > 0:
            skill_gaps.append(competency)

    return {
        "assigned_courses": assigned_courses,
        "completion": {
            "completed": completed_courses,
            "total": total_courses,
            "percent": completion_percent,
        },
        "expiring_certifications": [
            {
                "id": item.id,
                "name": item.name,
                "expiry_date": item.expiry_date.isoformat(),
                "days_until_expiry": (item.expiry_date - today).days,
            }
            for item in certs
        ],
        "skill_gaps": skill_gaps,
        "competency_matrix": competency_matrix,
        "gamification": {
            "xp_points": xp_points,
            "level": xp_points // _XP_PER_LEVEL + 1,
            "level_name": f"Level {xp_points // _XP_PER_LEVEL + 1} Academy Learner",
            "badges": [
                {
                    "id": badge.id,
                    "name": badge.name,
                    "icon_url": badge.icon_url,
                    "earned_at": user_badge.earned_at.isoformat(),
                }
                for user_badge, badge in earned_badges
            ],
        },
        "career_pathway": _career_pathway(
            db,
            context,
            frameworks,
            employee_competencies,
        ),
    }


@router.get("/staff/me/training/leaderboard")
def get_training_leaderboard(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    outlet_staff = (
        db.query(User)
        .filter(
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
    )
    leaders = (
        outlet_staff
        .order_by(User.xp_points.desc(), User.display_name, User.first_name, User.id)
        .limit(5)
        .all()
    )
    current_user = (
        outlet_staff
        .filter(User.id == context.user.id)
        .first()
    )
    current_rank = None
    if current_user is not None:
        current_rank = (
            outlet_staff
            .filter(User.xp_points > current_user.xp_points)
            .count()
            + 1
        )
    return {
        "items": [
            {
                "rank": index,
                "user_id": user.id,
                "name": user.display_name or " ".join(
                    part for part in (user.first_name, user.last_name) if part
                ) or user.username,
                "role": user.staff_role,
                "xp_points": int(user.xp_points or 0),
                "is_current_user": user.id == context.user.id,
            }
            for index, user in enumerate(leaders, start=1)
        ],
        "current_user_rank": current_rank,
        "current_user_xp": int(current_user.xp_points or 0) if current_user else None,
    }


@router.get("/staff/me/training/calendar")
def get_my_training_calendar(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    eligible_course_ids = {course.id for course in _catalogue_courses(db, context)}
    assignments = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.company_id == context.company_id,
            TrainingAssignment.outlet_id == context.outlet_id,
            TrainingAssignment.user_id == context.user.id,
            TrainingAssignment.status != "completed",
        )
        .all()
    )
    eligible_course_ids.update(
        assignment.course_id for assignment in assignments if assignment.course_id is not None
    )
    program_ids = [assignment.program_id for assignment in assignments if assignment.program_id]
    if program_ids:
        program_course_ids = (
            db.query(ProgramCourse.course_id)
            .join(TrainingProgram, TrainingProgram.id == ProgramCourse.program_id)
            .filter(
                ProgramCourse.program_id.in_(program_ids),
                TrainingProgram.company_id == context.company_id,
                _outlet_scope(TrainingProgram, context.outlet_id),
            )
            .all()
        )
        eligible_course_ids.update(row[0] for row in program_course_ids)

    today = date.today()
    current_time = datetime.now().time().replace(second=0, microsecond=0)
    sessions = []
    if eligible_course_ids:
        sessions = (
            db.query(TrainingSession, Course)
            .join(Course, Course.id == TrainingSession.course_id)
            .filter(
                TrainingSession.company_id == context.company_id,
                TrainingSession.outlet_id == context.outlet_id,
                TrainingSession.session_date >= today,
                or_(
                    TrainingSession.session_date > today,
                    and_(
                        TrainingSession.session_date == today,
                        TrainingSession.start_time >= current_time,
                    ),
                ),
                TrainingSession.course_id.in_(eligible_course_ids),
                Course.company_id == context.company_id,
                _outlet_scope(Course, context.outlet_id),
            )
            .order_by(
                TrainingSession.session_date,
                TrainingSession.start_time,
                TrainingSession.id,
            )
            .all()
        )
    return {
        "items": [
            {
                "id": session.id,
                "course_id": course.id,
                "course_title": course.title,
                "trainer_name": session.trainer_name,
                "date": session.session_date.isoformat(),
                "start_time": session.start_time.isoformat(timespec="minutes"),
                "end_time": session.end_time.isoformat(timespec="minutes"),
                "location_or_link": session.location_or_link,
            }
            for session, course in sessions
        ]
    }


@router.post("/staff/me/training/courses/{course_id}/progress")
def complete_training_progress(
    course_id: int,
    payload: CourseProgressPayload,
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    course = (
        db.query(Course)
        .filter(
            Course.id == course_id,
            Course.company_id == context.company_id,
            _outlet_scope(Course, context.outlet_id),
        )
        .first()
    )
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    if payload.module_id is not None:
        module = (
            db.query(CourseModule)
            .filter(CourseModule.id == payload.module_id, CourseModule.course_id == course.id)
            .first()
        )
        if module is None:
            raise HTTPException(status_code=404, detail="Course module not found")

    assignments = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.company_id == context.company_id,
            TrainingAssignment.outlet_id == context.outlet_id,
            TrainingAssignment.user_id == context.user.id,
            TrainingAssignment.status != "completed",
        )
        .all()
    )
    assigned_directly = any(item.course_id == course.id for item in assignments)
    assigned_through_program = False
    program_ids = [item.program_id for item in assignments if item.program_id is not None]
    if program_ids:
        assigned_through_program = (
            db.query(ProgramCourse.program_id)
            .join(TrainingProgram, TrainingProgram.id == ProgramCourse.program_id)
            .filter(
                ProgramCourse.course_id == course.id,
                ProgramCourse.program_id.in_(program_ids),
                TrainingProgram.company_id == context.company_id,
                _outlet_scope(TrainingProgram, context.outlet_id),
            )
            .first()
            is not None
        )
    if not assigned_directly and not assigned_through_program:
        raise HTTPException(status_code=403, detail="Course is not assigned to this staff member")

    user = (
        db.query(User)
        .filter(
            User.id == context.user.id,
            User.company_id == context.company_id,
            User.is_deleted.is_(False),
        )
        .with_for_update()
        .first()
    )
    if user is None:
        raise HTTPException(status_code=403, detail="Staff account is not available")

    course_was_complete = _course_is_complete(
        db,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        user_id=context.user.id,
        course_id=course.id,
    )
    progress = (
        db.query(TrainingProgress)
        .filter(
            TrainingProgress.company_id == context.company_id,
            TrainingProgress.user_id == context.user.id,
            TrainingProgress.course_id == course.id,
            TrainingProgress.module_id == payload.module_id,
        )
        .first()
    )
    if progress is None:
        progress = TrainingProgress(
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            user_id=context.user.id,
            course_id=course.id,
            module_id=payload.module_id,
        )
        db.add(progress)

    db.flush()
    course_complete = _course_is_complete(
        db,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        user_id=context.user.id,
        course_id=course.id,
    )
    xp_awarded = 0
    if course_complete and not course_was_complete:
        user.xp_points = int(user.xp_points or 0) + _COURSE_COMPLETION_XP
        xp_awarded = _COURSE_COMPLETION_XP

    completed_program_ids: set[int] = set()
    for assignment in assignments:
        if assignment.course_id == course.id and course_complete:
            assignment.status = "completed"
        elif assignment.program_id is not None:
            program_course_ids = {
                row[0]
                for row in db.query(ProgramCourse.course_id)
                .join(TrainingProgram, TrainingProgram.id == ProgramCourse.program_id)
                .filter(
                    ProgramCourse.program_id == assignment.program_id,
                    TrainingProgram.company_id == context.company_id,
                    _outlet_scope(TrainingProgram, context.outlet_id),
                )
                .all()
            }
            if program_course_ids and all(
                _course_is_complete(
                    db,
                    company_id=context.company_id,
                    outlet_id=context.outlet_id,
                    user_id=context.user.id,
                    course_id=program_course_id,
                )
                for program_course_id in program_course_ids
            ):
                assignment.status = "completed"
                completed_program_ids.add(assignment.program_id)
            else:
                assignment.status = "in_progress"
        else:
            assignment.status = "in_progress"

    for program_id in completed_program_ids:
        program = (
            db.query(TrainingProgram)
            .filter(
                TrainingProgram.id == program_id,
                TrainingProgram.company_id == context.company_id,
                _outlet_scope(TrainingProgram, context.outlet_id),
            )
            .with_for_update()
            .first()
        )
        if program is None:
            continue
        badge = (
            db.query(Badge)
            .filter(
                Badge.company_id == context.company_id,
                Badge.program_id == program.id,
            )
            .first()
        )
        if badge is None:
            badge = Badge(
                company_id=context.company_id,
                program_id=program.id,
                name=f"{program.title} Graduate",
                criteria={"type": "program_completion", "program_id": program.id},
            )
            db.add(badge)
            db.flush()
        user_badge = (
            db.query(UserBadge)
            .filter(
                UserBadge.user_id == user.id,
                UserBadge.badge_id == badge.id,
            )
            .first()
        )
        if user_badge is None:
            db.add(UserBadge(user_id=user.id, badge_id=badge.id))

    db.commit()
    result = _course_progress(
        db,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        user_id=context.user.id,
        course=course,
    )
    return {
        "course_id": course.id,
        "completed": result["is_complete"],
        "completion_percent": result["completion_percent"],
        "completed_modules": result["completed_modules"],
        "total_modules": result["total_modules"],
        "xp_awarded": xp_awarded,
    }


@router.get("/manager/training/team-compliance")
def get_team_training_compliance(
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(User)
        .filter(
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
        .order_by(User.display_name, User.username)
        .all()
    )
    mandatory_courses = (
        db.query(Course)
        .filter(
            Course.company_id == context.company_id,
            _outlet_scope(Course, context.outlet_id),
            Course.is_mandatory.is_(True),
        )
        .order_by(Course.title, Course.id)
        .all()
    )
    available_courses = (
        db.query(Course)
        .filter(
            Course.company_id == context.company_id,
            _outlet_scope(Course, context.outlet_id),
        )
        .order_by(Course.title, Course.id)
        .all()
    )
    programs = (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.company_id == context.company_id,
            _outlet_scope(TrainingProgram, context.outlet_id),
        )
        .order_by(TrainingProgram.title, TrainingProgram.id)
        .all()
    )
    frameworks = (
        db.query(CompetencyFramework)
        .filter(
            CompetencyFramework.company_id == context.company_id,
            _outlet_scope(CompetencyFramework, context.outlet_id),
        )
        .order_by(
            CompetencyFramework.outlet_id.is_(None),
            CompetencyFramework.role_name,
            CompetencyFramework.skill_name,
        )
        .all()
    )
    today = date.today()
    expiry_cutoff = today + timedelta(days=_EXPIRING_WITHIN_DAYS)
    staff_rows = []
    skill_gap_groups: dict[tuple[str, str], dict[str, Any]] = {}
    expired_certification_count = 0
    expiring_certification_count = 0
    for user in staff:
        role = (user.staff_role or "").strip().casefold()
        applicable_courses = [
            course
            for course in mandatory_courses
            if (course.target_role or "All").strip().casefold() in {"all", role}
        ]
        progress_rows = (
            db.query(TrainingProgress)
            .filter(
                TrainingProgress.company_id == context.company_id,
                TrainingProgress.user_id == user.id,
            )
            .all()
        )
        progress_by_course: dict[int, list[TrainingProgress]] = {}
        for progress in progress_rows:
            progress_by_course.setdefault(progress.course_id, []).append(progress)
        course_rows = []
        for course in applicable_courses:
            complete = _course_is_complete(
                db,
                company_id=context.company_id,
                outlet_id=context.outlet_id,
                user_id=user.id,
                course_id=course.id,
                progress_rows=progress_by_course.get(course.id, []),
            )
            course_rows.append(
                {
                    "course_id": course.id,
                    "title": course.title,
                    "completed": complete,
                }
            )
        completed_count = sum(item["completed"] for item in course_rows)
        compliance_percent = (
            round(completed_count * 100 / len(course_rows)) if course_rows else 100
        )

        certifications = (
            db.query(Certification)
            .filter(
                Certification.company_id == context.company_id,
                Certification.user_id == user.id,
            )
            .order_by(Certification.expiry_date, Certification.id)
            .all()
        )
        serialized_certifications = []
        for certification in certifications:
            if certification.expiry_date is None or certification.expiry_date > expiry_cutoff:
                status_value = "valid"
            elif certification.expiry_date < today:
                status_value = "expired"
            else:
                status_value = "expiring"
            if status_value == "expired":
                expired_certification_count += 1
            elif status_value == "expiring":
                expiring_certification_count += 1
            serialized_certifications.append(
                {
                    "id": certification.id,
                    "name": certification.name,
                    "expiry_date": (
                        certification.expiry_date.isoformat()
                        if certification.expiry_date
                        else None
                    ),
                    "days_until_expiry": (
                        (certification.expiry_date - today).days
                        if certification.expiry_date
                        else None
                    ),
                    "status": status_value,
                }
            )
        expiring = [
            item for item in serialized_certifications if item["status"] != "valid"
        ]
        certification_status = (
            "expired"
            if any(item["status"] == "expired" for item in serialized_certifications)
            else "expiring"
            if any(item["status"] == "expiring" for item in serialized_certifications)
            else "valid"
            if serialized_certifications
            else "missing"
        )

        competencies = {
            item.skill_name.casefold(): item
            for item in db.query(EmployeeCompetency)
            .filter(
                EmployeeCompetency.company_id == context.company_id,
                EmployeeCompetency.user_id == user.id,
            )
            .all()
        }
        frameworks_by_skill: dict[str, CompetencyFramework] = {}
        for framework in frameworks:
            framework_role = framework.role_name.strip().casefold()
            if framework_role not in {"all", role}:
                continue
            key = framework.skill_name.casefold()
            current = frameworks_by_skill.get(key)
            specificity = (
                framework.outlet_id is not None,
                framework_role != "all",
            )
            current_specificity = (
                current.outlet_id is not None,
                current.role_name.strip().casefold() != "all",
            ) if current is not None else None
            if current is None or specificity > current_specificity:
                frameworks_by_skill[key] = framework
        for framework in frameworks_by_skill.values():
            competency = competencies.get(framework.skill_name.casefold())
            current_level = competency.current_level if competency else 0
            gap = framework.required_level - current_level
            if gap <= 0:
                continue
            key = (role or "all", framework.skill_name.casefold())
            group = skill_gap_groups.setdefault(
                key,
                {
                    "skill_name": framework.skill_name,
                    "role": user.staff_role or "Staff",
                    "required_level": framework.required_level,
                    "staff": [],
                },
            )
            group["staff"].append(
                {
                    "user_id": user.id,
                    "name": user.display_name
                    or f"{user.first_name} {user.last_name}".strip(),
                    "current_level": current_level,
                    "required_level": framework.required_level,
                    "gap": gap,
                }
            )

        earliest_expiry = min(
            (
                item.expiry_date
                for item in certifications
                if item.expiry_date is not None
            ),
            default=None,
        )
        staff_rows.append(
            {
                "user_id": user.id,
                "name": user.display_name or f"{user.first_name} {user.last_name}".strip(),
                "role": user.staff_role,
                "mandatory_courses": course_rows,
                "mandatory_completed": completed_count,
                "mandatory_total": len(course_rows),
                "compliance_percent": compliance_percent,
                "compliance_status": (
                    "compliant" if compliance_percent == 100 else "incomplete"
                ),
                "certification_status": certification_status,
                "certification_expiry_date": (
                    earliest_expiry.isoformat() if earliest_expiry else None
                ),
                "certifications": serialized_certifications,
                "expiring_certifications": expiring,
            }
        )

    skill_gaps = []
    available_course_ids = {course.id for course in available_courses}
    for (role, skill_key), group in skill_gap_groups.items():
        recommended_ids = {
            row[0]
            for row in db.query(CourseCompetency.course_id)
            .join(Course, Course.id == CourseCompetency.course_id)
            .filter(
                func.lower(CourseCompetency.skill_name) == skill_key,
                Course.company_id == context.company_id,
                _outlet_scope(Course, context.outlet_id),
            )
            .all()
            if row[0] in available_course_ids
        }
        recommended_courses = [
            {
                "id": course.id,
                "title": course.title,
                "is_mandatory": course.is_mandatory,
            }
            for course in available_courses
            if course.id in recommended_ids
            and (course.target_role or "All").strip().casefold() in {"all", role}
        ]
        skill_gaps.append(
            {
                "skill_name": group["skill_name"],
                "role": group["role"],
                "required_level": group["required_level"],
                "staff_count": len(group["staff"]),
                "staff": group["staff"],
                "recommended_courses": recommended_courses,
            }
        )
    skill_gaps.sort(key=lambda item: (-item["staff_count"], item["skill_name"]))

    return {
        "staff": staff_rows,
        "available_courses": [
            {
                "id": course.id,
                "title": course.title,
                "target_role": course.target_role,
                "is_mandatory": course.is_mandatory,
            }
            for course in available_courses
        ],
        "available_programs": [
            {"id": program.id, "title": program.title}
            for program in programs
        ],
        "skill_gaps": skill_gaps,
        "summary": {
            "staff_count": len(staff_rows),
            "mandatory_course_count": len(mandatory_courses),
            "compliant_staff_count": sum(
                item["compliance_status"] == "compliant" for item in staff_rows
            ),
            "expiring_certification_count": expiring_certification_count,
            "expired_certification_count": expired_certification_count,
            "skill_gap_count": sum(item["staff_count"] for item in skill_gaps),
        },
    }


@router.post("/manager/training/assign", status_code=201)
def assign_training(
    payload: TrainingAssignmentPayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    course = None
    program = None
    program_courses = []
    if payload.course_id is not None:
        course = (
            db.query(Course)
            .filter(
                Course.id == payload.course_id,
                Course.company_id == context.company_id,
                _outlet_scope(Course, context.outlet_id),
            )
            .first()
        )
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found in this outlet")
    else:
        program = (
            db.query(TrainingProgram)
            .filter(
                TrainingProgram.id == payload.program_id,
                TrainingProgram.company_id == context.company_id,
                _outlet_scope(TrainingProgram, context.outlet_id),
            )
            .first()
        )
        if program is None:
            raise HTTPException(
                status_code=404,
                detail="Training program not found in this outlet",
            )
        program_courses = (
            db.query(Course)
            .join(ProgramCourse, ProgramCourse.course_id == Course.id)
            .filter(
                ProgramCourse.program_id == program.id,
                Course.company_id == context.company_id,
                _outlet_scope(Course, context.outlet_id),
            )
            .order_by(ProgramCourse.sequence, Course.id)
            .all()
        )
        if not program_courses:
            raise HTTPException(status_code=409, detail="Training program has no available courses")

    staff_query = (
        db.query(User)
        .filter(
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
    )
    if not payload.whole_outlet:
        staff_query = staff_query.filter(User.id == payload.user_id)
    candidates = staff_query.order_by(User.display_name, User.username).all()
    if not payload.whole_outlet and not candidates:
        raise HTTPException(status_code=404, detail="Active staff member not found in this outlet")

    def role_is_eligible(user: User) -> bool:
        role = (user.staff_role or "").strip().casefold()
        target_courses = [course] if course is not None else program_courses
        return all(
            (item.target_role or "All").strip().casefold() in {"all", role}
            for item in target_courses
        )

    eligible_staff = [user for user in candidates if role_is_eligible(user)]
    if not eligible_staff:
        if payload.whole_outlet:
            raise HTTPException(
                status_code=409,
                detail="No active outlet staff match this course or program's target roles",
            )
        raise HTTPException(
            status_code=422,
            detail="This course or program does not target the selected staff member's role",
        )

    assignments = [
        TrainingAssignment(
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            user_id=user.id,
            course_id=course.id if course is not None else None,
            program_id=program.id if program is not None else None,
            assigned_by=context.user.id,
            due_date=payload.due_date,
            status="pending",
        )
        for user in eligible_staff
    ]
    db.add_all(assignments)
    db.commit()
    return {
        "assigned_count": len(assignments),
        "assignments": [
            {
                "id": assignment.id,
                "user_id": assignment.user_id,
                "course_id": assignment.course_id,
                "program_id": assignment.program_id,
                "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
                "status": assignment.status,
            }
            for assignment in assignments
        ],
    }


@router.post("/manager/training/practical-signoff")
def practical_signoff(
    payload: PracticalSignoffPayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(User)
        .filter(
            User.id == payload.user_id,
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
        .first()
    )
    if staff is None:
        raise HTTPException(status_code=404, detail="Active staff member not found in this outlet")

    framework = (
        db.query(CompetencyFramework)
        .filter(
            CompetencyFramework.company_id == context.company_id,
            _outlet_scope(CompetencyFramework, context.outlet_id),
            func.lower(CompetencyFramework.skill_name) == payload.skill_name.strip().casefold(),
            func.lower(CompetencyFramework.role_name).in_(
                [(staff.staff_role or "").strip().casefold(), "all"]
            ),
        )
        .order_by(CompetencyFramework.outlet_id.is_(None))
        .first()
    )
    passed_count = sum(item.passed for item in payload.checklist)
    assessed_level = max(1, ceil(5 * passed_count / len(payload.checklist)))
    required_level = framework.required_level if framework is not None else None
    signed_off = passed_count == len(payload.checklist) and (
        required_level is None or assessed_level >= required_level
    )
    skill_name = framework.skill_name if framework is not None else payload.skill_name.strip()
    competency = (
        db.query(EmployeeCompetency)
        .filter(
            EmployeeCompetency.company_id == context.company_id,
            EmployeeCompetency.user_id == staff.id,
            func.lower(EmployeeCompetency.skill_name) == skill_name.casefold(),
        )
        .first()
    )
    if competency is None:
        competency = EmployeeCompetency(
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            user_id=staff.id,
            skill_name=skill_name,
            current_level=assessed_level,
        )
        db.add(competency)
    competency.outlet_id = context.outlet_id
    competency.current_level = assessed_level
    competency.last_assessed_date = date.today()
    competency.assessed_by = context.user.id
    competency.assessment_checklist = [
        {"label": item.label.strip(), "passed": item.passed}
        for item in payload.checklist
    ]
    competency.is_signed_off = signed_off
    db.commit()
    db.refresh(competency)
    return {
        "staff_id": staff.id,
        "skill_name": competency.skill_name,
        "current_level": competency.current_level,
        "required_level": required_level,
        "signed_off": competency.is_signed_off,
        "last_assessed_date": (
            competency.last_assessed_date.isoformat()
            if competency.last_assessed_date
            else None
        ),
        "assessment_checklist": competency.assessment_checklist,
    }


def _training_snapshot(db: Session, company_ids: list[int]) -> dict[str, Any]:
    companies = (
        db.query(Company)
        .filter(
            Company.id.in_(company_ids),
            Company.is_active.is_(True),
            Company.is_deleted.is_(False),
        )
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
        .order_by(User.company_id, User.first_name, User.last_name, User.id)
        .all()
        if scoped_company_ids and outlet_ids
        else []
    )
    course_category_rows = (
        db.query(Course, TrainingCategory)
        .join(TrainingCategory, TrainingCategory.id == Course.category_id)
        .filter(
            Course.company_id.in_(scoped_company_ids),
            TrainingCategory.company_id == Course.company_id,
            or_(Course.outlet_id.is_(None), Course.outlet_id.in_(outlet_ids)),
            or_(
                TrainingCategory.outlet_id.is_(None),
                TrainingCategory.outlet_id.in_(outlet_ids),
            ),
        )
        .all()
        if scoped_company_ids
        else []
    )
    courses = [row[0] for row in course_category_rows]
    categories_by_id = {row[1].id: row[1] for row in course_category_rows}
    staff_ids = [user.id for user in staff]
    course_ids = [course.id for course in courses]
    module_ids_by_course: dict[int, set[int]] = defaultdict(set)
    if course_ids:
        for module_id, course_id in (
            db.query(CourseModule.id, CourseModule.course_id)
            .filter(CourseModule.course_id.in_(course_ids))
            .all()
        ):
            module_ids_by_course[course_id].add(module_id)

    progress_by_pair: dict[tuple[int, int], list[TrainingProgress]] = defaultdict(list)
    if staff_ids and course_ids:
        for progress in (
            db.query(TrainingProgress)
            .filter(
                TrainingProgress.company_id.in_(scoped_company_ids),
                TrainingProgress.user_id.in_(staff_ids),
                TrainingProgress.course_id.in_(course_ids),
            )
            .all()
        ):
            progress_by_pair[(progress.user_id, progress.course_id)].append(progress)

    completed_pairs: set[tuple[int, int]] = set()
    completed_at_by_pair: dict[tuple[int, int], Any] = {}
    for pair, progress_rows in progress_by_pair.items():
        course_id = pair[1]
        completed_module_ids = {
            row.module_id for row in progress_rows if row.module_id is not None
        }
        required_module_ids = module_ids_by_course.get(course_id, set())
        if any(row.module_id is None for row in progress_rows) or (
            required_module_ids
            and required_module_ids.issubset(completed_module_ids)
        ):
            completed_pairs.add(pair)
            completed_at_by_pair[pair] = max(
                row.completed_at for row in progress_rows
            )

    certifications_by_outlet: dict[int, list[Certification]] = defaultdict(list)
    certification_rows = (
        db.query(Certification, User)
        .join(User, User.id == Certification.user_id)
        .filter(
            Certification.company_id.in_(scoped_company_ids),
            User.id.in_(staff_ids),
            User.company_id == Certification.company_id,
        )
        .all()
        if scoped_company_ids and staff_ids
        else []
    )
    outlet_by_user = {
        user.id: user.outlet_id or user.branch_id
        for user in staff
    }
    for certification, user in certification_rows:
        outlet_id = outlet_by_user.get(user.id)
        if outlet_id is not None:
            certifications_by_outlet[outlet_id].append(certification)

    return {
        "companies": companies,
        "company_names": {company.id: company.name for company in companies},
        "company_ids": scoped_company_ids,
        "outlets": outlets,
        "outlet_names": {outlet.id: outlet.name for outlet in outlets},
        "outlet_ids": outlet_ids,
        "staff": staff,
        "staff_ids": staff_ids,
        "outlet_by_user": outlet_by_user,
        "courses": courses,
        "categories_by_id": categories_by_id,
        "progress_by_pair": progress_by_pair,
        "completed_pairs": completed_pairs,
        "completed_at_by_pair": completed_at_by_pair,
        "certifications_by_outlet": certifications_by_outlet,
        "certification_rows": certification_rows,
    }


def _certificate_status(expiry_date: date | None, today: date) -> str:
    if expiry_date is None:
        return "valid"
    if expiry_date < today:
        return "expired"
    if expiry_date <= today + timedelta(days=_EXPIRING_WITHIN_DAYS):
        return "expiring"
    return "valid"


def _category_certificate_match(certificate_name: str, category_name: str) -> bool:
    certificate_words = set(re.findall(r"[a-z0-9]+", certificate_name.casefold()))
    category_words = {
        word for word in re.findall(r"[a-z0-9]+", category_name.casefold()) if len(word) > 2
    }
    return bool(certificate_words.intersection(category_words))


def _build_training_heatmap(
    db: Session,
    company_ids: list[int],
    *,
    scope_level: str,
) -> dict[str, Any]:
    snapshot = _training_snapshot(db, company_ids)
    today = date.today()
    category_names: dict[str, str] = {}
    for course in snapshot["courses"]:
        category = snapshot["categories_by_id"].get(course.category_id)
        if course.is_mandatory and category is not None:
            category_names.setdefault(category.name.strip().casefold(), category.name.strip())
    category_keys = sorted(category_names, key=lambda key: category_names[key].casefold())
    outlet_staff: dict[int, list[User]] = defaultdict(list)
    for user in snapshot["staff"]:
        outlet_id = snapshot["outlet_by_user"].get(user.id)
        if outlet_id is not None:
            outlet_staff[outlet_id].append(user)

    outlet_rows = []
    at_risk_outlets = 0
    expiring_certification_count = 0
    expired_certification_count = 0
    for outlet in snapshot["outlets"]:
        certificates = snapshot["certifications_by_outlet"].get(outlet.id, [])
        expired_certificates = [
            item for item in certificates
            if _certificate_status(item.expiry_date, today) == "expired"
        ]
        expiring_certificates = [
            item for item in certificates
            if _certificate_status(item.expiry_date, today) == "expiring"
        ]
        expired_certification_count += len(expired_certificates)
        expiring_certification_count += len(expiring_certificates)
        cells = []
        for category_key in category_keys:
            category_name = category_names[category_key]
            category_courses = []
            for course in snapshot["courses"]:
                category = snapshot["categories_by_id"].get(course.category_id)
                if (
                    not course.is_mandatory
                    or category is None
                    or category.name.strip().casefold() != category_key
                    or course.company_id != outlet.company_id
                    or course.outlet_id not in {None, outlet.id}
                    or category.outlet_id not in {None, outlet.id}
                ):
                    continue
                category_courses.append(course)

            compliant_staff_count = 0
            non_compliant_staff_count = 0
            for user in outlet_staff.get(outlet.id, []):
                role = (user.staff_role or "").strip().casefold()
                applicable_courses = [
                    course for course in category_courses
                    if (course.target_role or "All").strip().casefold() in {"all", role}
                ]
                if not applicable_courses:
                    continue
                if all(
                    (user.id, course.id) in snapshot["completed_pairs"]
                    for course in applicable_courses
                ):
                    compliant_staff_count += 1
                else:
                    non_compliant_staff_count += 1

            staff_count = compliant_staff_count + non_compliant_staff_count
            completion_percent = (
                round(compliant_staff_count * 100 / staff_count, 1)
                if staff_count
                else None
            )
            expired_for_category = sum(
                _category_certificate_match(item.name, category_name)
                for item in expired_certificates
            )
            if expired_for_category or (
                completion_percent is not None and completion_percent < 75
            ):
                status_value = "critical"
            elif completion_percent is None:
                status_value = "no_data"
            elif completion_percent < 90:
                status_value = "warning"
            elif completion_percent < 100:
                status_value = "monitor"
            else:
                status_value = "compliant"
            cells.append(
                {
                    "category": category_name,
                    "compliant_staff_count": compliant_staff_count,
                    "non_compliant_staff_count": non_compliant_staff_count,
                    "staff_count": staff_count,
                    "completion_percent": completion_percent,
                    "expired_certification_count": expired_for_category,
                    "status": status_value,
                }
            )

        outlet_status = (
            "critical"
            if expired_certificates or any(cell["status"] == "critical" for cell in cells)
            else "warning"
            if any(cell["status"] == "warning" for cell in cells)
            else "clear"
        )
        if outlet_status != "clear":
            at_risk_outlets += 1
        outlet_rows.append(
            {
                "outlet_id": outlet.id,
                "outlet_name": outlet.name,
                "company_id": outlet.company_id,
                "company_name": snapshot["company_names"].get(outlet.company_id),
                "staff_count": len(outlet_staff.get(outlet.id, [])),
                "expired_certification_count": len(expired_certificates),
                "expiring_certification_count": len(expiring_certificates),
                "risk_status": outlet_status,
                "cells": cells,
            }
        )

    return {
        "scope": {
            "level": scope_level,
            "company_count": len(snapshot["company_ids"]),
        },
        "categories": [category_names[key] for key in category_keys],
        "outlets": outlet_rows,
        "summary": {
            "outlet_count": len(outlet_rows),
            "outlets_at_risk": at_risk_outlets,
            "expiring_certification_count": expiring_certification_count,
            "expired_certification_count": expired_certification_count,
            "total_expiring_certificates": expiring_certification_count,
        },
    }


def _build_talent_pipeline(snapshot: dict[str, Any], db: Session) -> dict[str, Any]:
    if not snapshot["company_ids"] or not snapshot["staff_ids"]:
        return {"items": [], "summary": {"ready_count": 0, "in_training_count": 0}}

    frameworks = (
        db.query(CompetencyFramework)
        .filter(
            CompetencyFramework.company_id.in_(snapshot["company_ids"]),
            or_(
                CompetencyFramework.outlet_id.is_(None),
                CompetencyFramework.outlet_id.in_(snapshot["outlet_ids"]),
            ),
        )
        .all()
    )
    competencies = (
        db.query(EmployeeCompetency)
        .filter(
            EmployeeCompetency.company_id.in_(snapshot["company_ids"]),
            EmployeeCompetency.user_id.in_(snapshot["staff_ids"]),
        )
        .all()
    )
    competencies_by_user: dict[int, dict[str, EmployeeCompetency]] = defaultdict(dict)
    for competency in competencies:
        competencies_by_user[competency.user_id][competency.skill_name.casefold()] = competency

    program_rows = (
        db.query(ProgramCourse.program_id, ProgramCourse.course_id)
        .join(TrainingProgram, TrainingProgram.id == ProgramCourse.program_id)
        .join(Course, Course.id == ProgramCourse.course_id)
        .filter(
            TrainingProgram.company_id.in_(snapshot["company_ids"]),
            Course.company_id == TrainingProgram.company_id,
            or_(
                TrainingProgram.outlet_id.is_(None),
                TrainingProgram.outlet_id.in_(snapshot["outlet_ids"]),
            ),
            or_(Course.outlet_id.is_(None), Course.outlet_id.in_(snapshot["outlet_ids"])),
        )
        .all()
    )
    courses_by_program: dict[int, set[int]] = defaultdict(set)
    for program_id, course_id in program_rows:
        courses_by_program[program_id].add(course_id)
    assignments = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.company_id.in_(snapshot["company_ids"]),
            TrainingAssignment.user_id.in_(snapshot["staff_ids"]),
        )
        .all()
    )
    assignments_by_user: dict[int, list[TrainingAssignment]] = defaultdict(list)
    for assignment in assignments:
        assignments_by_user[assignment.user_id].append(assignment)

    pipeline = []
    for user in snapshot["staff"]:
        current_role = (user.staff_role or "").strip()
        next_role = _ROLE_SUCCESSION.get(current_role.casefold())
        if not next_role:
            continue
        outlet_id = snapshot["outlet_by_user"].get(user.id)
        role_frameworks: dict[str, CompetencyFramework] = {}
        for framework in frameworks:
            if (
                framework.company_id != user.company_id
                or framework.role_name.strip().casefold() != next_role.casefold()
                or framework.outlet_id not in {None, outlet_id}
            ):
                continue
            key = framework.skill_name.casefold()
            current = role_frameworks.get(key)
            if current is None or (
                current.outlet_id is None and framework.outlet_id is not None
            ):
                role_frameworks[key] = framework

        required_courses = [
            course for course in snapshot["courses"]
            if course.company_id == user.company_id
            and course.is_mandatory
            and course.outlet_id in {None, outlet_id}
            and snapshot["categories_by_id"][course.category_id].outlet_id in {None, outlet_id}
            and (course.target_role or "All").strip().casefold()
            in {"all", next_role.casefold()}
        ]
        if not role_frameworks and not required_courses:
            continue

        user_competencies = competencies_by_user.get(user.id, {})
        skill_met_count = sum(
            (
                user_competencies.get(framework.skill_name.casefold()) is not None
                and user_competencies[framework.skill_name.casefold()].current_level
                >= framework.required_level
            )
            for framework in role_frameworks.values()
        )
        course_completed_count = sum(
            (user.id, course.id) in snapshot["completed_pairs"]
            for course in required_courses
        )
        requirement_count = len(role_frameworks) + len(required_courses)
        completed_requirement_count = skill_met_count + course_completed_count
        readiness_percent = round(
            completed_requirement_count * 100 / requirement_count
        )
        ready = completed_requirement_count == requirement_count
        user_assignments = [
            item for item in assignments_by_user.get(user.id, [])
            if item.outlet_id == outlet_id
        ]
        assigned_course_ids = {
            item.course_id for item in user_assignments if item.course_id is not None
        }
        relevant_assignments = []
        required_course_ids = {course.id for course in required_courses}
        for assignment in user_assignments:
            course_ids = (
                {assignment.course_id}
                if assignment.course_id is not None
                else courses_by_program.get(assignment.program_id, set())
            )
            matching_courses = course_ids.intersection(required_course_ids)
            if matching_courses:
                assigned_course_ids.update(matching_courses)
                relevant_assignments.append(assignment)
        has_competency_evidence = any(
            framework.skill_name.casefold() in user_competencies
            for framework in role_frameworks.values()
        )
        has_course_evidence = any(
            (user.id, course_id) in snapshot["progress_by_pair"]
            or course_id in assigned_course_ids
            for course_id in required_course_ids
        )
        if not has_competency_evidence and not has_course_evidence:
            continue

        competency_percent = (
            round(skill_met_count * 100 / len(role_frameworks))
            if role_frameworks
            else 100
        )
        course_percent = (
            round(course_completed_count * 100 / len(required_courses))
            if required_courses
            else 100
        )
        readiness_days = None
        if ready and relevant_assignments:
            starts = [
                assignment.created_at
                for assignment in relevant_assignments
                if assignment.created_at is not None
            ]
            completions = [
                snapshot["completed_at_by_pair"].get((user.id, course_id))
                for course_id in required_course_ids
                if (user.id, course_id) in snapshot["completed_pairs"]
            ]
            completions = [item for item in completions if item is not None]
            if starts and completions:
                readiness_days = max(
                    0,
                    (max(completions).date() - min(starts).date()).days,
                )

        pipeline.append(
            {
                "user_id": user.id,
                "staff_name": user.display_name
                or f"{user.first_name} {user.last_name}".strip(),
                "current_role": current_role,
                "next_role": next_role,
                "company_id": user.company_id,
                "company_name": snapshot["company_names"].get(user.company_id),
                "outlet_id": outlet_id,
                "outlet_name": snapshot["outlet_names"].get(outlet_id),
                "readiness_percent": readiness_percent,
                "competency_percent": competency_percent,
                "training_percent": course_percent,
                "completed_prerequisite_count": completed_requirement_count,
                "total_prerequisite_count": requirement_count,
                "status": "ready" if ready else "in_training",
                "readiness_days": readiness_days,
            }
        )

    pipeline.sort(
        key=lambda item: (
            item["status"] != "ready",
            -item["readiness_percent"],
            item["staff_name"].casefold(),
        )
    )
    return {
        "items": pipeline,
        "summary": {
            "ready_count": sum(item["status"] == "ready" for item in pipeline),
            "in_training_count": sum(
                item["status"] == "in_training" for item in pipeline
            ),
        },
    }


def _active_company_ids(db: Session) -> list[int]:
    return [
        row[0]
        for row in db.query(Company.id)
        .filter(Company.is_active.is_(True), Company.is_deleted.is_(False))
        .order_by(Company.id)
        .all()
    ]


def _build_training_roi(
    db: Session,
    company_ids: list[int],
    *,
    scope_level: str,
) -> dict[str, Any]:
    snapshot = _training_snapshot(db, company_ids)
    mandatory_requirements = 0
    mandatory_completions = 0
    for user in snapshot["staff"]:
        outlet_id = snapshot["outlet_by_user"].get(user.id)
        role = (user.staff_role or "").strip().casefold()
        for course in snapshot["courses"]:
            category = snapshot["categories_by_id"][course.category_id]
            if (
                course.company_id != user.company_id
                or not course.is_mandatory
                or course.outlet_id not in {None, outlet_id}
                or category.outlet_id not in {None, outlet_id}
                or (course.target_role or "All").strip().casefold() not in {"all", role}
            ):
                continue
            mandatory_requirements += 1
            mandatory_completions += (
                (user.id, course.id) in snapshot["completed_pairs"]
            )

    assessment_rows = []
    if snapshot["staff_ids"] and snapshot["company_ids"]:
        assessment_rows = (
            db.query(AssessmentResult.passed)
            .join(Assessment, Assessment.id == AssessmentResult.assessment_id)
            .join(Course, Course.id == Assessment.course_id)
            .filter(
                AssessmentResult.company_id.in_(snapshot["company_ids"]),
                AssessmentResult.user_id.in_(snapshot["staff_ids"]),
                Assessment.company_id == AssessmentResult.company_id,
                Course.company_id == Assessment.company_id,
            )
            .all()
        )
    assessment_attempts = len(assessment_rows)
    passed_attempts = sum(bool(row[0]) for row in assessment_rows)
    completed_training_minutes = sum(
        (course.duration_minutes or 0)
        for course in snapshot["courses"]
        for completed_pair in snapshot["completed_pairs"]
        if completed_pair[1] == course.id
    )
    pipeline = _build_talent_pipeline(snapshot, db)
    readiness_durations = [
        item["readiness_days"]
        for item in pipeline["items"]
        if item["status"] == "ready" and item["readiness_days"] is not None
    ]
    today = date.today()
    expired_certifications = sum(
        _certificate_status(row[0].expiry_date, today) == "expired"
        for row in snapshot["certification_rows"]
    )
    expiring_certifications = sum(
        _certificate_status(row[0].expiry_date, today) == "expiring"
        for row in snapshot["certification_rows"]
    )
    staff_count = len(snapshot["staff"])
    return {
        "scope": {
            "level": scope_level,
            "company_count": len(snapshot["company_ids"]),
        },
        "mandatory_completion_rate_percent": (
            round(mandatory_completions * 100 / mandatory_requirements, 1)
            if mandatory_requirements
            else None
        ),
        "mandatory_completed_count": mandatory_completions,
        "mandatory_requirement_count": mandatory_requirements,
        "assessment_pass_rate_percent": (
            round(passed_attempts * 100 / assessment_attempts, 1)
            if assessment_attempts
            else None
        ),
        "assessment_passed_count": passed_attempts,
        "assessment_attempt_count": assessment_attempts,
        "expired_certification_count": expired_certifications,
        "expiring_certification_count": expiring_certifications,
        "total_training_hours": round(completed_training_minutes / 60, 1),
        "average_time_to_readiness_days": (
            round(sum(readiness_durations) / len(readiness_durations), 1)
            if readiness_durations
            else None
        ),
        "average_training_cost_per_employee": 1500,
        "training_cost_per_employee_inr": 1500,
        "training_cost_status": "mocked",
        "food_waste_reduction_percentage": 12,
        "staff_count": staff_count,
        "operational_linkage": {
            "status": "mocked",
            "note": (
                "Illustrative estimate only: trained outlets are modeled with 12% lower "
                "food waste. Replace this with measured outlet data before making decisions."
            ),
        },
    }


def _super_ceo_training_scope(db: Session) -> list[int]:
    return _active_company_ids(db)


@router.get("/company-ceo/training/heatmap")
def company_ceo_training_heatmap(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _build_training_heatmap(
        db,
        [context.company_id],
        scope_level="company",
    )


@router.get("/company-ceo/training/roi-metrics")
def company_ceo_training_roi_metrics(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    return _build_training_roi(
        db,
        [context.company_id],
        scope_level="company",
    )


@router.get("/company-ceo/training/talent-pipeline")
def company_ceo_training_talent_pipeline(
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    snapshot = _training_snapshot(db, [context.company_id])
    return {
        "scope": {
            "level": "company",
            "company_count": len(snapshot["company_ids"]),
        },
        **_build_talent_pipeline(snapshot, db),
    }


@router.get(
    "/super-ceo/training/heatmap",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_training_heatmap(
    db: Session = Depends(get_db),
):
    return _build_training_heatmap(
        db,
        _super_ceo_training_scope(db),
        scope_level="group",
    )


@router.get(
    "/super-ceo/training/roi-metrics",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_training_roi_metrics(
    db: Session = Depends(get_db),
):
    return _build_training_roi(
        db,
        _super_ceo_training_scope(db),
        scope_level="group",
    )


@router.get(
    "/super-ceo/training/talent-pipeline",
    dependencies=[Depends(require_super_admin)],
)
def super_ceo_training_talent_pipeline(
    db: Session = Depends(get_db),
):
    snapshot = _training_snapshot(db, _super_ceo_training_scope(db))
    return {
        "scope": {
            "level": "group",
            "company_count": len(snapshot["company_ids"]),
        },
        **_build_talent_pipeline(snapshot, db),
    }


@router.get("/company-ceo/training/admin/catalogue")
def training_admin_catalogue(
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    companies = (
        db.query(Company)
        .filter(Company.is_active.is_(True), Company.is_deleted.is_(False))
        .order_by(Company.name, Company.id)
        .all()
        if context.is_super_ceo
        else ([context.company] if context.company is not None else [])
    )
    if context.company is None:
        return {
            "company": None,
            "companies": [{"id": item.id, "name": item.name} for item in companies],
            "categories": [],
            "courses": [],
            "programs": [],
            "automation_rules": [],
            "staff": [],
        }

    company = context.company
    categories = (
        db.query(TrainingCategory)
        .filter(
            TrainingCategory.company_id == company.id,
            TrainingCategory.outlet_id.is_(None),
        )
        .order_by(TrainingCategory.name, TrainingCategory.id)
        .all()
    )
    courses = (
        db.query(Course)
        .filter(
            Course.company_id == company.id,
            Course.outlet_id.is_(None),
        )
        .order_by(Course.title, Course.id)
        .all()
    )
    course_ids = [course.id for course in courses]
    modules_by_course: dict[int, list[CourseModule]] = defaultdict(list)
    if course_ids:
        for module in (
            db.query(CourseModule)
            .filter(CourseModule.course_id.in_(course_ids))
            .order_by(CourseModule.course_id, CourseModule.module_order, CourseModule.id)
            .all()
        ):
            modules_by_course[module.course_id].append(module)

    programs = (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.company_id == company.id,
            TrainingProgram.outlet_id.is_(None),
        )
        .order_by(TrainingProgram.title, TrainingProgram.id)
        .all()
    )
    program_ids = [program.id for program in programs]
    program_courses_by_program: dict[int, list[dict[str, Any]]] = defaultdict(list)
    if program_ids:
        for program_id, sequence, linked_course_id, title in (
            db.query(
                ProgramCourse.program_id,
                ProgramCourse.sequence,
                Course.id,
                Course.title,
            )
            .join(Course, Course.id == ProgramCourse.course_id)
            .filter(
                ProgramCourse.program_id.in_(program_ids),
                Course.company_id == company.id,
                Course.outlet_id.is_(None),
            )
            .order_by(ProgramCourse.program_id, ProgramCourse.sequence)
            .all()
        ):
            program_courses_by_program[program_id].append(
                {
                    "id": linked_course_id,
                    "title": title,
                    "sequence": sequence,
                }
            )

    program_names = {program.id: program.title for program in programs}
    rules = (
        db.query(TrainingAutomationRule)
        .filter(TrainingAutomationRule.company_id == company.id)
        .order_by(TrainingAutomationRule.role_name, TrainingAutomationRule.id)
        .all()
    )
    staff = (
        db.query(User)
        .join(Branch, Branch.id == func.coalesce(User.outlet_id, User.branch_id))
        .filter(
            User.company_id == company.id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            User.staff_role.is_not(None),
            func.length(func.trim(User.staff_role)) > 0,
            Branch.company_id == company.id,
            Branch.is_active.is_(True),
            Branch.is_deleted.is_(False),
        )
        .order_by(User.display_name, User.username, User.id)
        .all()
    )

    return {
        "company": {"id": company.id, "name": company.name},
        "companies": [{"id": item.id, "name": item.name} for item in companies],
        "categories": [
            {"id": category.id, "name": category.name, "description": category.description}
            for category in categories
        ],
        "courses": [
            {
                "id": course.id,
                "title": course.title,
                "description": course.description,
                "category_id": course.category_id,
                "category_name": next(
                    (
                        category.name
                        for category in categories
                        if category.id == course.category_id
                    ),
                    None,
                ),
                "is_mandatory": course.is_mandatory,
                "target_role": course.target_role,
                "duration_minutes": course.duration_minutes,
                "modules": [
                    {
                        "id": module.id,
                        "title": module.title,
                        "content_type": module.content_type,
                        "content_url": module.content_url,
                        "module_order": module.module_order,
                    }
                    for module in modules_by_course.get(course.id, [])
                ],
            }
            for course in courses
        ],
        "programs": [
            {
                "id": program.id,
                "title": program.title,
                "description": program.description,
                "courses": program_courses_by_program.get(program.id, []),
            }
            for program in programs
        ],
        "automation_rules": [
            {
                "id": rule.id,
                "role_name": rule.role_name,
                "program_id": rule.program_id,
                "program_title": program_names.get(rule.program_id),
                "due_days": rule.due_days,
                "is_active": rule.is_active,
            }
            for rule in rules
        ],
        "staff": [
            {
                "id": user.id,
                "name": user.display_name
                or f"{user.first_name or ''} {user.last_name or ''}".strip()
                or user.username,
                "role": user.staff_role or "",
                "outlet_id": user.outlet_id or user.branch_id,
            }
            for user in staff
        ],
    }


@router.post("/company-ceo/training/courses", status_code=201)
def create_training_course(
    payload: TrainingCoursePayload,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    title = payload.title.strip()
    category_name = payload.category_name.strip()
    target_role = payload.target_role.strip()
    if not title or not category_name or not target_role:
        raise HTTPException(status_code=422, detail="Course title, category, and target role are required")

    category = (
        db.query(TrainingCategory)
        .filter(
            TrainingCategory.company_id == company.id,
            TrainingCategory.outlet_id.is_(None),
            func.lower(TrainingCategory.name) == category_name.casefold(),
        )
        .first()
    )
    if category is None:
        category = TrainingCategory(
            company_id=company.id,
            outlet_id=None,
            name=category_name,
        )
        db.add(category)
        db.flush()

    course = Course(
        company_id=company.id,
        outlet_id=None,
        category_id=category.id,
        title=title,
        description=payload.description.strip() if payload.description else None,
        duration_minutes=payload.duration_minutes,
        is_mandatory=payload.is_mandatory,
        target_role=target_role,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "category_id": category.id,
        "category_name": category.name,
        "is_mandatory": course.is_mandatory,
        "target_role": course.target_role,
        "duration_minutes": course.duration_minutes,
        "modules": [],
    }


@router.post("/company-ceo/training/courses/{course_id}/modules", status_code=201)
def add_training_course_module(
    course_id: int,
    payload: TrainingModulePayload,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    course = (
        db.query(Course)
        .filter(
            Course.id == course_id,
            Course.company_id == company.id,
            Course.outlet_id.is_(None),
        )
        .first()
    )
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found in this company")
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Module title is required")
    current_order = (
        db.query(func.max(CourseModule.module_order))
        .filter(CourseModule.course_id == course.id)
        .scalar()
    )
    module = CourseModule(
        course_id=course.id,
        title=title,
        content_type=payload.content_type,
        content_url=payload.content_url.strip() if payload.content_url else None,
        module_order=(current_order if current_order is not None else -1) + 1,
    )
    db.add(module)
    db.commit()
    db.refresh(module)
    return {
        "id": module.id,
        "course_id": course.id,
        "title": module.title,
        "content_type": module.content_type,
        "content_url": module.content_url,
        "module_order": module.module_order,
    }


@router.post("/company-ceo/training/programs", status_code=201)
def create_training_program(
    payload: TrainingProgramPayload,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Program title is required")
    courses = (
        db.query(Course)
        .filter(
            Course.id.in_(payload.course_ids),
            Course.company_id == company.id,
            Course.outlet_id.is_(None),
        )
        .all()
    )
    courses_by_id = {course.id: course for course in courses}
    if len(courses_by_id) != len(payload.course_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more courses were not found in this company",
        )

    program = TrainingProgram(
        company_id=company.id,
        outlet_id=None,
        title=title,
        description=payload.description.strip() if payload.description else None,
    )
    db.add(program)
    db.flush()
    db.add_all(
        ProgramCourse(
            program_id=program.id,
            course_id=course_id,
            sequence=sequence,
        )
        for sequence, course_id in enumerate(payload.course_ids, start=1)
    )
    db.commit()
    db.refresh(program)
    return {
        "id": program.id,
        "title": program.title,
        "description": program.description,
        "courses": [
            {
                "id": course_id,
                "title": courses_by_id[course_id].title,
                "sequence": sequence,
            }
            for sequence, course_id in enumerate(payload.course_ids, start=1)
        ],
    }


@router.post("/company-ceo/training/automation/rules", status_code=200)
def save_training_automation_rule(
    payload: TrainingAutomationRulePayload,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    role_name = payload.role_name.strip()
    if not role_name:
        raise HTTPException(status_code=422, detail="Role name is required")
    program = (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.id == payload.program_id,
            TrainingProgram.company_id == company.id,
            TrainingProgram.outlet_id.is_(None),
        )
        .first()
    )
    if program is None:
        raise HTTPException(status_code=404, detail="Program not found in this company")

    role_key = role_name.casefold()
    rule = (
        db.query(TrainingAutomationRule)
        .filter(
            TrainingAutomationRule.company_id == company.id,
            func.lower(TrainingAutomationRule.role_name) == role_key,
        )
        .first()
    )
    if rule is None:
        rule = TrainingAutomationRule(
            company_id=company.id,
            role_name=role_key,
            program_id=program.id,
            due_days=payload.due_days,
            is_active=True,
            created_by=context.user.id,
        )
        db.add(rule)
    else:
        rule.program_id = program.id
        rule.due_days = payload.due_days
        rule.is_active = True
    db.commit()
    db.refresh(rule)
    return {
        "id": rule.id,
        "role_name": rule.role_name,
        "program_id": rule.program_id,
        "program_title": program.title,
        "due_days": rule.due_days,
        "is_active": rule.is_active,
    }


@router.delete("/company-ceo/training/automation/rules/{rule_id}", status_code=204)
def delete_training_automation_rule(
    rule_id: int,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    rule = (
        db.query(TrainingAutomationRule)
        .filter(
            TrainingAutomationRule.id == rule_id,
            TrainingAutomationRule.company_id == company.id,
        )
        .first()
    )
    if rule is None:
        raise HTTPException(status_code=404, detail="Automation rule not found")
    db.delete(rule)
    db.commit()


@router.post("/company-ceo/training/automation/trigger")
def trigger_training_automation(
    payload: TrainingAutomationTriggerPayload,
    context: TrainingAdminContext = Depends(training_admin_context),
    db: Session = Depends(get_db),
):
    company = _require_training_admin_company(context)
    staff = (
        db.query(User)
        .filter(
            User.id == payload.user_id,
            User.company_id == company.id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        )
        .first()
    )
    if staff is None:
        raise HTTPException(status_code=404, detail="Active staff member not found in this company")
    staff_role = (staff.staff_role or "").strip()
    if not staff_role or staff_role.casefold() != payload.role.strip().casefold():
        raise HTTPException(
            status_code=422,
            detail="The supplied role does not match the employee's current role",
        )

    rule = (
        db.query(TrainingAutomationRule)
        .filter(
            TrainingAutomationRule.company_id == company.id,
            func.lower(TrainingAutomationRule.role_name) == staff_role.casefold(),
            TrainingAutomationRule.is_active.is_(True),
        )
        .first()
    )
    if rule is None:
        return {
            "event": payload.event,
            "assigned": False,
            "already_assigned": False,
            "message": f"No active onboarding rule is configured for {staff_role}.",
        }

    program = (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.id == rule.program_id,
            TrainingProgram.company_id == company.id,
            TrainingProgram.outlet_id.is_(None),
        )
        .first()
    )
    if program is None:
        raise HTTPException(status_code=409, detail="The configured onboarding program is unavailable")

    outlet_id = staff.outlet_id or staff.branch_id
    outlet = (
        db.query(Branch)
        .filter(
            Branch.id == outlet_id,
            Branch.company_id == company.id,
            Branch.is_active.is_(True),
            Branch.is_deleted.is_(False),
        )
        .first()
        if outlet_id
        else None
    )
    if outlet is None:
        raise HTTPException(
            status_code=422,
            detail="Assign the employee to an active company outlet before training automation",
        )

    existing_assignment = (
        db.query(TrainingAssignment)
        .filter(
            TrainingAssignment.company_id == company.id,
            TrainingAssignment.outlet_id == outlet.id,
            TrainingAssignment.user_id == staff.id,
            TrainingAssignment.program_id == program.id,
        )
        .first()
    )
    if existing_assignment is not None:
        return {
            "event": payload.event,
            "assigned": True,
            "already_assigned": True,
            "assignment_id": existing_assignment.id,
            "program_id": program.id,
            "program_title": program.title,
            "due_date": (
                existing_assignment.due_date.isoformat()
                if existing_assignment.due_date
                else None
            ),
            "message": "This employee already has the onboarding program assigned.",
        }

    due_date = date.today() + timedelta(days=rule.due_days)
    assignment = TrainingAssignment(
        company_id=company.id,
        outlet_id=outlet.id,
        user_id=staff.id,
        program_id=program.id,
        assigned_by=context.user.id,
        due_date=due_date,
        status="pending",
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return {
        "event": payload.event,
        "assigned": True,
        "already_assigned": False,
        "assignment_id": assignment.id,
        "program_id": program.id,
        "program_title": program.title,
        "due_date": assignment.due_date.isoformat(),
        "message": f"{program.title} was assigned to {staff_role}.",
    }
