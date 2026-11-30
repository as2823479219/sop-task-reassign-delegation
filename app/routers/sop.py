from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_staff, require_supervisor
from ..models import Staff, SopTask, Delegation, TaskFlowLog
from ..schemas import (ReassignIn, BulkReassignIn, BulkReassignOut,
                       DelegationIn, DelegationOut)
from .. import service, audit, notify

router = APIRouter(prefix="/api/sop", tags=["sop"])


def _load_task(db: Session, task_id: str, actor: Staff) -> SopTask:
    task = db.get(SopTask, task_id)
    if not task or task.deleted_at is not None:
        raise HTTPException(status_code=404, detail="待办不存在")
    if task.org_id != actor.org_id:
        raise HTTPException(status_code=403, detail="无权访问其他组织的待办")
    return task


@router.post("/tasks/{task_id}/reassign")
def reassign_task(task_id: str, body: ReassignIn,
                  db: Session = Depends(get_db),
                  actor: Staff = Depends(require_supervisor)):
    """单条改派：仅主管，reason 必填。"""
    task = _load_task(db, task_id, actor)
    try:
        service.reassign(db, task=task, actor=actor,
                         to_staff_id=body.to_staff_id, reason=body.reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.commit()
    db.refresh(task)
    return {"code": 0, "data": {"task_id": task.id, "assignee_id": task.assignee_id}}


@router.post("/tasks/bulk-reassign", response_model=None)
def bulk_reassign(body: BulkReassignIn,
                  db: Session = Depends(get_db),
                  actor: Staff = Depends(require_supervisor)):
    """批量转交某员工全部未完成待办，返回转交数量。"""
    if body.from_staff_id == body.to_staff_id:
        raise HTTPException(status_code=400, detail="转出与转入不能是同一人")
    try:
        count, ids = service.bulk_reassign(
            db, org_id=actor.org_id, actor=actor, from_staff_id=body.from_staff_id,
            to_staff_id=body.to_staff_id,
            filters=body.filters.model_dump() if body.filters else None,
            reason=body.reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.commit()
    return {"code": 0, "data": BulkReassignOut(transferred_count=count, task_ids=ids)}


@router.put("/delegations", response_model=None)
def put_delegation(body: DelegationIn,
                   db: Session = Depends(get_db),
                   actor: Staff = Depends(get_current_staff)):
    """创建委托：当前操作人把权限委托给 delegate_id，区间内可代操作，待办归属不变。"""
    if body.delegate_id == actor.id:
        raise HTTPException(status_code=400, detail="不得委托给自己")
    try:
        service.same_org_staff(db, body.delegate_id, actor.org_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    overlap = db.execute(
        select(Delegation).where(Delegation.delegator_id == actor.id)
        .where(Delegation.deleted_at.is_(None))
        .where(Delegation.start_date <= body.end_date)
        .where(Delegation.end_date >= body.start_date)
    ).scalars().first()
    if overlap:
        raise HTTPException(status_code=409, detail="该日期区间已存在委托，请先终止原委托")

    row = Delegation(org_id=actor.org_id, delegator_id=actor.id, delegate_id=body.delegate_id,
                     start_date=body.start_date, end_date=body.end_date, created_by=actor.id)
    db.add(row)
    db.flush()
    audit.write_audit(db, org_id=actor.org_id, actor_id=actor.id, action="sop.delegation.create",
                      target_type="sop_delegation", target_id=row.id,
                      detail={"delegate_id": body.delegate_id,
                              "start_date": str(body.start_date),
                              "end_date": str(body.end_date)})
    notify.notify_delegation_created(actor.org_id, actor.id, body.delegate_id,
                                     str(body.start_date), str(body.end_date))
    db.commit()
    db.refresh(row)
    return {"code": 0, "data": DelegationOut(id=row.id, delegator_id=row.delegator_id,
                                             delegate_id=row.delegate_id,
                                             start_date=row.start_date, end_date=row.end_date,
                                             created_at=row.created_at)}


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: str,
                  db: Session = Depends(get_db),
                  actor: Staff = Depends(get_current_staff),
                  on_date: date | None = None):
    """验收演示接口：本人或生效期内的被委托人可完成待办；归属不变，流转记录标明代办人。"""
    task = _load_task(db, task_id, actor)
    acting_for = service.resolve_acting_for(db, task, actor, on_date or date.today())
    if acting_for is None and task.assignee_id != actor.id:
        raise HTTPException(status_code=403, detail="既非归属人也无生效委托，无权操作")
    task.status = "done"
    db.add(TaskFlowLog(org_id=task.org_id, site_id=task.site_id, task_id=task.id,
                       action="complete", actor_id=actor.id, acting_for=acting_for,
                       from_staff_id=task.assignee_id, to_staff_id=task.assignee_id,
                       reason=None, created_by=actor.id))
    audit.write_audit(db, org_id=task.org_id, site_id=task.site_id, actor_id=actor.id,
                      action="sop.task.complete", target_type="sop_task", target_id=task.id,
                      detail={"assignee_id": task.assignee_id}, acting_for=acting_for)
    db.commit()
    return {"code": 0, "data": {"task_id": task.id, "status": task.status,
                                "assignee_id": task.assignee_id, "acting_for": acting_for}}
