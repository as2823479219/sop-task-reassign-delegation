"""鉴权依赖：X-Staff-Id 标识当前操作人；主管校验。"""
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from .db import get_db
from .models import Staff

SUPERVISOR_ROLE = "supervisor"


def get_current_staff(x_staff_id: str = Header(..., alias="X-Staff-Id"),
                      db: Session = Depends(get_db)) -> Staff:
    staff = db.get(Staff, x_staff_id)
    if not staff or staff.deleted_at is not None or not staff.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的操作人")
    return staff


def require_supervisor(staff: Staff = Depends(get_current_staff)) -> Staff:
    if staff.role != SUPERVISOR_ROLE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅主管可执行该操作")
    return staff
