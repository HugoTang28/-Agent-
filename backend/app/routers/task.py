"""路由：任务启动 / SSE 实时流 / 结果查询"""
from __future__ import annotations
import asyncio
import json
import uuid
from typing import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from ..models import TaskRequest, TaskResult
from .. import db
from ..agent import runner
from ..agent.runner import HUB

router = APIRouter(prefix="/api", tags=["task"])


@router.post("/task/start")
async def start_task(req: TaskRequest):
    task_id = "task-" + uuid.uuid4().hex[:12]
    runner.HUB.ensure(task_id)
    asyncio.create_task(runner.run_task(task_id, req))
    return {"task_id": task_id, "status": "running"}


@router.get("/task/{task_id}/result")
async def get_result(task_id: str):
    run = runner.HUB.runs.get(task_id)
    if run and run.get("result"):
        return run["result"]
    row = db.get_task(task_id)
    if not row:
        return JSONResponse(status_code=404, content={"detail": "task not found"})
    plans = json.loads(row["plans"]) if row["plans"] else []
    return TaskResult(
        task_id=task_id, status=row["status"],
        recommended_plan_id=row["recommended"], plans=plans,
        report_markdown=row["report"], summary=row["summary"],
    )


@router.get("/task/{task_id}/stream")
async def stream(task_id: str, request: Request):
    async def event_gen() -> AsyncIterator[dict]:
        in_hub = task_id in runner.HUB.runs
        buffered = runner.HUB.buffered(task_id) if in_hub else db.get_events(task_id)
        # 1) 回放历史缓冲（断线重连 / 历史任务回溯）
        for payload in buffered:
            yield {"event": "agent", "data": payload}
        run = runner.HUB.runs.get(task_id)
        if run and run["status"] in ("done", "error"):
            return
        if not in_hub:
            return  # 仅 DB 回放，无实时
        q = runner.HUB.subscribe(task_id)
        try:
            while True:
                if await request.is_disconnected():
                    break
                ev = await q.get()
                yield {"event": "agent", "data": ev.model_dump_json()}
                if ev.type in ("result", "error"):
                    break
        except asyncio.CancelledError:
            pass
        finally:
            runner.HUB.runs.get(task_id, {}).get("subs", set()).discard(q)

    return EventSourceResponse(event_gen())
