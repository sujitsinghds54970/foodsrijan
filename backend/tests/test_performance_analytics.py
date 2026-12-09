from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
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
    TrainingCategory,
    TrainingProgress,
)
from app.routes.performance import router
from app.utils.auth_system import require_super_admin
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
            EmployeeProfile.__table__,
            PerformanceCycle.__table__,
            EmployeeScorecard.__table__,
            DailyPerformanceSnapshot.__table__,
            CoachingRecord.__table__,
            TrainingCategory.__table__,
            Course.__table__,
            CompetencyFramework.__table__,
            EmployeeCompetency.__table__,
            TrainingProgress.__table__,
        ],
    )
    db = Session(engine, expire_on_commit=False)
    company = Company(
        name="Analytics Company",
        slug="analytics-company",
        is_active=True,
        is_deleted=False,
    )
    other_company = Company(
        name="Other Analytics Company",
        slug="other-analytics-company",
        is_active=True,
        is_deleted=False,
    )
    db.add_all([company, other_company])
    db.flush()
    outlet = _outlet(db, company.id, "Central Kitchen", "AC-01")
    second_outlet = _outlet(db, company.id, "Harbor Kitchen", "AC-02")
    other_outlet = _outlet(db, other_company.id, "Foreign Kitchen", "OC-01")
    db.commit()
    client_context = CompanyCeoContext(
        user=SimpleNamespace(id=900),
        company=company,
    )
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[company_ceo_context] = lambda: client_context
    app.dependency_overrides[require_super_admin] = lambda: SimpleNamespace(id=901)
    client = TestClient(app)
    try:
        yield {
            "client": client,
            "db": db,
            "company": company,
            "other_company": other_company,
            "outlet": outlet,
            "second_outlet": second_outlet,
            "other_outlet": other_outlet,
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
        code=branch_code,
        slug=branch_code.lower(),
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
        is_active=True,
        is_staff=True,
        is_deleted=False,
        company_id=company_id,
        outlet_id=outlet_id,
        staff_role=role,
        first_name=username.title(),
        last_name="Mehta",
        display_name=username.title(),
        phone=f"900000{db.query(User).count():04d}",
    )
    db.add(user)
    db.flush()
    return user


def _cycle(db: Session, company_id: int, name: str):
    cycle = PerformanceCycle(
        company_id=company_id,
        name=name,
        start_date=date.today() - timedelta(days=14),
        end_date=date.today() + timedelta(days=14),
        status="active",
    )
    db.add(cycle)
    db.flush()
    return cycle


def _scorecard(db: Session, user: User, cycle: PerformanceCycle, score: int):
    db.add(
        EmployeeScorecard(
            company_id=user.company_id,
            outlet_id=user.outlet_id,
            role_name=user.staff_role,
            user_id=user.id,
            cycle_id=cycle.id,
            overall_score=Decimal(score),
            status="finalized",
        )
    )


def test_company_analytics_are_scoped_and_aggregate_outlets(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    other_company = analytics_ctx["other_company"]
    outlet = analytics_ctx["outlet"]
    second_outlet = analytics_ctx["second_outlet"]
    other_outlet = analytics_ctx["other_outlet"]
    cycle = _cycle(db, company.id, "Current Company Cycle")
    other_cycle = _cycle(db, other_company.id, "Foreign Cycle")
    chef = _staff(db, company.id, outlet.id, "sahil")
    second_chef = _staff(db, company.id, outlet.id, "neha")
    foreign_chef = _staff(db, other_company.id, other_outlet.id, "foreign")
    _scorecard(db, chef, cycle, 96)
    _scorecard(db, second_chef, cycle, 64)
    _scorecard(db, foreign_chef, other_cycle, 100)
    db.add_all(
        [
            EmployeeProfile(user_id=chef.id, employee_id="AC-100", department="Kitchen"),
            EmployeeProfile(user_id=second_chef.id, employee_id="AC-101", department="Kitchen"),
            EmployeeProfile(user_id=foreign_chef.id, employee_id="OC-100", department="Sales"),
            DailyPerformanceSnapshot(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                user_id=chef.id,
                date=date.today(),
                sales_handled=600,
                covers_handled=50,
                hours_worked=10,
                ticket_time_mins=10,
                order_accuracy_pct=95,
            ),
            DailyPerformanceSnapshot(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                user_id=second_chef.id,
                date=date.today(),
                sales_handled=300,
                covers_handled=40,
                hours_worked=10,
                ticket_time_mins=10,
                order_accuracy_pct=95,
            ),
            DailyPerformanceSnapshot(
                company_id=other_company.id,
                outlet_id=other_outlet.id,
                role_name="Chef",
                user_id=foreign_chef.id,
                date=date.today(),
                sales_handled=10000,
                covers_handled=100,
                hours_worked=1,
                ticket_time_mins=1,
                order_accuracy_pct=100,
            ),
        ]
    )
    db.commit()

    response = analytics_ctx["client"].get("/api/company-ceo/performance/analytics")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["scope"]["level"] == "company"
    assert data["summary"]["staff_count"] == 2
    assert data["summary"]["avg_performance_score"] == 80
    central = next(
        item for item in data["outlet_comparison"] if item["outlet_id"] == outlet.id
    )
    assert central["avg_splh"] == 45
    assert central["avg_cplh"] == 4.5
    assert central["avg_performance_score"] == 80
    assert next(iter(data["top_performers"]))["staff_name"] == "Sahil"
    assert {item["staff_name"] for item in data["bottom_performers"]} == {
        "Sahil",
        "Neha",
    }
    assert data["department_averages"] == [
        {"department": "Kitchen", "avg_performance_score": 80, "scorecard_count": 2}
    ]
    assert all(item["company_id"] == company.id for item in data["outlet_comparison"])
    assert second_outlet.id in {item["outlet_id"] for item in data["outlet_comparison"]}


def test_talent_pipeline_requires_high_score_competencies_and_training(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    second_outlet = analytics_ctx["second_outlet"]
    cycle = _cycle(db, company.id, "Promotion Cycle")
    ready = _staff(db, company.id, outlet.id, "ready", role="Chef")
    untrained = _staff(db, company.id, outlet.id, "untrained", role="Chef")
    target_role = "Sous Chef"
    category = TrainingCategory(company_id=company.id, name="Kitchen")
    db.add(category)
    db.flush()
    course = Course(
        company_id=company.id,
        category_id=category.id,
        title="Sous Chef Readiness",
        is_mandatory=True,
        target_role=target_role,
    )
    db.add(course)
    db.flush()
    db.add_all(
        [
            CompetencyFramework(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                skill_name="Leadership",
                required_level=3,
                next_role_name=target_role,
                required_competencies=["Leadership"],
            ),
            CompetencyFramework(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name=target_role,
                skill_name="Leadership",
                required_level=4,
            ),
            EmployeeCompetency(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=ready.id,
                skill_name="Leadership",
                current_level=4,
            ),
            TrainingProgress(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=ready.id,
                course_id=course.id,
            ),
        ]
    )
    _scorecard(db, ready, cycle, 95)
    _scorecard(db, untrained, cycle, 93)
    db.commit()

    response = analytics_ctx["client"].get(
        "/api/company-ceo/performance/talent-pipeline"
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["summary"]["ready_count"] == 1
    assert data["items"][0]["staff_name"] == "Ready"
    assert data["items"][0]["next_role"] == target_role
    assert data["items"][0]["performance_score"] == 95
    assert data["summary"]["outlets_at_succession_risk"] == 2
    assert {item["outlet_id"] for item in data["succession_risk_outlets"]} == {
        outlet.id,
        second_outlet.id,
    }


def test_super_ceo_analytics_aggregate_active_companies(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    other_company = analytics_ctx["other_company"]
    outlet = analytics_ctx["outlet"]
    other_outlet = analytics_ctx["other_outlet"]
    company_cycle = _cycle(db, company.id, "Company Cycle")
    other_cycle = _cycle(db, other_company.id, "Other Cycle")
    company_staff = _staff(db, company.id, outlet.id, "company-staff")
    group_staff = _staff(db, other_company.id, other_outlet.id, "group-staff")
    _scorecard(db, company_staff, company_cycle, 82)
    _scorecard(db, group_staff, other_cycle, 91)
    db.commit()

    response = analytics_ctx["client"].get("/api/super-ceo/performance/analytics")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["scope"]["level"] == "group"
    assert data["scope"]["company_count"] == 2
    assert data["summary"]["staff_count"] == 2
    assert data["summary"]["avg_performance_score"] == 86.5
    assert {item["company_id"] for item in data["outlet_comparison"]} == {
        company.id,
        other_company.id,
    }


def test_labor_roi_returns_observed_productivity_and_caveated_savings(analytics_ctx):
    db = analytics_ctx["db"]
    company = analytics_ctx["company"]
    outlet = analytics_ctx["outlet"]
    cycle = _cycle(db, company.id, "ROI Cycle")
    staff = _staff(db, company.id, outlet.id, "roi-staff")
    _scorecard(db, staff, cycle, 90)
    category = TrainingCategory(company_id=company.id, name="Kitchen")
    db.add(category)
    db.flush()
    course = Course(
        company_id=company.id,
        category_id=category.id,
        title="Sous Chef Readiness",
        is_mandatory=True,
        target_role="Sous Chef",
    )
    db.add(course)
    db.flush()
    db.add_all(
        [
            CompetencyFramework(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                skill_name="Leadership",
                required_level=3,
                next_role_name="Sous Chef",
                required_competencies=["Leadership"],
            ),
            CompetencyFramework(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Sous Chef",
                skill_name="Leadership",
                required_level=4,
            ),
            EmployeeCompetency(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=staff.id,
                skill_name="Leadership",
                current_level=4,
            ),
            TrainingProgress(
                company_id=company.id,
                outlet_id=outlet.id,
                user_id=staff.id,
                course_id=course.id,
            ),
            DailyPerformanceSnapshot(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                user_id=staff.id,
                date=date.today() - timedelta(days=40),
                sales_handled=100,
                covers_handled=10,
                hours_worked=10,
                ticket_time_mins=10,
                order_accuracy_pct=90,
            ),
            DailyPerformanceSnapshot(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                user_id=staff.id,
                date=date.today(),
                sales_handled=150,
                covers_handled=10,
                hours_worked=10,
                ticket_time_mins=10,
                order_accuracy_pct=90,
            ),
            CoachingRecord(
                company_id=company.id,
                outlet_id=outlet.id,
                role_name="Chef",
                user_id=staff.id,
                manager_id=999,
                date=date.today(),
                feedback_type="positive",
                notes="Good service",
            ),
        ]
    )
    db.commit()

    response = analytics_ctx["client"].get("/api/company-ceo/performance/labor-roi")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["current_period_splh"] == 15
    assert data["previous_period_splh"] == 10
    assert data["splh_improvement_percentage"] == 50
    assert data["estimated_turnover_cost_saved_inr"] == 15000
    assert data["turnover_savings_status"] == "illustrative_mock"
    assert data["coaching_revenue_correlation"] is None
