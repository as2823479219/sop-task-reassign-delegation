import uuid
from datetime import date, timedelta


def H(staff_id):
    return {"X-Staff-Id": staff_id}


def test_reassign_by_supervisor_ok(client, seed):
    t = seed["tasks"][0]
    r = client.post(f"/api/sop/tasks/{t.id}/reassign",
                    json={"to_staff_id": seed["b"].id, "reason": "人员调整"},
                    headers=H(seed["sup"].id))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["assignee_id"] == seed["b"].id


def test_reassign_forbidden_for_staff(client, seed):
    t = seed["tasks"][0]
    r = client.post(f"/api/sop/tasks/{t.id}/reassign",
                    json={"to_staff_id": seed["b"].id, "reason": "越权测试"},
                    headers=H(seed["a"].id))
    assert r.status_code == 403


def test_reassign_reason_required(client, seed):
    t = seed["tasks"][0]
    r = client.post(f"/api/sop/tasks/{t.id}/reassign",
                    json={"to_staff_id": seed["b"].id, "reason": "   "},
                    headers=H(seed["sup"].id))
    assert r.status_code == 422


def test_reassign_target_must_be_same_org(client, seed):
    t = seed["tasks"][0]
    r = client.post(f"/api/sop/tasks/{t.id}/reassign",
                    json={"to_staff_id": seed["other"].id, "reason": "跨组织"},
                    headers=H(seed["sup"].id))
    assert r.status_code == 400


def test_task_not_found(client, seed):
    r = client.post(f"/api/sop/tasks/{uuid.uuid4()}/reassign",
                    json={"to_staff_id": seed["b"].id, "reason": "不存在"},
                    headers=H(seed["sup"].id))
    assert r.status_code == 404


def test_bulk_reassign_only_open_tasks(client, seed):
    r = client.post("/api/sop/tasks/bulk-reassign",
                    json={"from_staff_id": seed["a"].id, "to_staff_id": seed["b"].id,
                          "filters": {"status": ["pending"]}, "reason": "离职交接"},
                    headers=H(seed["sup"].id))
    assert r.status_code == 200, r.text
    body = r.json()["data"]
    assert body["transferred_count"] == 2  # 仅 pending 的两条
    assert len(body["task_ids"]) == 2


def test_bulk_reassign_all_open_when_no_filter(client, seed):
    r = client.post("/api/sop/tasks/bulk-reassign",
                    json={"from_staff_id": seed["a"].id, "to_staff_id": seed["b"].id,
                          "reason": "长假交接"},
                    headers=H(seed["sup"].id))
    assert r.json()["data"]["transferred_count"] == 3  # pending+doing，不含 done


def test_delegation_range_validation(client, seed):
    today = date.today()
    r = client.put("/api/sop/delegations",
                   json={"delegate_id": seed["a"].id,
                         "start_date": str(today + timedelta(days=2)),
                         "end_date": str(today)},
                   headers=H(seed["b"].id))
    assert r.status_code == 422


def test_delegation_overlap_conflict(client, seed):
    today = date.today()
    payload = {"delegate_id": seed["a"].id,
               "start_date": str(today), "end_date": str(today + timedelta(days=3))}
    r1 = client.put("/api/sop/delegations", json=payload, headers=H(seed["b"].id))
    assert r1.status_code == 200, r1.text
    r2 = client.put("/api/sop/delegations", json={**payload,
                    "start_date": str(today + timedelta(days=2)),
                    "end_date": str(today + timedelta(days=5))}, headers=H(seed["b"].id))
    assert r2.status_code == 409


def test_delegate_can_act_and_flow_log_marks_acting_for(client, seed, db_session):
    """委托生效时被委托人可代办：待办归属不变，流转记录 acting_for = 原归属人。"""
    from app.models import TaskFlowLog
    today = date.today()
    sup, b = seed["sup"], seed["b"]
    task = seed["tasks"][1]  # assignee = a
    # 以 a 的身份委托给 b（昨天起 3 天有效）
    r = client.put("/api/sop/delegations",
                   json={"delegate_id": b.id,
                         "start_date": str(today - timedelta(days=1)),
                         "end_date": str(today + timedelta(days=2))},
                   headers=H(seed["a"].id))
    assert r.status_code == 200, r.text
    r2 = client.post(f"/api/sop/tasks/{task.id}/complete", headers=H(b.id))
    assert r2.status_code == 200, r2.text
    data = r2.json()["data"]
    assert data["acting_for"] == seed["a"].id      # 标明代办人
    assert data["assignee_id"] == seed["a"].id     # 归属不变
    log = db_session.query(TaskFlowLog).filter(TaskFlowLog.task_id == task.id).first()
    assert log.acting_for == seed["a"].id and log.actor_id == b.id


def test_non_delegate_cannot_act(client, seed):
    task = seed["tasks"][2]  # assignee = a
    r = client.post(f"/api/sop/tasks/{task.id}/complete", headers=H(seed["b"].id))
    assert r.status_code == 403


def test_audit_log_written(client, seed, db_session):
    from app.models import AuditLog
    t = seed["tasks"][0]
    client.post(f"/api/sop/tasks/{t.id}/reassign",
                json={"to_staff_id": seed["b"].id, "reason": "审计校验"},
                headers=H(seed["sup"].id))
    rows = db_session.query(AuditLog).all()
    assert any(x.action == "sop.task.reassign" and x.target_id == t.id for x in rows)
