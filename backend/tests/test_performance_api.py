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
from app.models import Company, User
from app.models.performance import (
    CoachingAlert,
    CoachingRecord,
    DailyPerformanceSnapshot,
    EmployeeGoal,
    EmployeeScorecard,
    GuestFeedback,
    PeerFeedback,
    PerformanceCycle,
    RecognitionRecord,
    RoleKPI,
)
from app.routes.performance import router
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


@pytest.fixture()
def performance_ctx():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Company.__table__,
            User.__table__,
            PerformanceCycle.__table__,
            RoleKPI.__table__,
            EmployeeGoal.__table__,
            DailyPerformanceSnapshot.__table__,
            EmployeeScorecard.__table__,
            CoachingRecord.__table__,
            CoachingAlert.__table__,
            GuestFeedback.__table__,
            RecognitionRecord.__table__,
            PeerFeedback.__table__,
        ],
    )
    db = Session(engine, expire_on_commit=False)
    company_record = Company(
        id=1,
        name="Example Company",
        slug="example-company",
        status="active",
        is_active=True,
        is_deleted=False,
    )
    other_company_record = Company(
        id=2,
        name="Other Company",
        slug="other-company",
        status="active",
        is_active=True,
        is_deleted=False,
    )
    db.add_all([company_record, other_company_record])
    db.flush()
    staff = _user(db, 100, "staff-100", 1, 10, "Chef")
    other_staff = _user(db, 101, "staff-101", 1, 10, "Chef")
    foreign_staff = _user(db, 201, "staff-201", 2, 20, "Chef")
    cycle = PerformanceCycle(
        company_id=1,
        outlet_id=None,
        name="Current Cycle",
        start_date=date.today() - timedelta(days=5),
        end_date=date.today() + timedelta(days=5),
        status="active",
    )
    db.add(cycle)
    db.flush()
    db.add_all(
        [
            RoleKPI(
                company_id=1,
                role_name="Chef",
                kpi_name="Sales Handled",
                weight_percentage=Decimal("60"),
                target_value=Decimal("1000"),
                unit="INR",
            ),
            RoleKPI(
                company_id=1,
                role_name="Chef",
                kpi_name="Order Accuracy",
                weight_percentage=Decimal("40"),
                target_value=Decimal("100"),
                unit="percent",
            ),
            RoleKPI(
                company_id=2,
                role_name="Chef",
                kpi_name="Sales Handled",
                weight_percentage=Decimal("100"),
                target_value=Decimal("1"),
                unit="INR",
            ),
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                date=date.today(),
                sales_handled=Decimal("800"),
                covers_handled=40,
                hours_worked=Decimal("20"),
                ticket_time_mins=Decimal("10"),
                order_accuracy_pct=Decimal("90"),
            ),
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                date=date.today() - timedelta(days=1),
                sales_handled=Decimal("200"),
                covers_handled=20,
                hours_worked=Decimal("10"),
                ticket_time_mins=Decimal("20"),
                order_accuracy_pct=Decimal("100"),
            ),
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=11,
                role_name="Chef",
                user_id=staff.id,
                date=date.today(),
                sales_handled=Decimal("10000"),
                covers_handled=100,
                hours_worked=Decimal("1"),
                ticket_time_mins=Decimal("1"),
                order_accuracy_pct=Decimal("100"),
            ),
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=other_staff.id,
                date=date.today(),
                sales_handled=Decimal("500"),
                covers_handled=40,
                hours_worked=Decimal("10"),
                ticket_time_mins=Decimal("12"),
                order_accuracy_pct=Decimal("95"),
            ),
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=other_staff.id,
                date=date.today() - timedelta(days=20),
                sales_handled=Decimal("750"),
                covers_handled=100,
                hours_worked=Decimal("20"),
                ticket_time_mins=Decimal("10"),
                order_accuracy_pct=Decimal("100"),
            ),
            EmployeeGoal(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                assigned_by=500,
                title="Improve service speed",
                target_value=Decimal("10"),
                current_value=Decimal("4"),
                deadline=date.today() + timedelta(days=5),
                status="in_progress",
            ),
            EmployeeGoal(
                company_id=2,
                outlet_id=20,
                role_name="Chef",
                user_id=staff.id,
                assigned_by=500,
                title="Foreign goal",
                target_value=Decimal("1"),
                current_value=Decimal("0"),
            ),
            CoachingRecord(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                manager_id=500,
                date=date.today(),
                feedback_type="positive",
                notes="Strong shift handover",
            ),
            PeerFeedback(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                given_by=other_staff.id,
                feedback_text="Helpful during service",
                date=date.today(),
            ),
            RecognitionRecord(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                awarded_by=500,
                badge_name="Service Star",
                date=date.today(),
                reason="Handled a busy service with care",
            ),
            RecognitionRecord(
                company_id=2,
                outlet_id=20,
                role_name="Chef",
                user_id=staff.id,
                awarded_by=500,
                badge_name="Other company recognition",
                date=date.today(),
                reason="Must not be exposed",
            ),
        ]
    )
    db.commit()

    company = SimpleNamespace(id=1)
    outlet = SimpleNamespace(id=10)
    staff_scope = StaffContext(user=staff, outlet=outlet, company=company)
    manager_scope = OutletManagerContext(
        user=SimpleNamespace(id=500),
        outlet=outlet,
        company=company_record,
    )
    ceo_scope = CompanyCeoContext(
        user=SimpleNamespace(id=600),
        company=company_record,
    )

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[staff_context] = lambda: staff_scope
    app.dependency_overrides[outlet_manager_context] = lambda: manager_scope
    app.dependency_overrides[company_ceo_context] = lambda: ceo_scope
    app.dependency_overrides[require_super_admin] = lambda: SimpleNamespace(id=1)
    client = TestClient(app)
    try:
        yield {
            "client": client,
            "db": db,
            "staff": staff,
            "other_staff": other_staff,
            "foreign_staff": foreign_staff,
            "company": company_record,
            "cycle": cycle,
        }
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def _user(db, user_id: int, username: str, company_id: int, outlet_id: int, role: str):
    user = User(
        id=user_id,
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
        first_name=username,
        last_name="Example",
        phone=f"900000{user_id:04d}",
    )
    db.add(user)
    db.flush()
    return user


def test_calculator_uses_scoped_snapshot_totals_and_weighted_kpis(performance_ctx):
    calculator = PerformanceCalculator(performance_ctx["db"])
    staff = performance_ctx["staff"]
    cycle = performance_ctx["cycle"]

    productivity = calculator.calculate_productivity(
        user_id=staff.id,
        company_id=1,
        outlet_id=10,
        role_name="Chef",
        start_date=cycle.start_date,
        end_date=cycle.end_date,
    )
    scorecard = calculator.calculate_scorecard(
        user_id=staff.id,
        company_id=1,
        outlet_id=10,
        role_name="Chef",
        cycle=cycle,
    )

    assert productivity.total_sales_handled == Decimal("1000.00")
    assert productivity.total_covers_handled == Decimal("60")
    assert productivity.total_hours_worked == Decimal("30.00")
    assert productivity.splh == Decimal("33.33")
    assert productivity.cplh == Decimal("2.00")
    assert scorecard.overall_score == Decimal("98.00")
    assert [item["contribution"] for item in scorecard.kpi_breakdown] == [
        Decimal("60.00"),
        Decimal("38.00"),
    ]


def test_staff_and_manager_apis_return_scoped_performance(performance_ctx):
    client = performance_ctx["client"]
    staff = performance_ctx["staff"]
    other_staff = performance_ctx["other_staff"]
    cycle = performance_ctx["cycle"]

    dashboard = client.get(
        "/api/staff/me/performance/dashboard",
        params={
            "start_date": cycle.start_date.isoformat(),
            "end_date": cycle.end_date.isoformat(),
        },
    )
    assert dashboard.status_code == 200, dashboard.text
    dashboard_data = dashboard.json()
    assert dashboard_data["splh"] == 33.33
    assert dashboard_data["cplh"] == 2.0
    assert dashboard_data["outlet_average"] == {"splh": 37.5, "cplh": 2.5}
    assert dashboard_data["overall_score"] == 98.0
    assert [goal["title"] for goal in dashboard_data["active_goals"]] == [
        "Improve service speed"
    ]

    scorecard = client.get("/api/staff/me/performance/scorecard")
    assert scorecard.status_code == 200, scorecard.text
    assert scorecard.json()["overall_score"] == 98.0
    assert scorecard.json()["status"] == "draft"

    goals = client.get("/api/staff/me/performance/goals")
    assert goals.status_code == 200, goals.text
    assert len(goals.json()["goals"]) == 1
    assert all(
        item["title"] != "Foreign goal" for item in goals.json()["goals"]
    )

    coaching = client.get("/api/staff/me/performance/coaching")
    assert coaching.status_code == 200, coaching.text
    assert len(coaching.json()["coaching_records"]) == 1
    assert len(coaching.json()["peer_feedback"]) == 1

    recognition = client.get("/api/staff/me/performance/recognition")
    assert recognition.status_code == 200, recognition.text
    assert [item["badge_name"] for item in recognition.json()["recognition"]] == [
        "Service Star"
    ]

    team = client.get("/api/manager/performance/team")
    assert team.status_code == 200, team.text
    team_staff = team.json()["staff"]
    assert {item["user_id"] for item in team_staff} == {staff.id, other_staff.id}
    assert next(item for item in team_staff if item["user_id"] == staff.id)[
        "overall_score"
    ] == 98.0
    declining = next(item for item in team_staff if item["user_id"] == other_staff.id)
    assert declining["performance_dropping"] is True
    assert declining["trend_basis"] == "score"
    assert declining["recent_trend_score"] == 68.0
    assert declining["previous_trend_score"] == 85.0


def test_manager_can_assign_goals_and_log_coaching_only_for_outlet_staff(
    performance_ctx,
):
    client = performance_ctx["client"]
    staff = performance_ctx["staff"]
    foreign_staff = performance_ctx["foreign_staff"]

    goal = client.post(
        "/api/manager/performance/goals",
        json={
            "user_id": staff.id,
            "title": "Improve ticket accuracy",
            "description": "Review the service checklist.",
            "target_value": 95,
            "deadline": (date.today() + timedelta(days=14)).isoformat(),
        },
    )
    assert goal.status_code == 201, goal.text
    assert goal.json()["goal"]["title"] == "Improve ticket accuracy"
    assert goal.json()["goal"]["current_value"] == 0

    coaching = client.post(
        "/api/manager/performance/coaching",
        json={
            "user_id": staff.id,
            "feedback_type": "constructive",
            "notes": "Review order handoff during the next shift.",
            "follow_up_date": (date.today() + timedelta(days=7)).isoformat(),
        },
    )
    assert coaching.status_code == 201, coaching.text
    assert coaching.json()["coaching_record"]["feedback_type"] == "constructive"

    for path, payload in (
        (
            "/api/manager/performance/goals",
            {
                "user_id": foreign_staff.id,
                "title": "Foreign outlet goal",
                "target_value": 10,
            },
        ),
        (
            "/api/manager/performance/coaching",
            {
                "user_id": foreign_staff.id,
                "feedback_type": "positive",
                "notes": "Must remain out of scope.",
            },
        ),
    ):
        response = client.post(path, json=payload)
        assert response.status_code == 404, response.text


def test_company_and_super_ceo_can_configure_kpis_and_cycles(performance_ctx):
    client = performance_ctx["client"]

    current_kpis = client.get("/api/company-ceo/performance/kpis")
    assert current_kpis.status_code == 200, current_kpis.text
    assert current_kpis.json()["roles"] == ["Chef"]

    over_weight = client.post(
        "/api/company-ceo/performance/kpis",
        json={
            "role_name": "Chef",
            "kpi_name": "Food Quality",
            "weight_percentage": 10,
            "target_value": 95,
            "unit": "percent",
        },
    )
    assert over_weight.status_code == 422, over_weight.text

    updated = client.post(
        "/api/company-ceo/performance/kpis",
        json={
            "role_name": "Chef",
            "kpi_name": "Sales Handled",
            "weight_percentage": 50,
            "target_value": 1200,
            "unit": "INR",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["total_weight_percentage"] == 90
    assert updated.json()["weights_complete"] is False

    cycle = client.post(
        "/api/company-ceo/performance/cycles",
        json={
            "name": "Q4 2026",
            "start_date": "2026-10-01",
            "end_date": "2026-12-31",
        },
    )
    assert cycle.status_code == 201, cycle.text
    assert cycle.json()["cycle"]["status"] == "active"

    duplicate_cycle = client.post(
        "/api/company-ceo/performance/cycles",
        json={
            "name": "q4 2026",
            "start_date": "2026-10-01",
            "end_date": "2026-12-31",
        },
    )
    assert duplicate_cycle.status_code == 409, duplicate_cycle.text

    companies = client.get("/api/super-ceo/performance/companies")
    assert companies.status_code == 200, companies.text
    assert [item["id"] for item in companies.json()["companies"]] == [1, 2]

    group_kpis = client.get(
        "/api/super-ceo/performance/kpis",
        params={"company_id": 2},
    )
    assert group_kpis.status_code == 200, group_kpis.text
    assert group_kpis.json()["company_name"] == "Other Company"
    assert [
        (item["role_name"], item["kpi_name"], item["target_value"])
        for item in group_kpis.json()["kpis"]
    ] == [("Chef", "Sales Handled", 1.0)]

    group_cycles = client.get(
        "/api/super-ceo/performance/cycles",
        params={"company_id": 2},
    )
    assert group_cycles.status_code == 200, group_cycles.text
    assert group_cycles.json()["cycles"] == []


def test_calculator_returns_null_ratios_for_zero_hours_and_rejects_unknown_kpi(
    performance_ctx,
):
    db = performance_ctx["db"]
    staff = performance_ctx["other_staff"]
    cycle = performance_ctx["cycle"]
    db.add(
        DailyPerformanceSnapshot(
            company_id=1,
            outlet_id=10,
            role_name="Chef",
            user_id=staff.id,
            date=date.today() + timedelta(days=1),
            sales_handled=0,
            covers_handled=0,
            hours_worked=0,
            ticket_time_mins=0,
            order_accuracy_pct=0,
        )
    )
    db.add(
        RoleKPI(
            company_id=1,
            role_name="Chef",
            kpi_name="Unmapped subjective KPI",
            weight_percentage=Decimal("1"),
            target_value=Decimal("1"),
            unit="score",
        )
    )
    db.commit()

    calculator = PerformanceCalculator(db)
    productivity = calculator.calculate_productivity(
        user_id=staff.id,
        company_id=1,
        outlet_id=10,
        role_name="Chef",
        start_date=date.today() + timedelta(days=1),
        end_date=date.today() + timedelta(days=1),
    )
    assert productivity.splh is None
    assert productivity.cplh is None
    with pytest.raises(UnsupportedPerformanceKPI):
        calculator.calculate_scorecard(
            user_id=staff.id,
            company_id=1,
            outlet_id=10,
            role_name="Chef",
            cycle=cycle,
        )


def test_anomaly_detector_compares_three_days_to_preceding_thirty_days(performance_ctx):
    from app.services.performance_anomaly import PerformanceAnomalyDetector

    db = performance_ctx["db"]
    staff = _user(db, 102, "staff-102", 1, 10, "Chef")
    today = date.today()
    db.add_all(
        [
            DailyPerformanceSnapshot(
                company_id=1,
                outlet_id=10,
                role_name="Chef",
                user_id=staff.id,
                date=today - timedelta(days=offset),
                sales_handled=100 if offset > 2 else 80,
                covers_handled=10 if offset > 2 else 8,
                hours_worked=1,
                ticket_time_mins=10,
                order_accuracy_pct=95,
            )
            for offset in range(0, 33)
        ]
    )
    db.commit()

    anomalies = PerformanceAnomalyDetector(db).detect(
        user_id=staff.id,
        company_id=1,
        outlet_id=10,
        as_of=today,
    )
    assert {item.metric_name for item in anomalies} == {"splh", "cplh"}
    assert all(item.drop_percentage == Decimal("20.00") for item in anomalies)
    assert all(item.baseline_days == 30 for item in anomalies)
    assert all(item.recent_days == 3 for item in anomalies)
    response = performance_ctx["client"].post(
        "/api/manager/performance/simulate-anomaly",
        json={"user_id": staff.id, "metric_name": "splh"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["simulated"] is False
    assert response.json()["alert"]["source"] == "detected"


def test_manager_can_simulate_list_and_resolve_only_outlet_alerts(performance_ctx):
    client = performance_ctx["client"]
    staff = performance_ctx["staff"]
    foreign_staff = performance_ctx["foreign_staff"]

    simulated = client.post(
        "/api/manager/performance/simulate-anomaly",
        json={"user_id": staff.id, "metric_name": "splh"},
    )
    assert simulated.status_code == 201, simulated.text
    alert = simulated.json()["alert"]
    assert alert["source"] == "simulated"
    assert alert["drop_percentage"] == 18

    pending = client.get("/api/manager/performance/alerts")
    assert pending.status_code == 200, pending.text
    assert [item["id"] for item in pending.json()["alerts"]] == [alert["id"]]
    assert pending.json()["alerts"][0]["staff_name"] == "staff-100 Example"

    cross_outlet = client.post(
        "/api/manager/performance/simulate-anomaly",
        json={"user_id": foreign_staff.id, "metric_name": "splh"},
    )
    assert cross_outlet.status_code == 404

    resolved = client.put(
        f"/api/manager/performance/alerts/{alert['id']}/resolve"
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["alert"]["status"] == "resolved"
    assert client.get("/api/manager/performance/alerts").json()["alerts"] == []


def test_staff_guest_feedback_is_limited_to_current_staff_and_recent_period(
    performance_ctx,
):
    db = performance_ctx["db"]
    staff = performance_ctx["staff"]
    foreign_staff = performance_ctx["foreign_staff"]
    today = date.today()
    db.add_all(
        [
            GuestFeedback(
                company_id=1,
                user_id=staff.id,
                outlet_id=10,
                csat_score=5,
                comment="Great service!",
                date=today,
            ),
            GuestFeedback(
                company_id=1,
                user_id=staff.id,
                outlet_id=10,
                csat_score=3,
                comment="Slow ticket time",
                date=today - timedelta(days=10),
            ),
            GuestFeedback(
                company_id=1,
                user_id=staff.id,
                outlet_id=10,
                csat_score=1,
                comment="Outside reporting period",
                date=today - timedelta(days=40),
            ),
            GuestFeedback(
                company_id=2,
                user_id=foreign_staff.id,
                outlet_id=20,
                csat_score=1,
                comment="Foreign tenant feedback",
                date=today,
            ),
        ]
    )
    db.commit()

    response = performance_ctx["client"].get(
        "/api/staff/me/performance/guest-feedback"
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["feedback_count"] == 2
    assert data["average_csat"] == 4.0
    assert [item["comment"] for item in data["items"]] == [
        "Great service!",
        "Slow ticket time",
    ]
