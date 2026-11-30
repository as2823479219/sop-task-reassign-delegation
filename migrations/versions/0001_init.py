"""初始表结构：staff / sop_task / sop_delegation / sop_task_flow_log / audit_log

Revision ID: 0001_init
Revises:
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def _base_cols():
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), nullable=False, index=True),
        sa.Column("site_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "staff", *_base_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "sop_task", *_base_cols(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("assignee_id", sa.String(36), sa.ForeignKey("staff.id"), index=True, nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
    )
    op.create_table(
        "sop_delegation", *_base_cols(),
        sa.Column("delegator_id", sa.String(36), sa.ForeignKey("staff.id"), nullable=False, index=True),
        sa.Column("delegate_id", sa.String(36), sa.ForeignKey("staff.id"), nullable=False, index=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
    )
    op.create_table(
        "sop_task_flow_log", *_base_cols(),
        sa.Column("task_id", sa.String(36), sa.ForeignKey("sop_task.id"), nullable=False, index=True),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=False),
        sa.Column("acting_for", sa.String(36), nullable=True),
        sa.Column("from_staff_id", sa.String(36), nullable=True),
        sa.Column("to_staff_id", sa.String(36), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
    )
    op.create_table(
        "audit_log", *_base_cols(),
        sa.Column("actor_id", sa.String(36), nullable=False),
        sa.Column("acting_for", sa.String(36), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(32), nullable=False),
        sa.Column("target_id", sa.String(36), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    for t in ("audit_log", "sop_task_flow_log", "sop_delegation", "sop_task", "staff"):
        op.drop_table(t)
