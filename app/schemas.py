from datetime import date, datetime
from pydantic import BaseModel, Field, field_validator, model_validator


class ReassignIn(BaseModel):
    to_staff_id: str = Field(min_length=36, max_length=36)
    reason: str

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("reason 必填且不能为空白")
        return v.strip()


class BulkReassignFilters(BaseModel):
    status: list[str] | None = None
    due_before: date | None = None


class BulkReassignIn(BaseModel):
    from_staff_id: str
    to_staff_id: str
    filters: BulkReassignFilters | None = None
    reason: str

    @field_validator("reason")
    @classmethod
    def _reason_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("reason 必填且不能为空白")
        return v.strip()


class BulkReassignOut(BaseModel):
    transferred_count: int
    task_ids: list[str]


class DelegationIn(BaseModel):
    delegate_id: str
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _range_ok(self):
        if self.start_date > self.end_date:
            raise ValueError("start_date 不得晚于 end_date")
        return self


class DelegationOut(BaseModel):
    id: str
    delegator_id: str
    delegate_id: str
    start_date: date
    end_date: date
    created_at: datetime
