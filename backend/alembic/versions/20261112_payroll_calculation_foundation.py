"""Add configurable statutory payroll calculation tables.

Revision ID: 20261112_payroll_calc
Revises: 20261111_workforce
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261112_payroll_calc"
down_revision = "20261111_workforce"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE payrollrunstatus ADD VALUE IF NOT EXISTS 'Paid'")
    op.add_column(
        "payroll_runs",
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=True),
    )
    op.execute(
        """
        UPDATE payroll_runs AS payroll
        SET company_id = branches.company_id
        FROM branches
        WHERE payroll.branch_id = branches.id
          AND payroll.company_id IS NULL
        """
    )
    op.alter_column("payroll_runs", "branch_id", existing_type=sa.Integer(), nullable=True)
    op.create_index("ix_payroll_runs_company_id", "payroll_runs", ["company_id"])
    op.create_check_constraint(
        "ck_payroll_runs_company_or_branch",
        "payroll_runs",
        "company_id IS NOT NULL OR branch_id IS NOT NULL",
    )

    op.create_table(
        "salary_structures",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("basic_salary", sa.DECIMAL(12, 2), nullable=False),
        sa.Column("hra", sa.DECIMAL(12, 2), nullable=False, server_default="0"),
        sa.Column("other_allowances", sa.DECIMAL(12, 2), nullable=False, server_default="0"),
        sa.Column("pf_applicable", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("esi_applicable", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("pt_state", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "user_id", name="uq_salary_structure_company_user"),
        sa.CheckConstraint("basic_salary >= 0", name="ck_salary_structure_basic_nonnegative"),
        sa.CheckConstraint("hra >= 0", name="ck_salary_structure_hra_nonnegative"),
        sa.CheckConstraint(
            "other_allowances >= 0",
            name="ck_salary_structure_allowances_nonnegative",
        ),
    )
    op.create_index(
        "ix_salary_structures_company_user",
        "salary_structures",
        ["company_id", "user_id"],
    )

    op.create_table(
        "statutory_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("pf_employee_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0.12"),
        sa.Column("pf_employer_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0.12"),
        sa.Column("pf_wage_ceiling", sa.DECIMAL(12, 2), nullable=True, server_default="15000"),
        sa.Column("esi_employee_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0.0075"),
        sa.Column("esi_employer_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0.0325"),
        sa.Column("esi_wage_ceiling", sa.DECIMAL(12, 2), nullable=False, server_default="21000"),
        sa.Column(
            "pt_slabs",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
        sa.Column("tds_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0"),
        sa.Column(
            "allowance_wage_cap_ratio",
            sa.DECIMAL(7, 6),
            nullable=False,
            server_default="0.5",
        ),
        sa.Column("regular_hours_per_day", sa.DECIMAL(6, 2), nullable=False, server_default="8"),
        sa.Column("monthly_divisor_days", sa.DECIMAL(6, 2), nullable=False, server_default="26"),
        sa.Column("overtime_multiplier", sa.DECIMAL(7, 4), nullable=False, server_default="2"),
        sa.Column("gratuity_accrual_rate", sa.DECIMAL(7, 6), nullable=False, server_default="0.0481"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("state", "effective_date", name="uq_statutory_rule_state_effective"),
        sa.CheckConstraint(
            "pf_employee_rate >= 0 AND pf_employee_rate <= 1",
            name="ck_stat_rule_pf_employee_rate",
        ),
        sa.CheckConstraint(
            "pf_employer_rate >= 0 AND pf_employer_rate <= 1",
            name="ck_stat_rule_pf_employer_rate",
        ),
        sa.CheckConstraint(
            "esi_employee_rate >= 0 AND esi_employee_rate <= 1",
            name="ck_stat_rule_esi_employee_rate",
        ),
        sa.CheckConstraint(
            "esi_employer_rate >= 0 AND esi_employer_rate <= 1",
            name="ck_stat_rule_esi_employer_rate",
        ),
        sa.CheckConstraint("tds_rate >= 0 AND tds_rate <= 1", name="ck_stat_rule_tds_rate"),
        sa.CheckConstraint(
            "allowance_wage_cap_ratio >= 0 AND allowance_wage_cap_ratio <= 1",
            name="ck_stat_rule_allowance_cap_ratio",
        ),
        sa.CheckConstraint("regular_hours_per_day > 0", name="ck_stat_rule_regular_hours_positive"),
        sa.CheckConstraint("monthly_divisor_days > 0", name="ck_stat_rule_divisor_positive"),
        sa.CheckConstraint(
            "overtime_multiplier >= 0",
            name="ck_stat_rule_overtime_multiplier_nonnegative",
        ),
        sa.CheckConstraint(
            "gratuity_accrual_rate >= 0 AND gratuity_accrual_rate <= 1",
            name="ck_stat_rule_gratuity_rate",
        ),
    )
    op.create_index(
        "ix_statutory_rules_state_effective",
        "statutory_rules",
        ["state", "effective_date"],
    )

    op.create_table(
        "payslips",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payroll_run_id", sa.Integer(), sa.ForeignKey("payroll_runs.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("total_gross", sa.DECIMAL(14, 2), nullable=False),
        sa.Column("total_deductions", sa.DECIMAL(14, 2), nullable=False),
        sa.Column("net_pay", sa.DECIMAL(14, 2), nullable=False),
        sa.Column("employer_pf", sa.DECIMAL(12, 2), nullable=False, server_default="0"),
        sa.Column("employer_esi", sa.DECIMAL(12, 2), nullable=False, server_default="0"),
        sa.Column("gratuity_accrual", sa.DECIMAL(12, 2), nullable=False, server_default="0"),
        sa.Column("total_ctc", sa.DECIMAL(14, 2), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("pdf_url", sa.String(length=2048), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("payroll_run_id", "user_id", name="uq_payslip_run_user"),
        sa.CheckConstraint("total_gross >= 0", name="ck_payslip_gross_nonnegative"),
        sa.CheckConstraint("total_deductions >= 0", name="ck_payslip_deductions_nonnegative"),
        sa.CheckConstraint("status IN ('pending', 'paid')", name="ck_payslip_status"),
    )
    op.create_index("ix_payslips_payroll_run_id", "payslips", ["payroll_run_id"])
    op.create_index("ix_payslips_user_id", "payslips", ["user_id"])
    op.create_index("ix_payslips_user_status", "payslips", ["user_id", "status"])

    op.create_table(
        "payslip_earnings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payslip_id", sa.Integer(), sa.ForeignKey("payslips.id"), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("amount", sa.DECIMAL(12, 2), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.CheckConstraint(
            "type IN ('basic', 'hra', 'allowance', 'overtime', 'incentive', 'tips')",
            name="ck_payslip_earning_type",
        ),
        sa.CheckConstraint("amount >= 0", name="ck_payslip_earning_amount_nonnegative"),
    )
    op.create_index("ix_payslip_earnings_payslip", "payslip_earnings", ["payslip_id"])

    op.create_table(
        "payslip_deductions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payslip_id", sa.Integer(), sa.ForeignKey("payslips.id"), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("amount", sa.DECIMAL(12, 2), nullable=False),
        sa.Column(
            "calculation_rule_applied",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.CheckConstraint(
            "type IN ('pf', 'esi', 'pt', 'tds', 'advance')",
            name="ck_payslip_deduction_type",
        ),
        sa.CheckConstraint("amount >= 0", name="ck_payslip_deduction_amount_nonnegative"),
    )
    op.create_index("ix_payslip_deductions_payslip", "payslip_deductions", ["payslip_id"])


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM payroll_runs WHERE branch_id IS NULL) THEN
                RAISE EXCEPTION
                    'Cannot downgrade payroll calculation foundation while company-wide payroll runs exist';
            END IF;
        END;
        $$;
        """
    )
    op.drop_index("ix_payslip_deductions_payslip", table_name="payslip_deductions")
    op.drop_table("payslip_deductions")
    op.drop_index("ix_payslip_earnings_payslip", table_name="payslip_earnings")
    op.drop_table("payslip_earnings")
    op.drop_index("ix_payslips_user_status", table_name="payslips")
    op.drop_index("ix_payslips_user_id", table_name="payslips")
    op.drop_index("ix_payslips_payroll_run_id", table_name="payslips")
    op.drop_table("payslips")
    op.drop_index("ix_statutory_rules_state_effective", table_name="statutory_rules")
    op.drop_table("statutory_rules")
    op.drop_index("ix_salary_structures_company_user", table_name="salary_structures")
    op.drop_table("salary_structures")
    op.drop_constraint("ck_payroll_runs_company_or_branch", "payroll_runs", type_="check")
    op.drop_index("ix_payroll_runs_company_id", table_name="payroll_runs")
    op.alter_column("payroll_runs", "branch_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("payroll_runs", "company_id")
