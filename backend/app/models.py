"""数据模型定义（Pydantic v2）"""
from __future__ import annotations
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field


# ---------------- 输入数据结构 ----------------
class InventoryRecord(BaseModel):
    sku_id: str
    name: str = ""
    current_stock: float
    safety_stock: float = 0.0
    unit_cost: float = 1.0
    warehouse: str = "default"


class SalesPoint(BaseModel):
    sku_id: str
    date: str = ""
    qty: float


class LogisticsRecord(BaseModel):
    sku_id: str
    distance_km: float = 0.0
    lead_time_days: float = 3.0
    rate_per_unit_km: float = 0.02
    base_fee: float = 20.0


class Constraints(BaseModel):
    replenish_cycle_days: int = 30
    safety_stock_coef: float = 1.0
    max_budget: float = 1e9
    target_service_level: float = 0.95
    holding_rate: float = 0.01  # 月仓储持有成本率（占货值）


class TaskRequest(BaseModel):
    constraints: Constraints = Field(default_factory=Constraints)
    inventory: List[InventoryRecord] = []
    sales: List[SalesPoint] = []
    logistics: List[LogisticsRecord] = []
    demo: bool = False  # 使用内置演示数据集
    llm_provider: str = "auto"  # auto | local | bigmodel | siliconflow


# ---------------- Agent 运行事件 ----------------
class AgentEvent(BaseModel):
    type: str  # state_change | tool_call | log | plan | result | error
    state: Optional[str] = None
    message: str = ""
    ts: float = 0.0
    data: Optional[Dict[str, Any]] = None


# ---------------- 输出：方案 ----------------
class PlanMetrics(BaseModel):
    total_replenish: float = 0.0
    total_cost: float = 0.0
    warehouse_cost: float = 0.0
    logistics_cost: float = 0.0
    stockout_rate: float = 0.0
    overstock_cost: float = 0.0
    service_level: float = 0.0
    score: float = 0.0


class PlanResult(BaseModel):
    plan_id: str
    name: str
    objective: str
    strategy: str
    per_sku_replenish: Dict[str, float] = {}
    metrics: PlanMetrics = Field(default_factory=PlanMetrics)
    rationale: str = ""
    within_budget: bool = True
    projected_inventory: Dict[str, List[float]] = Field(default_factory=dict)  # sku -> 30天序列
    projected_total: List[float] = []


class TaskResult(BaseModel):
    task_id: str
    status: str  # running | done | error
    recommended_plan_id: Optional[str] = None
    plans: List[PlanResult] = []
    report_markdown: str = ""
    risks: List[Dict[str, Any]] = []
    summary: str = ""
