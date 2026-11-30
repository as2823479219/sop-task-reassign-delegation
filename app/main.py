"""SOP 待办改派、批量转交与委托 服务入口。"""
import logging
from fastapi import FastAPI
from .db import Base, get_engine
from .routers import sop

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="SOP Task Reassign & Delegation Service", version="1.0.0")


@app.on_event("startup")
def _create_tables() -> None:
    # 生产使用 Alembic 迁移；此处仅保证本地可直接启动
    Base.metadata.create_all(bind=get_engine())


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


app.include_router(sop.router)
