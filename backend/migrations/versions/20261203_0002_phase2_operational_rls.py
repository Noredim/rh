"""Phase 2 operational tables and fail-closed RLS policies.

Revision ID: 20261203_0002
Revises: 20261203_0001
Create Date: 2026-12-03
"""
from typing import Sequence, Union
import os

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261203_0002"
down_revision: Union[str, None] = "20261203_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PHASE2_RLS_TABLES = [
    "collective_agreements",
    "skills",
    "shift_templates",
    "employees",
    "absences",
    "holidays",
    "demand_slots",
    "schedule_plans",
    "plan_revisions",
    "assignments",
    "optimization_jobs",
]


def upgrade() -> None:
    op.create_table(
        "collective_agreements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("union_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=False),
        sa.Column("allows_12x36", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("allows_overtime_comp", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("min_break_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("is_approved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("clauses_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_agreement_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_agreement_tenant_code"),
    )
    op.create_index("ix_collective_agreements_tenant_id", "collective_agreements", ["tenant_id"])

    op.create_table(
        "skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.UniqueConstraint("tenant_id", "id", name="uq_skill_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_skill_tenant_code"),
    )
    op.create_index("ix_skills_tenant_id", "skills", ["tenant_id"])

    op.create_table(
        "shift_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("start_time", sa.String(5), nullable=False),
        sa.Column("end_time", sa.String(5), nullable=False),
        sa.Column("end_day_offset", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("break_start", sa.String(5), nullable=True),
        sa.Column("break_end", sa.String(5), nullable=True),
        sa.Column("break_day_offset", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_12x36", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_shift_tpl_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_shift_tpl_tenant_code"),
    )
    op.create_index("ix_shift_templates_tenant_id", "shift_templates", ["tenant_id"])

    op.create_table(
        "employees",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("registration_number", sa.String(64), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role_title", sa.String(120), nullable=False, server_default="Operador"),
        sa.Column("legal_profile_code", sa.String(64), nullable=False, server_default="CLT_URBAN_GENERAL"),
        sa.Column("contractual_weekly_minutes", sa.Integer(), nullable=False, server_default="2400"),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sector_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("skills_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_employee_tenant_id"),
        sa.UniqueConstraint("tenant_id", "registration_number", name="uq_employee_tenant_reg"),
        sa.ForeignKeyConstraint(["tenant_id", "unit_id"], ["units.tenant_id", "units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tenant_id", "sector_id"], ["sectors.tenant_id", "sectors.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_employees_tenant_id", "employees", ["tenant_id"])

    op.create_table(
        "absences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("absence_type", sa.String(32), nullable=False, server_default="VACATION"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("tenant_id", "id", name="uq_absence_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_absences_tenant_id", "absences", ["tenant_id"])
    op.create_index("ix_absences_employee_id", "absences", ["employee_id"])

    op.create_table(
        "holidays",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("scope", sa.String(32), nullable=False, server_default="national"),
        sa.UniqueConstraint("tenant_id", "holiday_date", "scope", name="uq_holiday_tenant_date"),
    )
    op.create_index("ix_holidays_tenant_id", "holidays", ["tenant_id"])

    op.create_table(
        "demand_slots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("unit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("shift_template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=True),
        sa.Column("required_headcount", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("required_skill", sa.String(64), nullable=True),
        sa.UniqueConstraint("tenant_id", "id", name="uq_demand_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "shift_template_id"], ["shift_templates.tenant_id", "shift_templates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id", "unit_id"], ["units.tenant_id", "units.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_demand_slots_tenant_id", "demand_slots", ["tenant_id"])

    op.create_table(
        "schedule_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_plan_tenant_id"),
    )
    op.create_index("ix_schedule_plans_tenant_id", "schedule_plans", ["tenant_id"])

    op.create_table(
        "plan_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("validation_status", sa.String(32), nullable=False, server_default="INCONCLUSIVO"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_plan_rev_tenant_id"),
        sa.ForeignKeyConstraint(["tenant_id", "plan_id"], ["schedule_plans.tenant_id", "schedule_plans.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_plan_revisions_tenant_id", "plan_revisions", ["tenant_id"])

    op.create_table(
        "assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_revision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("employee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shift_template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id", "plan_revision_id"], ["plan_revisions.tenant_id", "plan_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id", "employee_id"], ["employees.tenant_id", "employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id", "shift_template_id"], ["shift_templates.tenant_id", "shift_templates.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_assignments_tenant_id", "assignments", ["tenant_id"])
    op.create_index("ix_assignments_plan_revision_id", "assignments", ["plan_revision_id"])
    op.create_index("ix_assignments_employee_id", "assignments", ["employee_id"])

    op.create_table(
        "optimization_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("parameters_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("result_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", "id", name="uq_opt_job_tenant_id"),
    )
    op.create_index("ix_optimization_jobs_tenant_id", "optimization_jobs", ["tenant_id"])

    app_db_user = os.getenv("APP_DB_USER", "app_runtime")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {app_db_user};")

    for table in PHASE2_RLS_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_policy ON {table}
                USING (
                    current_setting('app.bypass_rls', true) = 'on'
                    OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
                )
                WITH CHECK (
                    current_setting('app.bypass_rls', true) = 'on'
                    OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
                );
            """
        )


def downgrade() -> None:
    for table in reversed(PHASE2_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table};")
        op.drop_table(table)
