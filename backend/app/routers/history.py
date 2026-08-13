"""路由：历史任务列表与回溯"""
from __future__ import annotations
import json
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import db

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/history")
async def history(limit: int = 50):
    rows = db.list_tasks(limit)
    return [{
        "task_id": r["task_id"], "created_at": r["created_at"], "status": r["status"],
        "input_summary": r["input_summary"], "recommended": r["recommended"],
        "summary": r["summary"],
    } for r in rows]


@router.get("/history/{task_id}")
async def history_detail(task_id: str):
    row = db.get_task(task_id)
    if not row:
        return JSONResponse(status_code=404, content={"detail": "not found"})
    events = db.get_events(task_id)
    return {
        "task_id": task_id, "created_at": row["created_at"], "status": row["status"],
        "constraints": json.loads(row["constraints"]),
        "input_summary": row["input_summary"],
        "plans": json.loads(row["plans"]) if row["plans"] else [],
        "report": row["report"],
        "summary": row["summary"],
        "recommended": row["recommended"],
        "events": [json.loads(e) for e in events],
    }
