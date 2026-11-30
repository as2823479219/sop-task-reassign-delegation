"""业务逻辑：改派、批量转交、委托、代办判定。"""
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Staff, SopTask, Delegation, TaskFlowLog
from . import audit, notify

OPEN_STATUS = ("pending", "doing")


def same_org_staff(db: Session, staff_id: str, org_id: str, *, allow_self: str | None = None) -> Staff:
    st = db.get(Staff, staff_id)
    if not st or st.deleted_at is not None:
        raise ValueError("目标员工不存在")
    if st.org_id != org_id:
        raise ValueError("目标员工不属于同一组织")
    if not st.is_active:
        raise ValueError("目标员工已停用")
    if allow_self is not None and staff_id == allow_self:
        raise ValueError("不得委托或转交给自己")
    return st


def find_active_delegation(db: Session, delegator_id: str, delegate_id: str,
                           on_date: date) -> Delegation | None:
    """返回在 on_date 生效的委托（delegate 可代表 delegator 操作）。"""
    stmt = (select(Delegation)
            .where(Delegation.delegator_id == delegator_id)
            .where(Delegation.delegate_id == delegate_id)
            .where(Delegation.deleted_at.is_(None))
            .where(Delegation.start_date <= on_date)
            .where(Delegation.end_date >= on_date))
    return db.execute(stmt).scalars().first()


def resolve_acting_for(db: Session, task: SopTask, actor: Staff, on_date: date) -> str | None:
    """待办归属不变：本人操作返回 None；受委托代操作返回原归属人 id。"""
    if not task.assignee_id or task.assignee_id == actor.id:
        return None
    if find_active_delegation(db, task.assignee_id, actor.id, on_date):
        return task.assignee_id
    return None


def reassign(db: Session, *, task: SopTask, actor: Staff, to_staff_id: str, reason: str) -> SopTask:
    same_org_staff(db, to_staff_id, task.org_id)
    from_staff_id = task.assignee_id
    task.assignee_id = to_staff_id
    db.add(TaskFlowLog(org_id=task.org_id, site_id=task.site_id, task_id=task.id,
                       action="reassign", actor_id=actor.id, acting_for=None,
                       from_staff_id=from_staff_id, to_staff_id=to_staff_id,
                       reason=reason, created_by=actor.id))
    audit.write_audit(db, org_id=task.org_id, site_id=task.site_id, actor_id=actor.id,
                      action="sop.task.reassign", target_type="sop_task", target_id=task.id,
                      detail={"from_staff_id": from_staff_id, "to_staff_id": to_staff_id,
                              "reason": reason})
    notify.notify_task_reassigned(task.org_id, task.id, from_staff_id, to_staff_id, reason)
    return task


def bulk_reassign(db: Session, *, org_id: str, actor: Staff, from_staff_id: str,
                  to_staff_id: str, filters: dict | None, reason: str):
    same_org_staff(db, to_staff_id, org_id)
    stmt = (select(SopTask)
            .where(SopTask.org_id == org_id)
            .where(SopTask.assignee_id == from_staff_id)
            .where(SopTask.deleted_at.is_(None))
            .where(SopTask.status.in_(OPEN_STATUS)))
    filters = filters or {}
    if filters.get("status"):
        allowed = [s for s in filters["status"] if s in OPEN_STATUS]
        if not allowed:
            return 0, []
        stmt = stmt.where(SopTask.status.in_(allowed))
    if filters.get("due_before"):
        stmt = stmt.where(SopTask.due_date.is_not(None)).where(SopTask.due_date <= filters["due_before"])
    tasks = list(db.execute(stmt).scalars().all())
    ids = []
    for t in tasks:
        t.assignee_id = to_staff_id
        ids.append(t.id)
        db.add(TaskFlowLog(org_id=t.org_id, site_id=t.site_id, task_id=t.id,
                           action="bulk_reassign", actor_id=actor.id, acting_for=None,
                           from_staff_id=from_staff_id, to_staff_id=to_staff_id,
                           reason=reason, created_by=actor.id))
    audit.write_audit(db, org_id=org_id, actor_id=actor.id, action="sop.task.bulk_reassign",
                      target_type="staff", target_id=from_staff_id,
                      detail={"from_staff_id": from_staff_id, "to_staff_id": to_staff_id,
                              "count": len(ids), "reason": reason, "filters": filters})
    if ids:
        notify.notify_task_reassigned(org_id, ",".join(ids[:5]), from_staff_id, to_staff_id, reason)
    return len(ids), ids
