"""Add Academy gamification, sessions, and career pathways.

Revision ID: 20261116_academy_engagement
Revises: 20261115_academy_auto
"""
from alembic import op
import sqlalchemy as sa


revision = "20261116_academy_engagement"
down_revision = "20261115_academy_auto"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("xp_points", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "training_competency_frameworks",
        sa.Column("next_role_name", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "training_competency_frameworks",
        sa.Column(
            "required_competencies",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )

    op.create_table(
        "training_badges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column(
            "program_id",
            sa.Integer(),
            sa.ForeignKey("training_programs.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("icon_url", sa.String(length=2048), nullable=True),
        sa.Column(
            "criteria",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.UniqueConstraint(
            "company_id",
            "program_id",
            name="uq_training_badge_company_program",
        ),
    )
    op.create_index("ix_training_badges_company_id", "training_badges", ["company_id"])
    op.create_index("ix_training_badges_program_id", "training_badges", ["program_id"])

    op.create_table(
        "training_user_badges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "badge_id",
            sa.Integer(),
            sa.ForeignKey("training_badges.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "earned_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("user_id", "badge_id", name="uq_training_user_badge"),
    )
    op.create_index("ix_training_user_badges_user_id", "training_user_badges", ["user_id"])
    op.create_index("ix_training_user_badges_badge_id", "training_user_badges", ["badge_id"])
    op.create_index(
        "ix_training_user_badges_user_earned",
        "training_user_badges",
        ["user_id", "earned_at"],
    )

    op.create_table(
        "training_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("training_courses.id"),
            nullable=False,
        ),
        sa.Column("trainer_name", sa.String(length=160), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("location_or_link", sa.String(length=1000), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.CheckConstraint(
            "end_time > start_time",
            name="ck_training_session_time_order",
        ),
    )
    op.create_index("ix_training_sessions_company_id", "training_sessions", ["company_id"])
    op.create_index("ix_training_sessions_course_id", "training_sessions", ["course_id"])
    op.create_index("ix_training_sessions_date", "training_sessions", ["date"])
    op.create_index("ix_training_sessions_outlet_id", "training_sessions", ["outlet_id"])
    op.create_index(
        "ix_training_sessions_outlet_date",
        "training_sessions",
        ["company_id", "outlet_id", "date"],
    )


def downgrade() -> None:
    op.drop_index("ix_training_sessions_outlet_date", table_name="training_sessions")
    op.drop_index("ix_training_sessions_outlet_id", table_name="training_sessions")
    op.drop_index("ix_training_sessions_date", table_name="training_sessions")
    op.drop_index("ix_training_sessions_course_id", table_name="training_sessions")
    op.drop_index("ix_training_sessions_company_id", table_name="training_sessions")
    op.drop_table("training_sessions")

    op.drop_index(
        "ix_training_user_badges_user_earned",
        table_name="training_user_badges",
    )
    op.drop_index("ix_training_user_badges_badge_id", table_name="training_user_badges")
    op.drop_index("ix_training_user_badges_user_id", table_name="training_user_badges")
    op.drop_table("training_user_badges")

    op.drop_index("ix_training_badges_program_id", table_name="training_badges")
    op.drop_index("ix_training_badges_company_id", table_name="training_badges")
    op.drop_table("training_badges")

    op.drop_column("training_competency_frameworks", "required_competencies")
    op.drop_column("training_competency_frameworks", "next_role_name")
    op.drop_column("users", "xp_points")
