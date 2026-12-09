from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)

from app.database import Base


class TrainingCategory(Base):
    __tablename__ = "training_categories"
    __table_args__ = (
        Index("ix_training_categories_scope", "company_id", "outlet_id", "name"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)


class Course(Base):
    __tablename__ = "training_courses"
    __table_args__ = (
        CheckConstraint("duration_minutes >= 0", name="ck_training_course_duration_nonnegative"),
        Index("ix_training_courses_scope_role", "company_id", "outlet_id", "target_role"),
        Index("ix_training_courses_category", "category_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    category_id = Column(Integer, ForeignKey("training_categories.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    duration_minutes = Column(Integer, nullable=False, default=0, server_default="0")
    is_mandatory = Column(Boolean, nullable=False, default=False, server_default="false")
    content_url = Column(String(2048), nullable=True)
    target_role = Column(String(80), nullable=False, default="All", server_default="All")


class CourseModule(Base):
    __tablename__ = "training_course_modules"
    __table_args__ = (
        CheckConstraint("module_order >= 0", name="ck_training_module_order_nonnegative"),
        CheckConstraint(
            "content_type IN ('video', 'text', 'pdf')",
            name="ck_training_module_content_type",
        ),
        UniqueConstraint("course_id", "module_order", name="uq_training_module_course_order"),
        Index("ix_training_course_modules_course", "course_id", "module_order"),
    )

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("training_courses.id"), nullable=False)
    title = Column(String(200), nullable=False)
    content_type = Column(String(16), nullable=False)
    content_url = Column(String(2048), nullable=True)
    module_order = Column("module_order", Integer, nullable=False)


class TrainingSession(Base):
    __tablename__ = "training_sessions"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="ck_training_session_time_order"),
        Index("ix_training_sessions_outlet_date", "company_id", "outlet_id", "date"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("training_courses.id"), nullable=False, index=True)
    trainer_name = Column(String(160), nullable=False)
    session_date = Column("date", Date, nullable=False, index=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    location_or_link = Column(String(1000), nullable=False)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)


class TrainingProgram(Base):
    __tablename__ = "training_programs"
    __table_args__ = (
        Index("ix_training_programs_scope", "company_id", "outlet_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)


class Badge(Base):
    __tablename__ = "training_badges"
    __table_args__ = (
        UniqueConstraint("company_id", "program_id", name="uq_training_badge_company_program"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    program_id = Column(
        Integer,
        ForeignKey("training_programs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name = Column(String(160), nullable=False)
    icon_url = Column(String(2048), nullable=True)
    criteria = Column(JSON, nullable=False, default=dict, server_default=text("'{}'"))


class UserBadge(Base):
    __tablename__ = "training_user_badges"
    __table_args__ = (
        UniqueConstraint("user_id", "badge_id", name="uq_training_user_badge"),
        Index("ix_training_user_badges_user_earned", "user_id", "earned_at"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    badge_id = Column(Integer, ForeignKey("training_badges.id", ondelete="CASCADE"), nullable=False, index=True)
    earned_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class ProgramCourse(Base):
    __tablename__ = "training_program_courses"
    __table_args__ = (
        CheckConstraint("sequence >= 0", name="ck_training_program_course_sequence_nonnegative"),
        UniqueConstraint("program_id", "course_id", name="uq_training_program_course"),
        UniqueConstraint("program_id", "sequence", name="uq_training_program_sequence"),
    )

    program_id = Column(
        Integer, ForeignKey("training_programs.id", ondelete="CASCADE"), primary_key=True
    )
    course_id = Column(
        Integer, ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True
    )
    sequence = Column(Integer, nullable=False)


class TrainingAssignment(Base):
    __tablename__ = "training_assignments"
    __table_args__ = (
        CheckConstraint(
            "(course_id IS NOT NULL AND program_id IS NULL) OR "
            "(course_id IS NULL AND program_id IS NOT NULL)",
            name="ck_training_assignment_single_target",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'overdue')",
            name="ck_training_assignment_status",
        ),
        Index("ix_training_assignments_staff_status", "company_id", "outlet_id", "user_id", "status"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("training_courses.id"), nullable=True, index=True)
    program_id = Column(Integer, ForeignKey("training_programs.id"), nullable=True, index=True)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    due_date = Column(Date, nullable=True)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("CURRENT_TIMESTAMP"))


class TrainingAutomationRule(Base):
    __tablename__ = "training_automation_rules"
    __table_args__ = (
        CheckConstraint("due_days BETWEEN 0 AND 365", name="ck_training_automation_due_days"),
        UniqueConstraint("company_id", "role_name", name="uq_training_automation_company_role"),
        Index("ix_training_automation_company_active", "company_id", "is_active"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    role_name = Column(String(80), nullable=False)
    program_id = Column(Integer, ForeignKey("training_programs.id"), nullable=False, index=True)
    due_days = Column(Integer, nullable=False, default=30, server_default="30")
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )


class Certification(Base):
    __tablename__ = "training_certifications"
    __table_args__ = (
        Index("ix_training_certifications_staff_expiry", "company_id", "user_id", "expiry_date"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    issued_date = Column(Date, nullable=True)
    expiry_date = Column(Date, nullable=True)
    certificate_url = Column(String(2048), nullable=True)


class CompetencyFramework(Base):
    __tablename__ = "training_competency_frameworks"
    __table_args__ = (
        CheckConstraint("required_level BETWEEN 1 AND 5", name="ck_training_required_level_range"),
        UniqueConstraint("company_id", "outlet_id", "role_name", "skill_name", name="uq_training_role_skill"),
        Index("ix_training_competency_role", "company_id", "outlet_id", "role_name"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    role_name = Column(String(80), nullable=False)
    skill_name = Column(String(120), nullable=False)
    required_level = Column(Integer, nullable=False)
    next_role_name = Column(String(80), nullable=True)
    required_competencies = Column(JSON, nullable=False, default=list, server_default=text("'[]'"))


class EmployeeCompetency(Base):
    __tablename__ = "training_employee_competencies"
    __table_args__ = (
        CheckConstraint("current_level BETWEEN 1 AND 5", name="ck_training_current_level_range"),
        UniqueConstraint("company_id", "user_id", "skill_name", name="uq_training_employee_skill"),
        Index("ix_training_employee_competencies_user", "company_id", "outlet_id", "user_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    skill_name = Column(String(120), nullable=False)
    current_level = Column(Integer, nullable=False)
    last_assessed_date = Column(Date, nullable=True)
    assessed_by = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    assessment_checklist = Column(JSON, nullable=False, default=list, server_default="[]")
    is_signed_off = Column(Boolean, nullable=False, default=False, server_default="false")


class CourseCompetency(Base):
    __tablename__ = "training_course_competencies"
    __table_args__ = (
        UniqueConstraint("course_id", "skill_name", name="uq_training_course_skill"),
    )

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("training_courses.id", ondelete="CASCADE"), nullable=False)
    skill_name = Column(String(120), nullable=False)


class Assessment(Base):
    __tablename__ = "training_assessments"
    __table_args__ = (
        CheckConstraint("passing_score BETWEEN 0 AND 100", name="ck_training_assessment_passing_score"),
        Index("ix_training_assessments_course", "company_id", "course_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("training_courses.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    passing_score = Column(Integer, nullable=False)
    questions_json = Column(JSON, nullable=False, default=list, server_default="[]")


class AssessmentResult(Base):
    __tablename__ = "training_assessment_results"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_training_assessment_result_score"),
        Index("ix_training_assessment_results_user", "company_id", "outlet_id", "user_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assessment_id = Column(Integer, ForeignKey("training_assessments.id"), nullable=False, index=True)
    score = Column(Integer, nullable=False)
    passed = Column(Boolean, nullable=False, default=False, server_default="false")
    attempt_date = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("CURRENT_TIMESTAMP"))


class TrainingProgress(Base):
    __tablename__ = "training_progress"
    __table_args__ = (
        Index("uq_training_progress_course_completion", "company_id", "user_id", "course_id", unique=True, sqlite_where=text("module_id IS NULL"), postgresql_where=text("module_id IS NULL")),
        Index("uq_training_progress_module_completion", "company_id", "user_id", "course_id", "module_id", unique=True, sqlite_where=text("module_id IS NOT NULL"), postgresql_where=text("module_id IS NOT NULL")),
        Index("ix_training_progress_scope", "company_id", "outlet_id", "user_id", "course_id"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    outlet_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    course_id = Column(Integer, ForeignKey("training_courses.id"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("training_course_modules.id"), nullable=True)
    completed_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=text("CURRENT_TIMESTAMP"))
