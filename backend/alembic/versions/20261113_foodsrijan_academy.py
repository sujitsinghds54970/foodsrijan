"""Create FoodSrijan Academy training and competency tables.

Revision ID: 20261113_academy
Revises: 20261112_payroll_calc
"""
from alembic import op
import sqlalchemy as sa


revision = "20261113_academy"
down_revision = "20261112_payroll_calc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_training_categories_company_id", "training_categories", ["company_id"])
    op.create_index("ix_training_categories_outlet_id", "training_categories", ["outlet_id"])
    op.create_index(
        "ix_training_categories_scope",
        "training_categories",
        ["company_id", "outlet_id", "name"],
    )

    op.create_table(
        "training_courses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("training_categories.id"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("content_url", sa.String(length=2048), nullable=True),
        sa.Column("target_role", sa.String(length=80), nullable=False, server_default="All"),
        sa.CheckConstraint(
            "duration_minutes >= 0",
            name="ck_training_course_duration_nonnegative",
        ),
    )
    op.create_index("ix_training_courses_company_id", "training_courses", ["company_id"])
    op.create_index("ix_training_courses_outlet_id", "training_courses", ["outlet_id"])
    op.create_index("ix_training_courses_category", "training_courses", ["category_id"])
    op.create_index(
        "ix_training_courses_scope_role",
        "training_courses",
        ["company_id", "outlet_id", "target_role"],
    )

    op.create_table(
        "training_course_modules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("training_courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content_type", sa.String(length=16), nullable=False),
        sa.Column("content_url", sa.String(length=2048), nullable=True),
        sa.Column("module_order", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "module_order >= 0",
            name="ck_training_module_order_nonnegative",
        ),
        sa.CheckConstraint(
            "content_type IN ('video', 'text', 'pdf')",
            name="ck_training_module_content_type",
        ),
        sa.UniqueConstraint("course_id", "module_order", name="uq_training_module_course_order"),
    )
    op.create_index(
        "ix_training_course_modules_course",
        "training_course_modules",
        ["course_id", "module_order"],
    )

    op.create_table(
        "training_programs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_training_programs_company_id", "training_programs", ["company_id"])
    op.create_index("ix_training_programs_outlet_id", "training_programs", ["outlet_id"])
    op.create_index(
        "ix_training_programs_scope",
        "training_programs",
        ["company_id", "outlet_id"],
    )

    op.create_table(
        "training_program_courses",
        sa.Column(
            "program_id",
            sa.Integer(),
            sa.ForeignKey("training_programs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("training_courses.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "sequence >= 0",
            name="ck_training_program_course_sequence_nonnegative",
        ),
        sa.UniqueConstraint("program_id", "course_id", name="uq_training_program_course"),
        sa.UniqueConstraint("program_id", "sequence", name="uq_training_program_sequence"),
    )

    op.create_table(
        "training_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("training_courses.id"), nullable=True),
        sa.Column("program_id", sa.Integer(), sa.ForeignKey("training_programs.id"), nullable=True),
        sa.Column("assigned_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "(course_id IS NOT NULL AND program_id IS NULL) OR "
            "(course_id IS NULL AND program_id IS NOT NULL)",
            name="ck_training_assignment_single_target",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'overdue')",
            name="ck_training_assignment_status",
        ),
    )
    op.create_index("ix_training_assignments_company_id", "training_assignments", ["company_id"])
    op.create_index("ix_training_assignments_outlet_id", "training_assignments", ["outlet_id"])
    op.create_index("ix_training_assignments_user_id", "training_assignments", ["user_id"])
    op.create_index("ix_training_assignments_course_id", "training_assignments", ["course_id"])
    op.create_index("ix_training_assignments_program_id", "training_assignments", ["program_id"])
    op.create_index(
        "ix_training_assignments_staff_status",
        "training_assignments",
        ["company_id", "outlet_id", "user_id", "status"],
    )

    op.create_table(
        "training_certifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("issued_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("certificate_url", sa.String(length=2048), nullable=True),
    )
    op.create_index("ix_training_certifications_company_id", "training_certifications", ["company_id"])
    op.create_index("ix_training_certifications_outlet_id", "training_certifications", ["outlet_id"])
    op.create_index("ix_training_certifications_user_id", "training_certifications", ["user_id"])
    op.create_index(
        "ix_training_certifications_staff_expiry",
        "training_certifications",
        ["company_id", "user_id", "expiry_date"],
    )

    op.create_table(
        "training_competency_frameworks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.Column("required_level", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "required_level BETWEEN 1 AND 5",
            name="ck_training_required_level_range",
        ),
        sa.UniqueConstraint(
            "company_id",
            "outlet_id",
            "role_name",
            "skill_name",
            name="uq_training_role_skill",
        ),
    )
    op.create_index(
        "ix_training_competency_frameworks_company_id",
        "training_competency_frameworks",
        ["company_id"],
    )
    op.create_index(
        "ix_training_competency_frameworks_outlet_id",
        "training_competency_frameworks",
        ["outlet_id"],
    )
    op.create_index(
        "ix_training_competency_role",
        "training_competency_frameworks",
        ["company_id", "outlet_id", "role_name"],
    )

    op.create_table(
        "training_employee_competencies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.Column("current_level", sa.Integer(), nullable=False),
        sa.Column("last_assessed_date", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "current_level BETWEEN 1 AND 5",
            name="ck_training_current_level_range",
        ),
        sa.UniqueConstraint(
            "company_id",
            "user_id",
            "skill_name",
            name="uq_training_employee_skill",
        ),
    )
    op.create_index(
        "ix_training_employee_competencies_company_id",
        "training_employee_competencies",
        ["company_id"],
    )
    op.create_index(
        "ix_training_employee_competencies_outlet_id",
        "training_employee_competencies",
        ["outlet_id"],
    )
    op.create_index(
        "ix_training_employee_competencies_user_id",
        "training_employee_competencies",
        ["user_id"],
    )
    op.create_index(
        "ix_training_employee_competencies_user",
        "training_employee_competencies",
        ["company_id", "outlet_id", "user_id"],
    )

    op.create_table(
        "training_course_competencies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("training_courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.UniqueConstraint("course_id", "skill_name", name="uq_training_course_skill"),
    )

    op.create_table(
        "training_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("training_courses.id"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("passing_score", sa.Integer(), nullable=False),
        sa.Column("questions_json", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.CheckConstraint(
            "passing_score BETWEEN 0 AND 100",
            name="ck_training_assessment_passing_score",
        ),
    )
    op.create_index("ix_training_assessments_company_id", "training_assessments", ["company_id"])
    op.create_index("ix_training_assessments_course_id", "training_assessments", ["course_id"])
    op.create_index(
        "ix_training_assessments_course",
        "training_assessments",
        ["company_id", "course_id"],
    )

    op.create_table(
        "training_assessment_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("training_assessments.id"), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attempt_date", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "score BETWEEN 0 AND 100",
            name="ck_training_assessment_result_score",
        ),
    )
    op.create_index(
        "ix_training_assessment_results_company_id",
        "training_assessment_results",
        ["company_id"],
    )
    op.create_index(
        "ix_training_assessment_results_outlet_id",
        "training_assessment_results",
        ["outlet_id"],
    )
    op.create_index(
        "ix_training_assessment_results_user_id",
        "training_assessment_results",
        ["user_id"],
    )
    op.create_index(
        "ix_training_assessment_results_assessment_id",
        "training_assessment_results",
        ["assessment_id"],
    )
    op.create_index(
        "ix_training_assessment_results_user",
        "training_assessment_results",
        ["company_id", "outlet_id", "user_id"],
    )

    op.create_table(
        "training_progress",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("training_courses.id"), nullable=False),
        sa.Column(
            "module_id",
            sa.Integer(),
            sa.ForeignKey("training_course_modules.id"),
            nullable=True,
        ),
        sa.Column("completed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_training_progress_company_id", "training_progress", ["company_id"])
    op.create_index("ix_training_progress_outlet_id", "training_progress", ["outlet_id"])
    op.create_index("ix_training_progress_user_id", "training_progress", ["user_id"])
    op.create_index("ix_training_progress_course_id", "training_progress", ["course_id"])
    op.create_index(
        "ix_training_progress_scope",
        "training_progress",
        ["company_id", "outlet_id", "user_id", "course_id"],
    )
    op.create_index(
        "uq_training_progress_course_completion",
        "training_progress",
        ["company_id", "user_id", "course_id"],
        unique=True,
        postgresql_where=sa.text("module_id IS NULL"),
        sqlite_where=sa.text("module_id IS NULL"),
    )
    op.create_index(
        "uq_training_progress_module_completion",
        "training_progress",
        ["company_id", "user_id", "course_id", "module_id"],
        unique=True,
        postgresql_where=sa.text("module_id IS NOT NULL"),
        sqlite_where=sa.text("module_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("training_progress")
    op.drop_table("training_assessment_results")
    op.drop_table("training_assessments")
    op.drop_table("training_course_competencies")
    op.drop_table("training_employee_competencies")
    op.drop_table("training_competency_frameworks")
    op.drop_table("training_certifications")
    op.drop_table("training_assignments")
    op.drop_table("training_program_courses")
    op.drop_table("training_programs")
    op.drop_table("training_course_modules")
    op.drop_table("training_courses")
    op.drop_table("training_categories")
