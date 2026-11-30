import os, sys, uuid

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite://")
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Staff, SopTask  # noqa: E402


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    s = TestingSession()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture()
def client(db_session):
    def _override():
        yield db_session
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def org_id():
    return str(uuid.uuid4())


@pytest.fixture()
def seed(db_session, org_id):
    """虚构测试数据：1 主管、2 员工、3 条未完成待办、1 条已完成。"""
    sup = Staff(id=str(uuid.uuid4()), org_id=org_id, name="主管A", role="supervisor")
    a = Staff(id=str(uuid.uuid4()), org_id=org_id, name="员工A", role="staff")
    b = Staff(id=str(uuid.uuid4()), org_id=org_id, name="员工B", role="staff")
    other_org = Staff(id=str(uuid.uuid4()), org_id=str(uuid.uuid4()), name="外组织", role="staff")
    db_session.add_all([sup, a, b, other_org])
    tasks = []
    for i, st in enumerate(["pending", "doing", "pending", "done"]):
        t = SopTask(id=str(uuid.uuid4()), org_id=org_id, title=f"待办{i}",
                    assignee_id=a.id, status=st)
        db_session.add(t)
        tasks.append(t)
    db_session.commit()
    return {"sup": sup, "a": a, "b": b, "other": other_org, "tasks": tasks}
