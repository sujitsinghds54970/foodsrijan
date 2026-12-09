from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)

from app.database import Base


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'blocked')",
            name="ck_tasks_status",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_tasks_priority",
        ),
        Index("ix_tasks_outlet_status_due", "company_id", "outlet_id", "status", "due_date"),
        Index("ix_tasks_assignee_status", "assigned_to", "status"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    due_date = Column(DateTime, nullable=True)
    priority = Column(String(16), nullable=False, default="medium", server_default="medium")
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    proof_required = Column(Boolean, nullable=False, default=False, server_default="false")
    proof_photo_url = Column(String(2048), nullable=True)
    blocked_reason = Column(Text, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now(),
    )


class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint("target_value > 0", name="ck_goals_target_positive"),
        CheckConstraint("current_value >= 0", name="ck_goals_current_nonnegative"),
        CheckConstraint(
            "status IN ('active', 'completed', 'cancelled')",
            name="ck_goals_status",
        ),
        Index("ix_goals_company_status_deadline", "company_id", "status", "deadline"),
        Index("ix_goals_assignee_status", "assigned_to", "status"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    metric_type = Column(String(40), nullable=False)
    target_value = Column(Float, nullable=False)
    current_value = Column(Float, nullable=False, default=0, server_default="0")
    deadline = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="active", server_default="active")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now(),
    )


class GoalProgressUpdate(Base):
    __tablename__ = "goal_progress_updates"
    __table_args__ = (
        CheckConstraint("current_value >= 0", name="ck_goal_updates_current_nonnegative"),
        Index("ix_goal_progress_goal_created", "goal_id", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    current_value = Column(Float, nullable=False)
    note = Column(Text, nullable=True)
    proof_photo_url = Column(String(2048), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
