"""Agent 规划器：方案生成 + 仿真 + 评估 + 反思修正

设计要点（面试核心）：
- 数值运算 100% 由 tools.py 的确定性函数完成，大模型绝不参与数学。
- 默认使用本地启发式规划器（无需任何 API Key 即可完整运行）。
- 若配置了 LLM，则让 LLM 仅负责"规划推理"并产出结构化 JSON 方案，
  解析失败自动重试，多次失败回退启发式，保证系统健壮。
"""
from __future__ import annotations
from typing import Dict, List, Any, Tuple, Optional, Callable, Awaitable
import json
from .. import config
from ..models import TaskRequest, PlanResult, PlanMetrics
from . import tools
from .llm import LLMClient, parse_plans_json


# ----------------------- 上下文构建 -----------------------
def build_context(req: TaskRequest) -> Dict[str, Any]:
    inv: Dict[str, Dict[str, Any]] = {}
    for r in req.inventory:
        inv[r.sku_id] = {
            "name": r.name, "current_stock": r.current_stock,
            "safety_stock": r.safety_stock, "unit_cost": r.unit_cost, "warehouse": r.warehouse,
        }
    sales: Dict[str, List[float]] = {}
    for s in req.sales:
        sales.setdefault(s.sku_id, []).append(s.qty)
    log: Dict[str, Dict[str, Any]] = {}
    for l in req.logistics:
        log[l.sku_id] = {
            "distance_km": l.distance_km, "lead_time_days": l.lead_time_days,
            "rate_per_unit_km": l.rate_per_unit_km, "base_fee": l.base_fee,
        }
    unit_cost = {sku: inv[sku]["unit_cost"] for sku in inv}
    cons = req.constraints.model_dump()
    fc = tools.sales_forecast(sales, cons["replenish_cycle_days"])
    health = tools.inventory_health(inv, fc, cons["safety_stock_coef"])
    return {
        "skus": list(inv.keys()), "inventory": inv, "sales_history": sales,
        "logistics": log, "unit_cost": unit_cost, "constraints": cons,
        "forecast": fc, "health": health,
    }


# ----------------------- 方案对象构造 -----------------------
def _make_plan(plan_id: str, name: str, objective: str, strategy: str,
               per_sku_replenish: Dict[str, float]) -> PlanResult:
    return PlanResult(
        plan_id=plan_id, name=name, objective=objective, strategy=strategy,
        per_sku_replenish={k: round(v, 2) for k, v in per_sku_replenish.items()},
    )


# ----------------------- 启发式方案生成 -----------------------
def heuristic_plans(context: Dict[str, Any]) -> List[PlanResult]:
    inv = context["inventory"]
    fc = context["forecast"]
    cons = context["constraints"]
    safety_coef = cons["safety_stock_coef"]

    templates = [
        ("A", "保守方案", "控制滞销与资金占用，优先不突破预算", "风险优先",
         lambda f, s: s * safety_coef + f * 0.70),
        ("B", "激进方案", "极低缺货概率，最大化服务水平", "供货稳定性优先",
         lambda f, s: s * 1.2 + f * 1.10),
        ("C", "均衡方案", "成本与服务水平折中", "均衡",
         lambda f, s: s * safety_coef + f * 0.92),
    ]
    plans: List[PlanResult] = []
    for pid, name, obj, strat, fn in templates:
        rep: Dict[str, float] = {}
        for sku in inv:
            safety = inv[sku]["safety_stock"] * safety_coef
            f = fc.get(sku, {}).get("forecast", 0.0)
            target = fn(f, safety)
            rep[sku] = max(0.0, target - inv[sku]["current_stock"])
        plans.append(_make_plan(pid, name, obj, strat, rep))
    return plans


# ----------------------- LLM 方案生成（可选，流式） -----------------------
async def llm_plans(context: Dict[str, Any], llm: LLMClient,
                    on_think: Optional[Callable[[str], Awaitable[None]]] = None) -> List[PlanResult]:
    """调用 LLM 生成结构化补货方案；流式回调 on_think 实时输出模型思考过程。"""
    inv = context["inventory"]
    cons = context["constraints"]
    summary = {
        "skus": {sku: {
            "current_stock": inv[sku]["current_stock"],
            "safety_stock": inv[sku]["safety_stock"],
            "forecast": context["forecast"].get(sku, {}).get("forecast", 0),
            "daily_avg": context["forecast"].get(sku, {}).get("daily_avg", 0),
            "stockout_risk": context["health"].get(sku, {}).get("stockout_risk", 0),
        } for sku in inv},
        "constraints": cons,
    }
    prompt = (
        "你是供应链补货调度规划器。基于下方数据，生成至少 2 套差异化补货方案：\n"
        "1) 一套'风险优先'（保守，少补货，控制滞销与预算）；\n"
        "2) 一套'供货稳定性优先'（激进，足量补货，低缺货）。\n"
        "每套方案给出每个 SKU 的 replenishment 数量（非负数字）。\n"
        "请先用不超过 100 字给出规划思路（reasoning），随后严格只输出如下 JSON（不要任何额外文字/代码块标记）：\n"
        '{"reasoning":"...","plans":[{"plan_id":"A","name":"保守方案","objective":"...",'
        '"strategy":"...","per_sku_replenish":{"SKU":数量,...}}, ...]}\n'
        f"数据：{json.dumps(summary, ensure_ascii=False)}"
    )
    system = "你是一个严谨的供应链调度规划器。先给出规划推理，再严格按指定 JSON 格式输出方案，不要多余文字。"
    content_buf: List[str] = []
    async for ev in llm.stream_chat(system, prompt, temperature=0.4, disable_thinking=True):
        # 关闭思考后，最终答案（JSON）落在 content；若有 reasoning 也一并展示
        if ev.get("reasoning") and on_think is not None:
            await on_think(ev["reasoning"])
        if ev.get("content"):
            content_buf.append(ev["content"])
    raw = "".join(content_buf)
    if not raw.strip():
        raise ValueError("模型未返回可解析的内容（可能被推理过程耗尽 token）")
    data = parse_plans_json(raw)
    # 把模型自述的 reasoning 推送到前端推理面板
    if data.get("reasoning") and on_think is not None:
        await on_think(data["reasoning"])

    plans: List[PlanResult] = []
    for i, p in enumerate(data.get("plans", [])):
        pid = p.get("plan_id") or chr(ord("A") + i)
        rep = {sku: float(p.get("per_sku_replenish", {}).get(sku, 0)) for sku in inv}
        plans.append(_make_plan(
            pid, p.get("name", f"方案{pid}"), p.get("objective", ""),
            p.get("strategy", ""), rep))
    if not plans:
        raise ValueError("LLM 未返回任何方案")
    return plans


# ----------------------- 评估（仿真 + 打分） -----------------------
def evaluate_plans(plans: List[PlanResult], context: Dict[str, Any]) -> Tuple[List[PlanResult], str]:
    inv = context["inventory"]
    fc = context["forecast"]
    log = context["logistics"]
    uc = context["unit_cost"]
    cons = context["constraints"]
    cycle = cons["replenish_cycle_days"]
    hr = cons["holding_rate"]
    budget = cons["max_budget"]

    raw_metrics: List[Dict[str, float]] = []
    for p in plans:
        rep = p.per_sku_replenish
        sim = tools.simulate_inventory(rep, inv, fc, log, cycle)
        logc = tools.logistics_cost(rep, log)
        over = tools.overstock_risk(rep, fc, inv, uc, hr, cycle)
        # 仓储成本：周期内日均库存（取非负）* 货值 * 持有率
        wh = 0.0
        for sku, series in sim["per_sku"].items():
            avg_inv = sum(max(0.0, x) for x in series) / len(series)
            wh += avg_inv * uc.get(sku, 1.0) * hr
        total_replenish = sum(rep.values())
        total_cost = wh + logc["total"]
        raw_metrics.append({
            "total_replenish": round(total_replenish, 2),
            "total_cost": round(total_cost, 2),
            "warehouse_cost": round(wh, 2),
            "logistics_cost": logc["total"],
            "overstock_cost": over["total_cost"],
            "stockout_rate": sim["stockout_rate"],
            "service_level": sim["service_level"],
        })
        p.projected_inventory = sim["per_sku"]
        p.projected_total = sim["total"]

    scores = tools.plan_score(raw_metrics, config.DEFAULT_SCORE_WEIGHTS, budget)
    for i, p in enumerate(plans):
        rm = raw_metrics[i]
        within = rm["total_cost"] <= budget * 1.005
        p.metrics = PlanMetrics(
            total_replenish=rm["total_replenish"], total_cost=rm["total_cost"],
            warehouse_cost=rm["warehouse_cost"], logistics_cost=rm["logistics_cost"],
            stockout_rate=rm["stockout_rate"], overstock_cost=rm["overstock_cost"],
            service_level=rm["service_level"], score=scores[i],
        )
        p.within_budget = within

    # 推荐：优先预算内分数最高；若都超预算则取分数最高
    in_budget = [p for p in plans if p.within_budget]
    pool = in_budget if in_budget else plans
    recommended = max(pool, key=lambda p: p.metrics.score).plan_id
    return plans, recommended


# ----------------------- 反思修正（预算约束） -----------------------
def reflect(plans: List[PlanResult], context: Dict[str, Any]) -> Tuple[List[PlanResult], bool]:
    budget = context["constraints"]["max_budget"]
    over = [p for p in plans if p.metrics.total_cost > budget]
    if not over:
        return plans, False
    new_plans: List[PlanResult] = []
    for p in plans:
        if p.metrics.total_cost <= budget:
            new_plans.append(p)
            continue
        scale = (budget * 0.99) / p.metrics.total_cost if p.metrics.total_cost > 0 else 1.0
        scale = max(0.0, min(1.0, scale))
        new_rep = {k: max(0.0, q * scale) for k, q in p.per_sku_replenish.items()}
        np = _make_plan(p.plan_id, p.name, p.objective,
                        p.strategy + "（已按预算缩放）", new_rep)
        new_plans.append(np)
    return evaluate_plans(new_plans, context)


# ----------------------- 对外主入口 -----------------------
async def generate(context: Dict[str, Any], llm: LLMClient | None = None,
                   on_think: Optional[Callable[[str], Awaitable[None]]] = None
                   ) -> Tuple[List[PlanResult], str]:
    """生成并评估方案（含可选 LLM 流式 / 回退）。"""
    plans: List[PlanResult]
    if llm is not None and llm.enabled:
        try:
            plans = await llm_plans(context, llm, on_think=on_think)
        except Exception:
            plans = heuristic_plans(context)
    else:
        plans = heuristic_plans(context)
    return evaluate_plans(plans, context)
