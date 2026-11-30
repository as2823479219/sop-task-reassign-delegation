# SOP 待办改派、批量转交与委托接口

ClawHunt 工单 `S3-SOP-017` 交付物。实现 SOP 待办的**单条改派**、**批量转交**、**委托（代办）**三组能力，全部改派与委托写审计日志并通知新旧执行人。

> 交付物不含任何客户名称；测试数据全部为虚构数据。

## 1. 技术栈

- Python 3.11+ / FastAPI / SQLAlchemy 2.0 / Alembic
- PostgreSQL 16（生产） / SQLite（单元测试，零外部依赖即可跑通）
- 配置只从环境变量读取：`DATABASE_URL`

## 2. 目录结构

```
app/
  db.py          # 引擎与会话（懒加载，DATABASE_URL 取环境变量）
  models.py      # staff / sop_task / sop_delegation / sop_task_flow_log / audit_log
  schemas.py     # 请求与响应模型（含参数校验）
  deps.py        # X-Staff-Id 鉴权、主管校验
  service.py     # 改派、批量转交、委托生效判定
  audit.py       # 审计日志接口桩（S2-AUDIT 对接点）
  notify.py      # 通知接口桩（S2-NOTIFY 对接点）
  routers/sop.py # 路由
  main.py        # 应用入口
migrations/      # Alembic 迁移
tests/           # pytest 用例
```

## 3. 接口

鉴权：请求头 `X-Staff-Id: <staff_id>` 标识当前操作人。缺失或无效返回 401。

### 3.1 单条改派

`POST /api/sop/tasks/{task_id}/reassign`

```json
{"to_staff_id": "<uuid>", "reason": "人员调整"}
```

- 仅 `role=supervisor` 可调用，否则 **403**
- `reason` 必填，空白字符串返回 **422**
- 目标员工须存在、同 `org_id`、在职，否则 **400**
- 跨组织访问待办返回 **403**；待办不存在 **404**
- 写 `sop_task_flow_log` + `audit_log`，通知新旧执行人

### 3.2 批量转交

`POST /api/sop/tasks/bulk-reassign`

```json
{
  "from_staff_id": "<uuid>",
  "to_staff_id": "<uuid>",
  "filters": {"status": ["pending"], "due_before": "2026-12-31"},
  "reason": "离职交接"
}
```

- 仅主管可调用
- 只处理**未完成**待办（`pending` / `doing`），已完成不转
- `filters` 可选；`status` 非法值自动忽略，`due_before` 按截止日过滤
- 单事务批量更新，返回 `{"transferred_count": N, "task_ids": [...]}`

### 3.3 委托

`PUT /api/sop/delegations`

```json
{"delegate_id": "<uuid>", "start_date": "2026-11-30", "end_date": "2026-12-07"}
```

- 委托人为当前操作人；不得委托给自己（**400**）
- `start_date > end_date` 返回 **422**
- 与本人已有生效委托区间重叠返回 **409**
- 写审计日志并通知双方

委托生效期间，被委托人可代为操作，**待办归属不变**，流转记录 `acting_for` 字段标记原归属人。

### 3.4 代办演示接口

`POST /api/sop/tasks/{task_id}/complete` —— 用于验收演示「被委托人可代为操作」：

- 归属人本人操作：`acting_for = null`
- 生效期内被委托人操作：`acting_for = 原归属人 id`，`assignee_id` 保持不变
- 非归属人且无生效委托：**403**

## 4. 运行

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql+psycopg://user:pass@host:5432/db"
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

启动后访问 `/docs` 查看 OpenAPI。

## 5. 测试

```bash
pytest tests -v
```

覆盖：主管改派成功、非主管 403、原因空白 422、跨组织 400、待办不存在 404、批量转交仅未完成、无过滤器全量转交、委托日期区间校验、委托区间冲突 409、被委托人代办并标记 `acting_for`、非被委托人 403、审计日志落库。见 `TEST_RESULTS.txt`。

## 6. 依赖工单对接点

| 依赖 | 当前实现 | 替换方式 |
|---|---|---|
| S2-AUDIT（审计日志） | `app/audit.py` 写入 `audit_log` 表（接口桩） | 将 `write_audit()` 内部改为调用 S2-AUDIT 服务，签名不变 |
| S2-NOTIFY（通知） | `app/notify.py` 打印结构化日志并返回回执（桩） | 将两个 `notify_*()` 内部改为调用通知服务，签名不变 |

## 7. 约定符合性

- 业务表统一含 `id(UUID)/org_id/site_id/created_at/created_by/updated_at/deleted_at`，删除走软删除
- 金额相关字段未涉及；如后续涉及一律以「分」存整数
- 配置与密钥只从环境变量读取
- 未引入任何向境外发送数据的第三方 SDK（依赖清单已核对）
*（内容由AI生成，仅供参考）*
