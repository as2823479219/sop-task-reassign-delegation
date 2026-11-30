"""数据模型。统一字段：id(UUID)/org_id/site_id/created_at/created_by/updated_at/deleted_at(软删除)。"""
import uuid
from datetime import datetime, date
from sqlalchemy import String, Integer, Date, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class BaseColumns:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    org_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    site_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Staff(BaseColumns, Base):
    __tablename__ = "staff"
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    # supervisor / staff   —— 仅 supervisor 可执行改派
    role: Mapped[str] = mapped_column(String(16), default="staff", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SopTask(BaseColumns, Base):
    __tablename__ = "sop_task"
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    assignee_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("staff.id"), index=True)
    # pending / doing / done   —— 仅 pending/doing 视为未完成
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class Delegation(BaseColumns, Base):
    """委托关系：delegator 在 [start_date, end_date] 内由 delegate 代为操作，待办归属不变。"""
    __tablename__ = "sop_delegation"
    delegator_id: Mapped[str] = mapped_column(String(36), ForeignKey("staff.id"), index=True, nullable=False)
    delegate_id: Mapped[str] = mapped_column(String(36), ForeignKey("staff.id"), index=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)


class TaskFlowLog(BaseColumns, Base):
    """流转记录：代办时 acting_for 标记实际归属人。"""
    __tablename__ = "sop_task_flow_log"
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("sop_task.id"), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    # 被代办的原始归属人；为空表示本人操作
    acting_for: Mapped[str | None] = mapped_column(String(36), nullable=True)
    from_staff_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    to_staff_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(BaseColumns, Base):
    """审计日志（依赖 S2-AUDIT 工单，此处为接口桩实现，替换点见 README）。"""
    __tablename__ = "audit_log"
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    acting_for: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
