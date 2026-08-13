"""路由：数据校验 / 演示数据 / 历史任务"""
from __future__ import annotations
import json
from fastapi import APIRouter
from ..models import TaskRequest
from .. import db
from ..agent import planner
from ..demo_data import get_demo_request

router = APIRouter(prefix="/api", tags=["data"])


@router.get("/demo")
async def demo():
    """返回内置演示数据集，前端可一键加载。"""
    req = get_demo_request()
    return req.model_dump()


@router.post("/data/validate")
async def validate(req: TaskRequest):
    """仅做数据校验，不触发 Agent 计算，便于前端提前反馈。"""
    context = planner.build_context(req)
    issues = runner_validate(context)
    return {
        "sku_count": len(context["skus"]),
        "issues": issues,
        "forecast_sample": {k: context["forecast"][k] for k in list(context["forecast"])[:3]},
    }


def runner_validate(context):
    # 复用 runner 的校验逻辑
    from ..agent.runner import validate_data
    return validate_data(context)
