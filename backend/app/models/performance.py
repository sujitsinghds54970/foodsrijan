from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)

from app.database import Base


class PerformanceCycle(Base):
    __tablename__ = "performance_cycles"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_performance_cycle_dates"),
        CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_performance_cycle_status",
        ),
        Index(
            "ix_performance_cycles_scope_status",
            "company_id",
            "outlet_id",
            "role_name",
            "status",
            "start_date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    role_name = Column(String(80), nullable=True)
    name = Column(String(120), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="active", server_default="active")


class RoleKPI(Base):
    __tablename__ = "performance_role_kpis"
    __table_args__ = (
        CheckConstraint(
            "weight_percentage BETWEEN 0 AND 100",
            name="ck_performance_kpi_weight_range",
        ),
        CheckConstraint("target_value > 0", name="ck_performance_kpi_target_positive"),
        UniqueConstraint(
            "company_id",
            "outlet_id",
            "role_name",
            "kpi_name",
            name="uq_performance_kpi_scope_role_name",
        ),
        Index(
            "ix_performance_role_kpis_scope_role",
            "company_id",
            "outlet_id",
            "role_name",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    role_name = Column(String(80), nullable=False)
    kpi_name = Column(String(120), nullable=False)
    weight_percentage = Column(Numeric(5, 2), nullable=False)
    target_value = Column(Numeric(14, 2), nullable=False)
    unit = Column(String(40), nullable=False)


class EmployeeGoal(Base):
    __tablename__ = "performance_employee_goals"
    __table_args__ = (
        CheckConstraint("target_value > 0", name="ck_performance_goal_target_positive"),
        CheckConstraint(
            "current_value >= 0",
            name="ck_performance_goal_current_nonnegative",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'achieved', 'missed')",
            name="ck_performance_goal_status",
        ),
        Index(
            "ix_performance_goals_staff_status",
            "company_id",
            "outlet_id",
            "user_id",
            "status",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    target_value = Column(Numeric(14, 2), nullable=False)
    current_value = Column(
        Numeric(14, 2),
        nullable=False,
        default=0,
        server_default="0",
    )
    deadline = Column(Date, nullable=True)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class DailyPerformanceSnapshot(Base):
    __tablename__ = "performance_daily_snapshots"
    __table_args__ = (
        CheckConstraint("sales_handled >= 0", name="ck_performance_sales_nonnegative"),
        CheckConstraint("covers_handled >= 0", name="ck_performance_covers_nonnegative"),
        CheckConstraint("hours_worked >= 0", name="ck_performance_hours_nonnegative"),
        CheckConstraint("ticket_time_mins >= 0", name="ck_performance_ticket_time_nonnegative"),
        CheckConstraint(
            "order_accuracy_pct BETWEEN 0 AND 100",
            name="ck_performance_accuracy_range",
        ),
        UniqueConstraint(
            "company_id",
            "outlet_id",
            "user_id",
            "date",
            name="uq_performance_snapshot_staff_day",
        ),
        Index(
            "ix_performance_snapshots_staff_date",
            "company_id",
            "outlet_id",
            "user_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    sales_handled = Column(Numeric(14, 2), nullable=False, default=0, server_default="0")
    covers_handled = Column(Integer, nullable=False, default=0, server_default="0")
    hours_worked = Column(Numeric(8, 2), nullable=False, default=0, server_default="0")
    ticket_time_mins = Column(Numeric(8, 2), nullable=False, default=0, server_default="0")
    order_accuracy_pct = Column(Numeric(5, 2), nullable=False, default=0, server_default="0")


class EmployeeScorecard(Base):
    __tablename__ = "performance_employee_scorecards"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'finalized')",
            name="ck_performance_scorecard_status",
        ),
        UniqueConstraint(
            "company_id",
            "outlet_id",
            "user_id",
            "cycle_id",
            name="uq_performance_scorecard_staff_cycle",
        ),
        Index(
            "ix_performance_scorecards_scope_role",
            "company_id",
            "outlet_id",
            "role_name",
            "cycle_id",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    cycle_id = Column(
        Integer,
        ForeignKey("performance_cycles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    overall_score = Column(Numeric(8, 2), nullable=True)
    kpi_breakdown = Column(JSON, nullable=False, default=list, server_default="[]")
    manager_remarks = Column(Text, nullable=True)
    status = Column(String(16), nullable=False, default="draft", server_default="draft")


class CoachingRecord(Base):
    __tablename__ = "performance_coaching_records"
    __table_args__ = (
        CheckConstraint(
            "feedback_type IN ('positive', 'constructive')",
            name="ck_performance_coaching_feedback_type",
        ),
        Index(
            "ix_performance_coaching_staff_date",
            "company_id",
            "outlet_id",
            "user_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    manager_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(Date, nullable=False, index=True)
    feedback_type = Column(String(16), nullable=False)
    notes = Column(Text, nullable=False)
    follow_up_date = Column(Date, nullable=True)


class CoachingAlert(Base):
    __tablename__ = "performance_coaching_alerts"
    __table_args__ = (
        CheckConstraint(
            "metric_name IN ('splh', 'cplh')",
            name="ck_performance_alert_metric",
        ),
        CheckConstraint(
            "drop_percentage > 15 AND drop_percentage <= 100",
            name="ck_performance_alert_drop_range",
        ),
        CheckConstraint(
            "status IN ('pending', 'resolved')",
            name="ck_performance_alert_status",
        ),
        CheckConstraint(
            "source IN ('detected', 'simulated')",
            name="ck_performance_alert_source",
        ),
        Index(
            "ux_performance_pending_alert_staff_metric",
            "company_id",
            "outlet_id",
            "user_id",
            "metric_name",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ix_performance_alert_outlet_status",
            "company_id",
            "outlet_id",
            "status",
            "created_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    metric_name = Column(String(16), nullable=False)
    drop_percentage = Column(Numeric(6, 2), nullable=False)
    baseline_value = Column(Numeric(14, 2), nullable=False)
    recent_value = Column(Numeric(14, 2), nullable=False)
    baseline_start_date = Column(Date, nullable=False)
    baseline_end_date = Column(Date, nullable=False)
    recent_start_date = Column(Date, nullable=False)
    recent_end_date = Column(Date, nullable=False)
    source = Column(String(16), nullable=False, default="detected", server_default="detected")
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class GuestFeedback(Base):
    __tablename__ = "performance_guest_feedback"
    __table_args__ = (
        CheckConstraint(
            "csat_score BETWEEN 1 AND 5",
            name="ck_performance_guest_feedback_csat_range",
        ),
        Index(
            "ix_performance_guest_feedback_staff_date",
            "company_id",
            "outlet_id",
            "user_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    csat_score = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    date = Column(Date, nullable=False, index=True)


class RecognitionRecord(Base):
    __tablename__ = "performance_recognition_records"
    __table_args__ = (
        Index(
            "ix_performance_recognition_staff_date",
            "company_id",
            "outlet_id",
            "user_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    awarded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    badge_name = Column(String(120), nullable=False)
    date = Column(Date, nullable=False, index=True)
    reason = Column(Text, nullable=False)


class PeerFeedback(Base):
    __tablename__ = "performance_peer_feedback"
    __table_args__ = (
        Index(
            "ix_performance_peer_feedback_staff_date",
            "company_id",
            "outlet_id",
            "user_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    given_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    feedback_text = Column(Text, nullable=False)
    date = Column(Date, nullable=False, index=True)
