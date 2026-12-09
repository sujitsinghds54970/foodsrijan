from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models import Branch, Company, User
from app.models.training import (
    Assessment,
    AssessmentResult,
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
)
from app.routes.training import router, training_admin_context
from app.utils.auth_system import get_current_user, require_super_admin
from app.utils.guards import CompanyCeoContext, company_ceo_context


@pytest.fixture()
def analytics_ctx():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Company.__table__,
            Branch.__table__,
            User.__table__,
            TrainingCategory.__table__,
            Course.__table__,
            CourseCompetency.__table__,
            CourseModule.__table__,
            TrainingProgram.__table__,
            ProgramCourse.__table__,
            TrainingAssignment.__table__,
            TrainingAutomationRule.__table__,
            Certification.__table__,
            CompetencyFramework.__table__,
            EmployeeCompetency.__table__,
            Assessment.__table__,
            AssessmentResult.__table__,
            TrainingProgress.__table__,
        ],
    )
    db = Session(engine, expire_on_commit=False)
    company = Company(name="Academy Company", slug="academy-company", is_active=True, is_deleted=False)
    group_company = Company(name="Group Company", slug="group-company", is_active=True, is_deleted=False)
    db.add_all([company, group_company])
    db.flush()
    outlet = _outlet(db, company.id, "Central Kitchen", "CK-01")
    group_outlet = _outlet(db, group_company.id, "Harbor Kitchen", "HK-01")
    db.commit()
    context = CompanyCeoContext(
        user=SimpleNamespace(id=900),
        company=company,
    )
    admin_user = SimpleNamespace(
        id=900,
        role="company_ceo",
        is_active=True,
        is_deleted=False,
        is_company_ceo=True,
        is_super_ceo=False,
        is_super_admin=False,
        company_id=company.id,
    )
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[company_ceo_context] = lambda: context
    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.dependency_overrides[require_super_admin] = lambda: SimpleNamespace(
        id=901,
        role="super_ceo",
    )
    client = TestClient(app)
    try:
        yield {
            "client": client,
            "db": db,
            "company": company,
            "group_company": group_company,
            "outlet": outlet,
            "group_outlet": group_outlet,
            "app": app,
        }
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def _outlet(db: Session, company_id: int, name: str, branch_code: str):
    outlet = Branch(
        company_id=company_id,
        name=name,
        location=name,
        address="1 Main Street",
        city="Mumbai",
        state="Maharashtra",
        pincode="400001",
        phone=f"900000{len(name):04d}",
        email=f"{branch_code.lower()}@example.com",
        branch_code=branch_code,
        is_active=True,
        is_deleted=False,
    )
    db.add(outlet)
    db.flush()
    return outlet


def _staff(db: Session, company_id: int, outlet_id: int, username: str, role="Chef"):
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password="unused",
        role="staff",
        company_id=company_id,
        outlet_id=outlet_id,
        is_staff=True,
        is_active=True,
        is_deleted=False,
        staff_role=role,
        first_name=username.title(),
        last_name="Mehta",
        display_name=username.title(),
        phone=f"900000{db.query(User).count():04d}",
    )
    db.add(user)
    db.flush()
    return user


def _course(db: Session, company_id: int, title: str, *, target_role="All", duration=60):
    category = TrainingCategory(company_id=company_id, name="Food Safety")
    db.add(category)
    db.flush()
    course = Course(
        company_id=company_id,
        category_id=category.id,
        title=title,
        duration_minutes=duration,
        is_mandatory=True,
        target_role=target_role,
    )
    db.add(course)
    db.flush()
    return course


def test_company_heatmap_is_tenant_scoped_and_flags_risk(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    group_outlet = analytics_ctx["group_outlet"]
    compliant_staff = _staff(db, company.id, outlet.id, "sahil")
    at_risk_staff = _staff(db, company.id, outlet.id, "rohan")
    _staff(db, analytics_ctx["group_company"].id, group_outlet.id, "foreign")
    course = _course(db, company.id, "Food Safety Essentials")
    db.add_all(
        [
            TrainingProgress(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=compliant_staff.id,
                course_id=course.id,
            ),
            Certification(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=compliant_staff.id,
                name="Food Safety Certificate",
                expiry_date=date.today() + timedelta(days=8),
            ),
            Certification(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=at_risk_staff.id,
                name="FSSAI Food Handler",
                expiry_date=date.today() - timedelta(days=1),
            ),
        ]
    )
    db.commit()

    response = analytics_ctx["client"].get("/api/company-ceo/training/heatmap")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["scope"] == {"level": "company", "company_count": 1}
    assert data["categories"] == ["Food Safety"]
    assert [row["outlet_id"] for row in data["outlets"]] == [outlet.id]
    cell = data["outlets"][0]["cells"][0]
    assert cell["compliant_staff_count"] == 1
    assert cell["non_compliant_staff_count"] == 1
    assert cell["completion_percent"] == 50.0
    assert cell["expired_certification_count"] == 1
    assert cell["status"] == "critical"
    assert data["summary"]["outlets_at_risk"] == 1
    assert data["summary"]["expiring_certification_count"] == 1
    assert data["summary"]["expired_certification_count"] == 1

    group_response = analytics_ctx["client"].get("/api/super-ceo/training/heatmap")
    assert group_response.status_code == 200, group_response.text
    group_data = group_response.json()
    assert group_data["scope"] == {"level": "group", "company_count": 2}
    assert {row["company_id"] for row in group_data["outlets"]} == {
        company.id,
        analytics_ctx["group_company"].id,
    }
    group_roi = analytics_ctx["client"].get(
        "/api/super-ceo/training/roi-metrics"
    )
    group_pipeline = analytics_ctx["client"].get(
        "/api/super-ceo/training/talent-pipeline"
    )
    assert group_roi.status_code == 200, group_roi.text
    assert group_roi.json()["scope"] == {"level": "group", "company_count": 2}
    assert group_pipeline.status_code == 200, group_pipeline.text
    assert group_pipeline.json()["scope"] == {"level": "group", "company_count": 2}


def test_roi_metrics_calculate_completion_assessments_and_hours(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    completed_staff = _staff(db, company.id, outlet.id, "completed")
    incomplete_staff = _staff(db, company.id, outlet.id, "incomplete")
    course = _course(db, company.id, "Food Safety Essentials", duration=90)
    assessment = Assessment(
        company_id=company.id,
        course_id=course.id,
        title="Food Safety Check",
        passing_score=70,
        questions_json=[],
    )
    db.add(assessment)
    db.flush()
    db.add_all(
        [
            TrainingProgress(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=completed_staff.id,
                course_id=course.id,
            ),
            AssessmentResult(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=completed_staff.id,
                assessment_id=assessment.id,
                score=90,
                passed=True,
            ),
            AssessmentResult(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=incomplete_staff.id,
                assessment_id=assessment.id,
                score=40,
                passed=False,
            ),
            Certification(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=incomplete_staff.id,
                name="Expired Safety Certificate",
                expiry_date=date.today() - timedelta(days=2),
            ),
        ]
    )
    db.commit()

    response = analytics_ctx["client"].get("/api/company-ceo/training/roi-metrics")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["mandatory_completion_rate_percent"] == 50.0
    assert data["assessment_pass_rate_percent"] == 50.0
    assert data["assessment_attempt_count"] == 2
    assert data["total_training_hours"] == 1.5
    assert data["expired_certification_count"] == 1
    assert data["training_cost_status"] == "mocked"
    assert data["average_training_cost_per_employee"] == 1500
    assert data["food_waste_reduction_percentage"] == 12
    assert data["operational_linkage"]["status"] == "mocked"


def test_heatmap_thresholds_separate_warning_monitor_and_compliant(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    staff = [
        _staff(db, company.id, outlet.id, f"staff{i:02d}")
        for i in range(10)
    ]
    course = _course(db, company.id, "Food Safety Essentials")
    db.add_all(
        TrainingProgress(
            company_id=company.id,
            outlet_id=outlet.id,
            user_id=user.id,
            course_id=course.id,
        )
        for user in staff[:8]
    )
    db.commit()
    url = "/api/company-ceo/training/heatmap"

    warning_response = analytics_ctx["client"].get(url)
    warning_cell = warning_response.json()["outlets"][0]["cells"][0]
    assert warning_cell["completion_percent"] == 80.0
    assert warning_cell["status"] == "warning"

    db.add(
        TrainingProgress(
            company_id=company.id,
            outlet_id=outlet.id,
            user_id=staff[8].id,
            course_id=course.id,
        )
    )
    db.commit()
    monitor_response = analytics_ctx["client"].get(url)
    monitor_cell = monitor_response.json()["outlets"][0]["cells"][0]
    assert monitor_cell["completion_percent"] == 90.0
    assert monitor_cell["status"] == "monitor"

    db.add(
        TrainingProgress(
            company_id=company.id,
            outlet_id=outlet.id,
            user_id=staff[9].id,
            course_id=course.id,
        )
    )
    db.commit()
    compliant_response = analytics_ctx["client"].get(url)
    compliant_cell = compliant_response.json()["outlets"][0]["cells"][0]
    assert compliant_cell["completion_percent"] == 100.0
    assert compliant_cell["status"] == "compliant"


def test_talent_pipeline_uses_next_role_competencies_and_training(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    chef = _staff(db, company.id, outlet.id, "sahil", role="Chef")
    course = _course(
        db,
        company.id,
        "Sous Chef Readiness",
        target_role="Sous Chef",
        duration=60,
    )
    start_date = datetime.utcnow() - timedelta(days=10)
    db.add_all(
        [
            CompetencyFramework(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Sous Chef",
                skill_name="Kitchen Leadership",
                required_level=4,
            ),
            EmployeeCompetency(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=chef.id,
                skill_name="Kitchen Leadership",
                current_level=4,
            ),
            TrainingAssignment(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=chef.id,
                course_id=course.id,
                assigned_by=chef.id,
                status="completed",
                created_at=start_date,
            ),
            TrainingProgress(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=chef.id,
                course_id=course.id,
            ),
        ]
    )
    db.commit()

    response = analytics_ctx["client"].get(
        "/api/company-ceo/training/talent-pipeline"
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["summary"] == {"ready_count": 1, "in_training_count": 0}
    assert data["items"] == [
        {
            "user_id": chef.id,
            "staff_name": "Sahil",
            "current_role": "Chef",
            "next_role": "Sous Chef",
            "company_id": company.id,
            "company_name": company.name,
            "outlet_id": outlet.id,
            "outlet_name": outlet.name,
            "readiness_percent": 100,
            "competency_percent": 100,
            "training_percent": 100,
            "completed_prerequisite_count": 2,
            "total_prerequisite_count": 2,
            "status": "ready",
            "readiness_days": 10,
        }
    ]
    roi_response = analytics_ctx["client"].get(
        "/api/company-ceo/training/roi-metrics"
    )
    assert roi_response.status_code == 200, roi_response.text
    assert roi_response.json()["average_time_to_readiness_days"] == 10.0


def test_training_admin_builders_and_employee_joined_automation(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    staff = _staff(db, company.id, outlet.id, "newchef", role="Chef")
    foreign_staff = _staff(
        db,
        analytics_ctx["group_company"].id,
        analytics_ctx["group_outlet"].id,
        "foreignchef",
        role="Chef",
    )
    db.commit()
    client = analytics_ctx["client"]

    first_course_response = client.post(
        "/api/company-ceo/training/courses",
        json={
            "title": "Kitchen Orientation",
            "description": "First-day kitchen standards",
            "category_name": "Onboarding",
            "is_mandatory": True,
            "target_role": "Chef",
            "duration_minutes": 45,
        },
    )
    assert first_course_response.status_code == 201, first_course_response.text
    first_course = first_course_response.json()

    second_course_response = client.post(
        "/api/company-ceo/training/courses",
        json={
            "title": "Food Safety",
            "category_name": "onboarding",
            "is_mandatory": True,
            "target_role": "Chef",
            "duration_minutes": 60,
        },
    )
    assert second_course_response.status_code == 201, second_course_response.text
    second_course = second_course_response.json()
    assert first_course["category_id"] == second_course["category_id"]

    first_module = client.post(
        f"/api/company-ceo/training/courses/{first_course['id']}/modules",
        json={"title": "Kitchen tour", "content_type": "video", "content_url": "/tour"},
    )
    second_module = client.post(
        f"/api/company-ceo/training/courses/{first_course['id']}/modules",
        json={"title": "Safety checklist", "content_type": "pdf"},
    )
    assert first_module.status_code == 201, first_module.text
    assert second_module.status_code == 201, second_module.text
    assert [first_module.json()["module_order"], second_module.json()["module_order"]] == [0, 1]

    program_response = client.post(
        "/api/company-ceo/training/programs",
        json={
            "title": "Kitchen Professional Level 1",
            "description": "Chef onboarding pathway",
            "course_ids": [first_course["id"], second_course["id"]],
        },
    )
    assert program_response.status_code == 201, program_response.text
    program = program_response.json()
    assert [course["sequence"] for course in program["courses"]] == [1, 2]

    rule_response = client.post(
        "/api/company-ceo/training/automation/rules",
        json={"role_name": "Chef", "program_id": program["id"], "due_days": 7},
    )
    assert rule_response.status_code == 200, rule_response.text
    assert rule_response.json()["role_name"] == "chef"

    trigger_payload = {
        "event": "employee_joined",
        "user_id": staff.id,
        "role": "Chef",
    }
    trigger = client.post(
        "/api/company-ceo/training/automation/trigger",
        json=trigger_payload,
    )
    assert trigger.status_code == 200, trigger.text
    assert trigger.json()["assigned"] is True
    assert trigger.json()["already_assigned"] is False
    assignment_id = trigger.json()["assignment_id"]
    assignment = db.query(TrainingAssignment).filter_by(id=assignment_id).one()
    assert assignment.program_id == program["id"]
    assert assignment.due_date == date.today() + timedelta(days=7)

    duplicate_trigger = client.post(
        "/api/company-ceo/training/automation/trigger",
        json=trigger_payload,
    )
    assert duplicate_trigger.status_code == 200
    assert duplicate_trigger.json()["already_assigned"] is True
    assert db.query(TrainingAssignment).filter_by(user_id=staff.id).count() == 1

    invalid_role = client.post(
        "/api/company-ceo/training/automation/trigger",
        json={**trigger_payload, "role": "Waiter"},
    )
    assert invalid_role.status_code == 422
    cross_tenant = client.post(
        "/api/company-ceo/training/automation/trigger",
        json={**trigger_payload, "user_id": foreign_staff.id},
    )
    assert cross_tenant.status_code == 404

    catalogue = client.get("/api/company-ceo/training/admin/catalogue")
    assert catalogue.status_code == 200, catalogue.text
    catalogue_data = catalogue.json()
    assert len(catalogue_data["categories"]) == 1
    assert len(catalogue_data["courses"]) == 2
    assert catalogue_data["programs"][0]["courses"] == program["courses"]
    assert catalogue_data["automation_rules"][0]["program_title"] == program["title"]

    super_user = SimpleNamespace(
        id=905,
        role="super_ceo",
        is_active=True,
        is_deleted=False,
        is_company_ceo=False,
        is_super_ceo=True,
        is_super_admin=False,
        company_id=None,
    )
    analytics_ctx["app"].dependency_overrides[get_current_user] = lambda: super_user
    company_picker = client.get("/api/company-ceo/training/admin/catalogue")
    assert company_picker.status_code == 200, company_picker.text
    assert company_picker.json()["company"] is None
    assert len(company_picker.json()["companies"]) == 2
    super_scope = client.get(
        "/api/company-ceo/training/admin/catalogue",
        params={"company_id": analytics_ctx["group_company"].id},
    )
    assert super_scope.status_code == 200, super_scope.text
    assert super_scope.json()["company"]["id"] == analytics_ctx["group_company"].id
    super_course = client.post(
        "/api/company-ceo/training/courses",
        params={"company_id": analytics_ctx["group_company"].id},
        json={
            "title": "Supervised Onboarding",
            "category_name": "Leadership",
            "is_mandatory": False,
            "target_role": "All",
        },
    )
    assert super_course.status_code == 201, super_course.text
    assert super_course.json()["id"] > 0


def test_training_admin_scope_allows_hr_and_requires_super_ceo_selection(analytics_ctx):
    company = analytics_ctx["company"]
    group_company = analytics_ctx["group_company"]
    db = analytics_ctx["db"]
    hr_user = SimpleNamespace(
        id=902,
        role="hr_manager",
        is_active=True,
        is_deleted=False,
        is_company_ceo=False,
        is_super_ceo=False,
        is_super_admin=False,
        company_id=company.id,
    )
    hr_context = training_admin_context(None, hr_user, db)
    assert hr_context.company_id == company.id

    super_user = SimpleNamespace(
        id=903,
        role="super_ceo",
        is_active=True,
        is_deleted=False,
        is_company_ceo=False,
        is_super_ceo=True,
        is_super_admin=False,
        company_id=None,
    )
    chooser_context = training_admin_context(None, super_user, db)
    assert chooser_context.is_super_ceo is True
    assert chooser_context.company is None
    selected_context = training_admin_context(group_company.id, super_user, db)
    assert selected_context.company_id == group_company.id

    ordinary_staff = SimpleNamespace(
        id=904,
        role="staff",
        is_active=True,
        is_deleted=False,
        is_company_ceo=False,
        is_super_ceo=False,
        is_super_admin=False,
        company_id=company.id,
    )
    with pytest.raises(HTTPException) as exception:
        training_admin_context(None, ordinary_staff, db)
    assert exception.value.status_code == 403
