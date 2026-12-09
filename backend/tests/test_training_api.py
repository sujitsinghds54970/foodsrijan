from datetime import date, time, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models import User
from app.models.training import (
    Badge,
    Certification,
    CompetencyFramework,
    Course,
    CourseCompetency,
    CourseModule,
    EmployeeCompetency,
    ProgramCourse,
    TrainingAssignment,
    TrainingCategory,
    TrainingProgram,
    TrainingProgress,
    TrainingSession,
    UserBadge,
)
from app.routes.training import router
from app.utils.guards import OutletManagerContext, StaffContext, outlet_manager_context, staff_context


@pytest.fixture()
def training_ctx():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Badge.__table__,
            UserBadge.__table__,
            TrainingSession.__table__,
            TrainingCategory.__table__,
            Course.__table__,
            CourseModule.__table__,
            TrainingAssignment.__table__,
            Certification.__table__,
            TrainingProgram.__table__,
            ProgramCourse.__table__,
            CompetencyFramework.__table__,
            EmployeeCompetency.__table__,
            CourseCompetency.__table__,
            TrainingProgress.__table__,
        ],
    )
    db = Session(engine, expire_on_commit=False)
    company = SimpleNamespace(id=1)
    outlet = SimpleNamespace(id=10)
    staff_user = User(
        id=100,
        username="training-staff",
        email="training-staff@example.com",
        hashed_password="not-used-in-this-test",
        role="staff",
        is_active=True,
        is_staff=False,
        is_deleted=False,
        company_id=1,
        outlet_id=10,
        staff_role="Chef",
        first_name="Training",
        last_name="Staff",
        phone="9000000001",
    )
    db.add(staff_user)
    db.commit()
    manager_user = SimpleNamespace(id=200)
    staff_context_value = StaffContext(user=staff_user, outlet=outlet, company=company)
    manager_context_value = OutletManagerContext(user=manager_user, outlet=outlet, company=company)

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[staff_context] = lambda: staff_context_value
    app.dependency_overrides[outlet_manager_context] = lambda: manager_context_value
    client = TestClient(app)
    try:
        yield {
            "client": client,
            "db": db,
            "staff_context": staff_context_value,
            "manager_context": manager_context_value,
        }
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def _course(db: Session, *, company_id: int, title: str, target_role: str = "Chef", mandatory: bool = True):
    category = TrainingCategory(company_id=company_id, name=f"{title} Category")
    db.add(category)
    db.flush()
    course = Course(
        company_id=company_id,
        category_id=category.id,
        title=title,
        target_role=target_role,
        duration_minutes=25,
        is_mandatory=mandatory,
    )
    db.add(course)
    db.flush()
    return course


def _staff_user(db: Session, *, username: str, company_id: int, outlet_id: int):
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password="not-used-in-this-test",
        role="staff",
        is_active=True,
        is_staff=True,
        is_deleted=False,
        company_id=company_id,
        outlet_id=outlet_id,
        staff_role="Chef",
        first_name=username,
        last_name="Staff",
        phone=str(9000000001 + db.query(User).count()),
    )
    db.add(user)
    db.flush()
    return user


def test_staff_dashboard_catalogue_and_skill_recommendation(training_ctx):
    db = training_ctx["db"]
    course = _course(db, company_id=1, title="Food Safety Basics")
    db.add_all(
        [
            CourseModule(
                course_id=course.id,
                title="Safe storage",
                content_type="video",
                module_order=0,
            ),
            CourseModule(
                course_id=course.id,
                title="Temperature controls",
                content_type="text",
                module_order=1,
            ),
            TrainingAssignment(
                company_id=1,
                outlet_id=10,
                user_id=100,
                course_id=course.id,
                assigned_by=200,
                due_date=date.today() + timedelta(days=10),
            ),
            CompetencyFramework(
                company_id=1,
                role_name="Chef",
                skill_name="Food Safety",
                required_level=4,
                next_role_name="Sous Chef",
                required_competencies=["Food Safety", "Waste Management"],
            ),
            CompetencyFramework(
                company_id=1,
                role_name="Sous Chef",
                skill_name="Food Safety",
                required_level=2,
            ),
            CompetencyFramework(
                company_id=1,
                role_name="Sous Chef",
                skill_name="Waste Management",
                required_level=3,
            ),
            EmployeeCompetency(
                company_id=1,
                outlet_id=11,
                user_id=100,
                skill_name="Food Safety",
                current_level=2,
            ),
            EmployeeCompetency(
                company_id=1,
                outlet_id=10,
                user_id=100,
                skill_name="Waste Management",
                current_level=1,
            ),
            CourseCompetency(course_id=course.id, skill_name="Food Safety"),
            Certification(
                company_id=1,
                outlet_id=11,
                user_id=100,
                name="Food Handler",
                expiry_date=date.today() + timedelta(days=12),
            ),
        ]
    )
    unrelated_role_course = _course(
        db,
        company_id=1,
        title="Dining Service",
        target_role="Waiter",
    )
    other_company_course = _course(db, company_id=2, title="Foreign Company Course")
    db.commit()

    dashboard = training_ctx["client"].get("/api/staff/me/training/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    data = dashboard.json()
    assert data["completion"] == {"completed": 0, "total": 1, "percent": 0}
    assert data["assigned_courses"][0]["modules"][0]["title"] == "Safe storage"
    assert data["expiring_certifications"][0]["name"] == "Food Handler"
    assert data["skill_gaps"] == [
        {
            "skill_name": "Food Safety",
            "required_level": 4,
            "current_level": 2,
            "gap": 2,
            "recommended_courses": [{"id": course.id, "title": course.title}],
        }
    ]
    assert data["gamification"]["xp_points"] == 0
    assert data["career_pathway"]["next_role_name"] == "Sous Chef"
    assert data["career_pathway"]["completed_skills"] == 1
    assert data["career_pathway"]["required_skills"] == 2
    assert data["career_pathway"]["progress_percent"] == 50

    catalogue = training_ctx["client"].get("/api/staff/me/training/catalogue")
    assert catalogue.status_code == 200, catalogue.text
    returned_ids = {item["id"] for item in catalogue.json()["items"]}
    assert course.id in returned_ids
    assert unrelated_role_course.id not in returned_ids
    assert other_company_course.id not in returned_ids

    certifications = training_ctx["client"].get("/api/staff/me/training/certifications")
    assert [item["name"] for item in certifications.json()["items"]] == ["Food Handler"]


def test_completing_all_modules_completes_assigned_course(training_ctx):
    db = training_ctx["db"]
    course = _course(db, company_id=1, title="Kitchen Hygiene")
    first = CourseModule(
        course_id=course.id,
        title="Handwashing",
        content_type="video",
        module_order=0,
    )
    second = CourseModule(
        course_id=course.id,
        title="Sanitation",
        content_type="pdf",
        module_order=1,
    )
    assignment = TrainingAssignment(
        company_id=1,
        outlet_id=10,
        user_id=100,
        course_id=course.id,
        assigned_by=200,
    )
    db.add_all([first, second, assignment])
    db.commit()

    first_response = training_ctx["client"].post(
        f"/api/staff/me/training/courses/{course.id}/progress",
        json={"module_id": first.id},
    )
    assert first_response.status_code == 200, first_response.text
    assert first_response.json()["completed"] is False
    assert first_response.json()["completion_percent"] == 50

    second_response = training_ctx["client"].post(
        f"/api/staff/me/training/courses/{course.id}/progress",
        json={"module_id": second.id},
    )
    assert second_response.status_code == 200, second_response.text
    assert second_response.json()["completed"] is True
    assert second_response.json()["xp_awarded"] == 50
    assert assignment.status == "completed"
    assert db.query(TrainingProgress).filter_by(user_id=100, course_id=course.id).count() == 2
    assert db.query(User).filter_by(id=100).one().xp_points == 50
    repeated_response = training_ctx["client"].post(
        f"/api/staff/me/training/courses/{course.id}/progress",
        json={"module_id": second.id},
    )
    assert repeated_response.status_code == 403
    assert db.query(User).filter_by(id=100).one().xp_points == 50


def test_program_completion_awards_a_badge_once(training_ctx):
    db = training_ctx["db"]
    first_course = _course(db, company_id=1, title="Kitchen Foundations")
    second_course = _course(db, company_id=1, title="Food Safety")
    program = TrainingProgram(company_id=1, outlet_id=10, title="Kitchen Professional Level 1")
    db.add(program)
    db.flush()
    db.add_all(
        [
            ProgramCourse(program_id=program.id, course_id=first_course.id, sequence=0),
            ProgramCourse(program_id=program.id, course_id=second_course.id, sequence=1),
            TrainingAssignment(
                company_id=1,
                outlet_id=10,
                user_id=100,
                program_id=program.id,
                assigned_by=200,
            ),
        ]
    )
    db.commit()

    for course in (first_course, second_course):
        response = training_ctx["client"].post(
            f"/api/staff/me/training/courses/{course.id}/progress",
            json={},
        )
        assert response.status_code == 200, response.text
        assert response.json()["xp_awarded"] == 50

    badge = db.query(Badge).filter_by(company_id=1, program_id=program.id).one()
    assert badge.criteria == {"type": "program_completion", "program_id": program.id}
    assert db.query(UserBadge).filter_by(user_id=100, badge_id=badge.id).count() == 1
    assert db.query(User).filter_by(id=100).one().xp_points == 100
    dashboard = training_ctx["client"].get("/api/staff/me/training/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["gamification"]["xp_points"] == 100
    assert dashboard.json()["gamification"]["badges"][0]["name"] == "Kitchen Professional Level 1 Graduate"


def test_training_leaderboard_is_limited_to_the_staff_outlet(training_ctx):
    db = training_ctx["db"]
    training_ctx["staff_context"].user.is_staff = True
    local_staff = [
        _staff_user(db, username=f"leader-{index}", company_id=1, outlet_id=10)
        for index in range(1, 7)
    ]
    for index, user in enumerate(local_staff, start=1):
        user.xp_points = index * 100
    _staff_user(db, username="foreign-leader", company_id=2, outlet_id=10).xp_points = 10000
    db.commit()

    response = training_ctx["client"].get("/api/staff/me/training/leaderboard")

    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["items"]) == 5
    assert data["items"][0]["xp_points"] == 600
    assert all(item["user_id"] != db.query(User).filter_by(username="foreign-leader").one().id for item in data["items"])
    assert data["current_user_rank"] == 7


def test_training_calendar_only_returns_upcoming_sessions_for_eligible_courses(training_ctx):
    db = training_ctx["db"]
    course = _course(db, company_id=1, title="Chef Safety", target_role="Chef")
    other_role_course = _course(db, company_id=1, title="Waiter Service", target_role="Waiter")
    future_date = date.today() + timedelta(days=1)
    db.add_all(
        [
            TrainingSession(
                company_id=1,
                course_id=course.id,
                trainer_name="Asha",
                session_date=future_date,
                start_time=time(10, 0),
                end_time=time(11, 0),
                location_or_link="Kitchen classroom",
                outlet_id=10,
            ),
            TrainingSession(
                company_id=1,
                course_id=other_role_course.id,
                trainer_name="Ravi",
                session_date=future_date,
                start_time=time(12, 0),
                end_time=time(13, 0),
                location_or_link="Service floor",
                outlet_id=10,
            ),
            TrainingSession(
                company_id=1,
                course_id=course.id,
                trainer_name="Other outlet trainer",
                session_date=future_date,
                start_time=time(14, 0),
                end_time=time(15, 0),
                location_or_link="Other outlet",
                outlet_id=11,
            ),
        ]
    )
    db.commit()

    response = training_ctx["client"].get("/api/staff/me/training/calendar")

    assert response.status_code == 200, response.text
    assert [item["trainer_name"] for item in response.json()["items"]] == ["Asha"]


def test_staff_cannot_complete_unassigned_or_foreign_courses(training_ctx):
    db = training_ctx["db"]
    unassigned = _course(db, company_id=1, title="Optional Learning")
    foreign = _course(db, company_id=2, title="Foreign Learning")
    db.commit()

    unassigned_response = training_ctx["client"].post(
        f"/api/staff/me/training/courses/{unassigned.id}/progress",
        json={},
    )
    foreign_response = training_ctx["client"].post(
        f"/api/staff/me/training/courses/{foreign.id}/progress",
        json={},
    )
    assert unassigned_response.status_code == 403
    assert foreign_response.status_code == 404


def test_manager_compliance_is_limited_to_outlet_and_company(training_ctx):
    db = training_ctx["db"]
    staff = _staff_user(db, username="local-chef", company_id=1, outlet_id=10)
    _staff_user(db, username="other-outlet-chef", company_id=1, outlet_id=11)
    _staff_user(db, username="foreign-chef", company_id=2, outlet_id=10)
    course = _course(db, company_id=1, title="Required Food Safety")
    foreign_course = _course(db, company_id=2, title="Foreign Required Training")
    db.add_all(
        [
            CourseModule(
                course_id=course.id,
                title="Module",
                content_type="text",
                module_order=0,
            ),
            TrainingProgress(
                company_id=1,
                outlet_id=10,
                user_id=staff.id,
                course_id=course.id,
            ),
            CompetencyFramework(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                skill_name="Food Safety",
                required_level=4,
            ),
            EmployeeCompetency(
                company_id=1,
                outlet_id=11,
                user_id=staff.id,
                skill_name="Food Safety",
                current_level=2,
            ),
            CourseCompetency(course_id=course.id, skill_name="Food Safety"),
            Certification(
                company_id=1,
                outlet_id=11,
                user_id=staff.id,
                name="Expiring Food Handler",
                expiry_date=date.today() + timedelta(days=5),
            ),
            Certification(
                company_id=2,
                outlet_id=10,
                user_id=staff.id,
                name="Foreign Certificate",
                expiry_date=date.today() + timedelta(days=5),
            ),
            Certification(
                company_id=1,
                outlet_id=10,
                user_id=staff.id,
                name="Valid Food Safety Certificate",
                expiry_date=date.today() + timedelta(days=90),
            ),
            Certification(
                company_id=1,
                outlet_id=11,
                user_id=staff.id,
                name="FSSAI Food Handler",
                expiry_date=date.today() - timedelta(days=1),
            ),
        ]
    )
    db.commit()
    assert foreign_course.id != course.id

    response = training_ctx["client"].get("/api/manager/training/team-compliance")
    assert response.status_code == 200, response.text
    data = response.json()
    assert [row["user_id"] for row in data["staff"]] == [staff.id]
    assert data["staff"][0]["mandatory_courses"] == [
        {"course_id": course.id, "title": course.title, "completed": True}
    ]
    assert {row["name"] for row in data["staff"][0]["expiring_certifications"]} == {
        "Expiring Food Handler",
        "FSSAI Food Handler",
    }
    assert {row["name"] for row in data["staff"][0]["certifications"]} == {
        "Expiring Food Handler",
        "Valid Food Safety Certificate",
        "FSSAI Food Handler",
    }
    assert data["summary"]["expired_certification_count"] == 1
    assert data["summary"]["expiring_certification_count"] == 1
    assert data["staff"][0]["certification_status"] == "expired"
    assert data["skill_gaps"] == [
        {
            "skill_name": "Food Safety",
            "role": "Chef",
            "required_level": 4,
            "staff_count": 1,
            "staff": [
                {
                    "user_id": staff.id,
                    "name": "local-chef Staff",
                    "current_level": 2,
                    "required_level": 4,
                    "gap": 2,
                }
            ],
            "recommended_courses": [
                {
                    "id": course.id,
                    "title": course.title,
                    "is_mandatory": True,
                }
            ],
        }
    ]
    assert next(
        item for item in data["staff"][0]["certifications"] if item["name"] == "FSSAI Food Handler"
    )["status"] == "expired"


def test_manager_can_assign_training_with_outlet_and_role_scope(training_ctx):
    db = training_ctx["db"]
    chef = _staff_user(db, username="assign-chef", company_id=1, outlet_id=10)
    waiter = _staff_user(db, username="assign-waiter", company_id=1, outlet_id=10)
    waiter.staff_role = "Waiter"
    course = _course(db, company_id=1, title="Chef Safety", target_role="Chef")
    foreign_course = _course(db, company_id=2, title="Foreign Safety", target_role="Chef")
    db.commit()

    response = training_ctx["client"].post(
        "/api/manager/training/assign",
        json={"whole_outlet": True, "course_id": course.id, "due_date": "2026-12-01"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["assigned_count"] == 1
    assignment = db.query(TrainingAssignment).one()
    assert assignment.user_id == chef.id
    assert assignment.outlet_id == 10
    assert assignment.due_date == date(2026, 12, 1)

    foreign_response = training_ctx["client"].post(
        "/api/manager/training/assign",
        json={"user_id": chef.id, "course_id": foreign_course.id},
    )
    wrong_role_response = training_ctx["client"].post(
        "/api/manager/training/assign",
        json={"user_id": waiter.id, "course_id": course.id},
    )
    assert foreign_response.status_code == 404
    assert wrong_role_response.status_code == 422


def test_manager_can_assign_a_program(training_ctx):
    db = training_ctx["db"]
    staff = _staff_user(db, username="program-chef", company_id=1, outlet_id=10)
    course = _course(db, company_id=1, title="Program Safety")
    program = TrainingProgram(company_id=1, outlet_id=10, title="Kitchen Level One")
    db.add(program)
    db.flush()
    db.add(ProgramCourse(program_id=program.id, course_id=course.id, sequence=0))
    db.commit()

    response = training_ctx["client"].post(
        "/api/manager/training/assign",
        json={"user_id": staff.id, "program_id": program.id},
    )
    assert response.status_code == 201, response.text
    assert response.json()["assigned_count"] == 1
    assignment = db.query(TrainingAssignment).one()
    assert assignment.user_id == staff.id
    assert assignment.program_id == program.id
    assert assignment.course_id is None


def test_manager_practical_signoff_persists_assessment_and_competency(training_ctx):
    db = training_ctx["db"]
    staff = _staff_user(db, username="evaluate-chef", company_id=1, outlet_id=10)
    other_outlet_staff = _staff_user(
        db,
        username="other-outlet-evaluate-chef",
        company_id=1,
        outlet_id=11,
    )
    db.add(
        CompetencyFramework(
            company_id=1,
            outlet_id=10,
            role_name="Chef",
            skill_name="Temperature Control",
            required_level=5,
        )
    )
    db.commit()

    response = training_ctx["client"].post(
        "/api/manager/training/practical-signoff",
        json={
            "user_id": staff.id,
            "skill_name": "Temperature Control",
            "checklist": [
                {"label": "Checks cold storage temperatures", "passed": True},
                {"label": "Records hot holding temperatures", "passed": True},
                {"label": "Escalates out-of-range readings", "passed": False},
            ],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["current_level"] == 4
    assert response.json()["signed_off"] is False
    competency = db.query(EmployeeCompetency).one()
    assert competency.current_level == 4
    assert competency.assessed_by == training_ctx["manager_context"].user.id
    assert competency.is_signed_off is False
    assert competency.last_assessed_date == date.today()
    assert len(competency.assessment_checklist) == 3

    passed_response = training_ctx["client"].post(
        "/api/manager/training/practical-signoff",
        json={
            "user_id": staff.id,
            "skill_name": "Temperature Control",
            "checklist": [
                {"label": "Checks cold storage temperatures", "passed": True},
                {"label": "Records hot holding temperatures", "passed": True},
                {"label": "Escalates out-of-range readings", "passed": True},
            ],
        },
    )
    assert passed_response.status_code == 200, passed_response.text
    assert passed_response.json()["current_level"] == 5
    assert passed_response.json()["signed_off"] is True
    assert competency.is_signed_off is True
    out_of_scope_response = training_ctx["client"].post(
        "/api/manager/training/practical-signoff",
        json={
            "user_id": other_outlet_staff.id,
            "skill_name": "Temperature Control",
            "checklist": [{"label": "Checks cold storage temperatures", "passed": True}],
        },
    )
    assert out_of_scope_response.status_code == 404
