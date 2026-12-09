from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    DECIMAL,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class PayrollRunStatus(str, enum.Enum):
    DRAFT = "Draft"
    READY = "Ready"
    APPROVED = "Approved"
    LOCKED = "Locked"
    PAID = "Paid"


class AdvanceStatus(str, enum.Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    DISBURSED = "Disbursed"


class ReimbursementStatus(str, enum.Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    PAID = "Paid"


class PayrollDisputeStatus(str, enum.Enum):
    OPEN = "Open"
    RESOLVED = "Resolved"


class EarningHead(Base):
    __tablename__ = "earning_heads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    is_fixed = Column(Boolean, nullable=False, default=True)
    taxable = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class SalaryGrade(Base):
    __tablename__ = "salary_grades"

    id = Column(Integer, primary_key=True, index=True)
    role = Column(String(120), nullable=False, index=True)
    grade_level = Column(Integer, nullable=False, index=True)
    base_salary = Column(DECIMAL(12, 2), nullable=False, default=0)
    min_salary = Column(DECIMAL(12, 2), nullable=False, default=0)
    max_salary = Column(DECIMAL(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class StaffSalaryConfig(Base):
    __tablename__ = "staff_salary_configs"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, unique=True, index=True)
    grade_id = Column(Integer, ForeignKey("salary_grades.id"), nullable=False)
    bank_account_number = Column(String(64), nullable=True)
    ifsc = Column(String(20), nullable=True)
    upi_id = Column(String(100), nullable=True)
    date_of_joining = Column(Date, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    staff_profile = relationship("StaffProfile")
    grade = relationship("SalaryGrade")


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (
        CheckConstraint(
            "company_id IS NOT NULL OR branch_id IS NOT NULL",
            name="ck_payroll_runs_company_or_branch",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True, index=True)
    month = Column(Integer, nullable=False, index=True)
    year = Column(Integer, nullable=False, index=True)
    status = Column(
        SQLEnum(
            PayrollRunStatus,
            values_callable=lambda statuses: [status.value for status in statuses],
            name="payrollrunstatus",
        ),
        nullable=False,
        default=PayrollRunStatus.DRAFT,
    )
    total_gross_pay = Column(DECIMAL(14, 2), nullable=False, default=0)
    total_deductions = Column(DECIMAL(14, 2), nullable=False, default=0)
    total_net_pay = Column(DECIMAL(14, 2), nullable=False, default=0)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    branch = relationship("Branch")
    company = relationship("Company")
    approver = relationship("User", foreign_keys=[approved_by])
    transactions = relationship("PayrollTransaction", back_populates="payroll_run", cascade="all, delete-orphan")
    locks = relationship("PayrollLock", back_populates="payroll_run", cascade="all, delete-orphan")


class SalaryStructure(Base):
    __tablename__ = "salary_structures"
    __table_args__ = (
        UniqueConstraint("company_id", "user_id", name="uq_salary_structure_company_user"),
        CheckConstraint("basic_salary >= 0", name="ck_salary_structure_basic_nonnegative"),
        CheckConstraint("hra >= 0", name="ck_salary_structure_hra_nonnegative"),
        CheckConstraint("other_allowances >= 0", name="ck_salary_structure_allowances_nonnegative"),
        Index("ix_salary_structures_company_user", "company_id", "user_id"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    basic_salary = Column(DECIMAL(12, 2), nullable=False)
    hra = Column(DECIMAL(12, 2), nullable=False, default=0, server_default="0")
    other_allowances = Column(DECIMAL(12, 2), nullable=False, default=0, server_default="0")
    pf_applicable = Column(Boolean, nullable=False, default=True, server_default="true")
    esi_applicable = Column(Boolean, nullable=False, default=True, server_default="true")
    pt_state = Column(String(64), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default="now()")
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default="now()",
    )

    user = relationship("User")
    company = relationship("Company")


class Payslip(Base):
    __tablename__ = "payslips"
    __table_args__ = (
        UniqueConstraint("payroll_run_id", "user_id", name="uq_payslip_run_user"),
        CheckConstraint("total_gross >= 0", name="ck_payslip_gross_nonnegative"),
        CheckConstraint("total_deductions >= 0", name="ck_payslip_deductions_nonnegative"),
        CheckConstraint("status IN ('pending', 'paid')", name="ck_payslip_status"),
        Index("ix_payslips_user_status", "user_id", "status"),
    )

    id = Column(Integer, primary_key=True)
    payroll_run_id = Column(Integer, ForeignKey("payroll_runs.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    total_gross = Column(DECIMAL(14, 2), nullable=False)
    total_deductions = Column(DECIMAL(14, 2), nullable=False)
    net_pay = Column(DECIMAL(14, 2), nullable=False)
    employer_pf = Column(DECIMAL(12, 2), nullable=False, default=0, server_default="0")
    employer_esi = Column(DECIMAL(12, 2), nullable=False, default=0, server_default="0")
    gratuity_accrual = Column(DECIMAL(12, 2), nullable=False, default=0, server_default="0")
    total_ctc = Column(DECIMAL(14, 2), nullable=False, default=0, server_default="0")
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    pdf_url = Column(String(2048), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default="now()")

    payroll_run = relationship("PayrollRun")
    user = relationship("User")
    earnings = relationship("PayslipEarning", back_populates="payslip", cascade="all, delete-orphan")
    deductions = relationship("PayslipDeduction", back_populates="payslip", cascade="all, delete-orphan")


class PayslipEarning(Base):
    __tablename__ = "payslip_earnings"
    __table_args__ = (
        CheckConstraint(
            "type IN ('basic', 'hra', 'allowance', 'overtime', 'incentive', 'tips')",
            name="ck_payslip_earning_type",
        ),
        CheckConstraint("amount >= 0", name="ck_payslip_earning_amount_nonnegative"),
        Index("ix_payslip_earnings_payslip", "payslip_id"),
    )

    id = Column(Integer, primary_key=True)
    payslip_id = Column(Integer, ForeignKey("payslips.id"), nullable=False)
    type = Column(String(24), nullable=False)
    amount = Column(DECIMAL(12, 2), nullable=False)
    source_reference = Column(String(255), nullable=True)

    payslip = relationship("Payslip", back_populates="earnings")


class PayslipDeduction(Base):
    __tablename__ = "payslip_deductions"
    __table_args__ = (
        CheckConstraint(
            "type IN ('pf', 'esi', 'pt', 'tds', 'advance')",
            name="ck_payslip_deduction_type",
        ),
        CheckConstraint("amount >= 0", name="ck_payslip_deduction_amount_nonnegative"),
        Index("ix_payslip_deductions_payslip", "payslip_id"),
    )

    id = Column(Integer, primary_key=True)
    payslip_id = Column(Integer, ForeignKey("payslips.id"), nullable=False)
    type = Column(String(24), nullable=False)
    amount = Column(DECIMAL(12, 2), nullable=False)
    calculation_rule_applied = Column(JSON, nullable=False, default=dict, server_default="{}")

    payslip = relationship("Payslip", back_populates="deductions")


class StatutoryRule(Base):
    __tablename__ = "statutory_rules"
    __table_args__ = (
        UniqueConstraint("state", "effective_date", name="uq_statutory_rule_state_effective"),
        CheckConstraint("pf_employee_rate >= 0 AND pf_employee_rate <= 1", name="ck_stat_rule_pf_employee_rate"),
        CheckConstraint("pf_employer_rate >= 0 AND pf_employer_rate <= 1", name="ck_stat_rule_pf_employer_rate"),
        CheckConstraint("esi_employee_rate >= 0 AND esi_employee_rate <= 1", name="ck_stat_rule_esi_employee_rate"),
        CheckConstraint("esi_employer_rate >= 0 AND esi_employer_rate <= 1", name="ck_stat_rule_esi_employer_rate"),
        CheckConstraint("tds_rate >= 0 AND tds_rate <= 1", name="ck_stat_rule_tds_rate"),
        CheckConstraint(
            "allowance_wage_cap_ratio >= 0 AND allowance_wage_cap_ratio <= 1",
            name="ck_stat_rule_allowance_cap_ratio",
        ),
        CheckConstraint("regular_hours_per_day > 0", name="ck_stat_rule_regular_hours_positive"),
        CheckConstraint("monthly_divisor_days > 0", name="ck_stat_rule_divisor_positive"),
        CheckConstraint("overtime_multiplier >= 0", name="ck_stat_rule_overtime_multiplier_nonnegative"),
        CheckConstraint("gratuity_accrual_rate >= 0 AND gratuity_accrual_rate <= 1", name="ck_stat_rule_gratuity_rate"),
        Index("ix_statutory_rules_state_effective", "state", "effective_date"),
    )

    id = Column(Integer, primary_key=True)
    state = Column(String(64), nullable=False)
    effective_date = Column(Date, nullable=False)
    pf_employee_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0.12")
    pf_employer_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0.12")
    pf_wage_ceiling = Column(DECIMAL(12, 2), nullable=True, server_default="15000")
    esi_employee_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0.0075")
    esi_employer_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0.0325")
    esi_wage_ceiling = Column(DECIMAL(12, 2), nullable=False, server_default="21000")
    pt_slabs = Column(JSON, nullable=False, default=list, server_default="[]")
    tds_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0")
    allowance_wage_cap_ratio = Column(DECIMAL(7, 6), nullable=False, server_default="0.5")
    regular_hours_per_day = Column(DECIMAL(6, 2), nullable=False, server_default="8")
    monthly_divisor_days = Column(DECIMAL(6, 2), nullable=False, server_default="26")
    overtime_multiplier = Column(DECIMAL(7, 4), nullable=False, server_default="2")
    gratuity_accrual_rate = Column(DECIMAL(7, 6), nullable=False, server_default="0.0481")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default="now()")


class PayrollTransaction(Base):
    __tablename__ = "payroll_transactions"

    id = Column(Integer, primary_key=True, index=True)
    payroll_run_id = Column(Integer, ForeignKey("payroll_runs.id"), nullable=False, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, index=True)
    base_salary = Column(DECIMAL(12, 2), nullable=False, default=0)
    overtime_hours = Column(DECIMAL(8, 2), nullable=False, default=0)
    lop_days = Column(DECIMAL(8, 2), nullable=False, default=0)
    incentive_amount = Column(DECIMAL(12, 2), nullable=False, default=0)
    reimbursement_amount = Column(DECIMAL(12, 2), nullable=False, default=0)
    total_deductions = Column(DECIMAL(12, 2), nullable=False, default=0)
    net_pay = Column(DECIMAL(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    payroll_run = relationship("PayrollRun", back_populates="transactions")
    staff_profile = relationship("StaffProfile")


class AdvanceRequest(Base):
    __tablename__ = "advance_requests"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, index=True)
    amount = Column(DECIMAL(12, 2), nullable=False)
    reason = Column(Text, nullable=True)
    tenure_months = Column(Integer, nullable=False, default=1)
    repaid_months = Column(Integer, nullable=False, default=0)
    status = Column(SQLEnum(AdvanceStatus), nullable=False, default=AdvanceStatus.PENDING)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    staff_profile = relationship("StaffProfile")
    approver = relationship("User", foreign_keys=[approved_by])


class ReimbursementClaim(Base):
    __tablename__ = "reimbursement_claims"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, index=True)
    category = Column(String(60), nullable=False)
    amount = Column(DECIMAL(12, 2), nullable=False)
    file_url = Column(String(500), nullable=True)
    status = Column(SQLEnum(ReimbursementStatus), nullable=False, default=ReimbursementStatus.PENDING)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    staff_profile = relationship("StaffProfile")


class PayrollLock(Base):
    __tablename__ = "payroll_locks"

    id = Column(Integer, primary_key=True, index=True)
    payroll_run_id = Column(Integer, ForeignKey("payroll_runs.id"), nullable=False, index=True)
    unlocked_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    unlock_reason = Column(Text, nullable=True)
    unlocked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    payroll_run = relationship("PayrollRun", back_populates="locks")
    unlocker = relationship("User", foreign_keys=[unlocked_by])


class StaffTaxDeclaration(Base):
    __tablename__ = "staff_tax_declarations"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, unique=True, index=True)
    declaration_year = Column(Integer, nullable=False)
    section_80c = Column(DECIMAL(12, 2), nullable=False, default=0)
    medical = Column(DECIMAL(12, 2), nullable=False, default=0)
    rent_allowance = Column(DECIMAL(12, 2), nullable=False, default=0)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    staff_profile = relationship("StaffProfile")


class PayrollDispute(Base):
    __tablename__ = "payroll_disputes"

    id = Column(Integer, primary_key=True, index=True)
    payroll_transaction_id = Column(Integer, ForeignKey("payroll_transactions.id"), nullable=False, index=True)
    staff_id = Column(Integer, ForeignKey("staff_profiles.id"), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    status = Column(SQLEnum(PayrollDisputeStatus), nullable=False, default=PayrollDisputeStatus.OPEN)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    payroll_transaction = relationship("PayrollTransaction")
    staff_profile = relationship("StaffProfile")


class PayrollAuditLog(Base):
    __tablename__ = "payroll_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    action = Column(String(40), nullable=False, index=True)
    endpoint = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

    branch = relationship("Branch")
    user = relationship("User")
