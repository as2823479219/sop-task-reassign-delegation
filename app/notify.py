"""通知接口桩：通知新旧执行人。对接点为 S2-NOTIFY 服务，本桩写入日志并返回回执。"""
import logging

logger = logging.getLogger("sop.notify")


def notify_task_reassigned(org_id: str, task_id: str, from_staff_id: str | None,
                           to_staff_id: str, reason: str) -> dict:
    payload = {"org_id": org_id, "task_id": task_id, "from": from_staff_id,
               "to": to_staff_id, "reason": reason, "channel": "stub"}
    logger.info("notify_task_reassigned %s", payload)
    return {"delivered": True, "targets": [t for t in (from_staff_id, to_staff_id) if t]}


def notify_delegation_created(org_id: str, delegator_id: str, delegate_id: str,
                              start_date: str, end_date: str) -> dict:
    payload = {"org_id": org_id, "delegator": delegator_id, "delegate": delegate_id,
               "range": [start_date, end_date], "channel": "stub"}
    logger.info("notify_delegation_created %s", payload)
    return {"delivered": True, "targets": [delegator_id, delegate_id]}
