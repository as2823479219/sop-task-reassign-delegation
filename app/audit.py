"""审计日志接口桩（依赖 S2-AUDIT 工单）。

对接点：S2-AUDIT 上线后，把 AuditLog 落库替换为调用其审计服务，其余调用方无需改动。
"""
import json
from sqlalchemy.orm import Session
from .models import AuditLog


def write_audit(db: Session, *, org_id: str, actor_id: str, action: str,
                target_type: str, target_id: str, detail: dict | None = None,
                acting_for: str | None = None, site_id: str | None = None) -> AuditLog:
    row = AuditLog(
        org_id=org_id, site_id=site_id, actor_id=actor_id, acting_for=acting_for,
        action=action, target_type=target_type, target_id=target_id,
        detail=json.dumps(detail or {}, ensure_ascii=False), created_by=actor_id,
    )
    db.add(row)
    return row
