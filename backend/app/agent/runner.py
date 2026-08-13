"""Agent 执行编排器 + 实时事件总线（SSE 发布/订阅）

runner.run_task 按状态机闭环驱动 Agent，逐步通过 hub 推送 AgentEvent；
前端 X6 拓扑根据 state_change 事件点亮节点，日志流根据 log/tool_call 事件渲染。
"""
from __future__ import annotations
import asyncio
import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

from .. import config, db
from ..models import TaskRequest, AgentEvent, TaskResult, PlanResult, PlanMetrics
from .state_machine import StateMachine, NODE_META
from . import planner
from .llm import LLMClient


# ----------------------- 事件总线 -----------------------
class TaskHub:
    def __init__(self):
        self.runs: Dict[str, Dict[str, Any]] = {}

    def ensure(self, task_id: str) -> Dict[str, Any]:
        if task_id not in self.runs:
            self.runs[task_id] = {
                "events": [], "subs": set(),
                "status": "running", "result": None, "seq": 0,
            }
        return self.runs[task_id]

    async def publish(self, task_id: str, event: AgentEvent) -> None:
        run = self.ensure(task_id)
        payload = event.model_dump_json()
        run["events"].append(payload)
        run["seq"] += 1
        db.save_event(task_id, run["seq"], payload)
        for q in list(run["subs"]):
            await q.put(event)

    def subscribe(self, task_id: str) -> asyncio.Queue:
        run = self.ensure(task_id)
        q: asyncio.Queue = asyncio.Queue()
        run["subs"].add(q)
        return q

    def buffered(self, task_id: str) -> List[str]:
        return list(self.ensure(task_id)["events"])

    def set_result(self, task_id: str, result: TaskResult) -> None:
        run = self.ensure(task_id)
        run["result"] = result
        run["status"] = result.status


HUB = TaskHub()


# ----------------------- 报告生成 -----------------------
def build_report(req: TaskRequest, result: TaskResult, risks: List[Dict[str, Any]],
                 context: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append(f"# 供应链智能调度决策报告")
    lines.append(f"\n> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
    lines.append(f"> 任务编号：`{result.task_id}`  ")
    lines.append(f"> 补货周期：{req.constraints.replenish_cycle_days} 天  ")
    lines.append(f"> 预算上限：¥{req.constraints.max_budget:,.0f}  ")
    lines.append(f"> 安全库存系数：{req.constraints.safety_stock_coef}  ")
    lines.append(f"> 目标服务水平：{req.constraints.target_service_level:.0%}")
    lines.append("\n## 一、执行摘要")
    if result.recommended_plan_id:
        rec = next((p for p in result.plans if p.plan_id == result.recommended_plan_id), None)
        if rec:
            lines.append(f"\n**推荐方案：{rec.name}（{rec.plan_id}）** —— {rec.objective}")
            lines.append(f"- 综合评分：**{rec.metrics.score}** / 100")
            lines.append(f"- 总补货量：{rec.metrics.total_replenish:,.1f} 件")
            lines.append(f"- 综合成本：¥{rec.metrics.total_cost:,.0f}（仓储 ¥{rec.metrics.warehouse_cost:,.0f} + 物流 ¥{rec.metrics.logistics_cost:,.0f}）")
            lines.append(f"- 预估缺货率：{rec.metrics.stockout_rate:.1%}（服务水平 {rec.metrics.service_level:.1%}）")
            lines.append(f"- 滞销风险成本：¥{rec.metrics.overstock_cost:,.0f}")
            lines.append(f"- 预算内：{'是' if rec.within_budget else '否 ⚠️'}")
    lines.append("\n## 二、风险预警")
    if risks:
        for r in risks:
            lines.append(f"- 【{r.get('level','中')}】{r.get('sku','')}：{r.get('msg','')}")
    else:
        lines.append("- 未发现显著风险。")
    lines.append("\n## 三、多方案对比")
    header = "| 方案 | 策略 | 补货量 | 综合成本(¥) | 缺货率 | 滞销成本(¥) | 评分 | 预算内 |"
    sep = "| --- | --- | --- | --- | --- | --- | --- | --- |"
    lines.append("\n" + header)
    lines.append(sep)
    for p in result.plans:
        m = p.metrics
        lines.append(
            f"| {p.name}({p.plan_id}) | {p.strategy} | {m.total_replenish:,.0f} | "
            f"{m.total_cost:,.0f} | {m.stockout_rate:.1%} | {m.overstock_cost:,.0f} | "
            f"**{m.score}** | {'是' if p.within_budget else '否'} |")
    lines.append("\n## 四、推荐方案补货明细（Top SKU）")
    if result.recommended_plan_id:
        rec = next((p for p in result.plans if p.plan_id == result.recommended_plan_id), None)
        if rec:
            top = sorted(rec.per_sku_replenish.items(), key=lambda x: -x[1])[:12]
            lines.append("\n| SKU | 建议补货量 | 当前库存 | 预测需求 |")
            lines.append("| --- | --- | --- | --- |")
            for sku, qty in top:
                cur = context["inventory"].get(sku, {}).get("current_stock", 0)
                fc = context["forecast"].get(sku, {}).get("forecast", 0)
                lines.append(f"| {sku} | {qty:,.1f} | {cur:,.0f} | {fc:,.0f} |")
    lines.append("\n## 五、决策建议")
    lines.append(result.summary or "请结合业务实际与现金流情况，确认推荐方案后下发采购单。")
    lines.append("\n---\n*本报告由供应链智能调度 Agent 自动生成，数值结论由确定性计算工具得出。*")
    return "\n".join(lines)


# ----------------------- 数据校验 -----------------------
def validate_data(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    for sku in context["skus"]:
        inv = context["inventory"][sku]
        if inv["current_stock"] < 0:
            issues.append({"level": "高", "sku": sku, "msg": "当前库存为负，数据异常"})
        if inv["safety_stock"] <= 0:
            issues.append({"level": "低", "sku": sku, "msg": "未设置安全库存，已按 0 处理"})
        hist = context["sales_history"].get(sku, [])
        if not hist:
            issues.append({"level": "中", "sku": sku, "msg": "缺少历史销量，预测退化为 0"})
        elif any(q < 0 for q in hist):
            issues.append({"level": "高", "sku": sku, "msg": "销量存在负值异常"})
    return issues


# ----------------------- 主执行 -----------------------
async def run_task(task_id: str, req: TaskRequest) -> None:
    sm = StateMachine()
    # 根据请求选择 LLM 供应商；auto 跟随服务端配置，local 强制本地启发式
    if req.llm_provider == "local":
        llm = LLMClient(provider=None)
        llm.enabled = False
    else:
        prov = None if req.llm_provider in ("auto", "") else req.llm_provider
        llm = LLMClient(provider=prov)
    started = datetime.now().isoformat(timespec="seconds")

    async def emit_state(state: str, message: str = ""):
        sm.transition(state)
        meta = NODE_META.get(state, {})
        ev = AgentEvent(type="state_change", state=state,
                        message=message or meta.get("desc", ""),
                        ts=time.time(),
                        data={"label": meta.get("label", state)})
        await HUB.publish(task_id, ev)

    async def emit_log(message: str, data: Optional[dict] = None):
        await HUB.publish(task_id, AgentEvent(type="log", message=message, ts=time.time(), data=data))

    async def emit_tool(tool: str, summary: str, data: Optional[dict] = None):
        await HUB.publish(task_id, AgentEvent(type="tool_call", message=f"🔧 调用工具 {tool}：{summary}",
                                              ts=time.time(), data={"tool": tool, **(data or {})}))

    async def emit_llm_think(chunk: str):
        await HUB.publish(task_id, AgentEvent(type="llm_think", message=chunk, ts=time.time()))
    try:
        await emit_state("DATA_CHECK", "校验库存 / 销量 / 物流数据完整性与异常值")
        context = planner.build_context(req)
        issues = validate_data(context)
        if issues:
            await emit_log(f"数据校验发现 {len(issues)} 项问题", {"issues": issues})
        else:
            await emit_log("数据校验通过，无异常")

        await emit_state("RISK_ANALYSIS", "识别缺货风险 SKU 与滞销商品")
        await emit_tool("inventory_health", "计算周转天数与缺货风险系数")
        risk_skus = [s for s, h in context["health"].items() if h["status"] != "正常"]
        await emit_log(f"识别到 {len(risk_skus)} 个风险 SKU：{', '.join(risk_skus) or '无'}")

        risks: List[Dict[str, Any]] = []
        for s, h in context["health"].items():
            if h["status"] == "缺货风险":
                risks.append({"level": "高", "sku": s, "msg": f"当前库存 {h['current_stock']} 低于安全库存 {h['safety_stock']}，缺货风险系数 {h['stockout_risk']}"})
            elif h["status"] == "滞销预警":
                risks.append({"level": "中", "sku": s, "msg": f"周转天数 {h['turnover_days']} 天，存在滞销预警"})

        await emit_state("PLAN_GENERATE", "生成保守 / 激进 / 均衡 三套差异化补货策略")
        await emit_tool("sales_forecast", "基于加权平均预测未来需求",
                        {"sample": {k: context["forecast"][k] for k in list(context["forecast"])[:3]}})
        mode = "LLM 规划器" if (llm.enabled) else "本地启发式规划器"
        await emit_log(f"使用{mode}生成方案" + (f"（{llm.model}）" if llm.enabled else ""))
        if llm.enabled:
            await emit_log("🧠 LLM 规划思考中，实时输出推理过程…")
        async def on_think(chunk: str):
            await emit_llm_think(chunk)
        plans, recommended = await planner.generate(
            context, llm if llm.enabled else None, on_think=on_think)
        await HUB.publish(task_id, AgentEvent(type="plan", message="方案生成完成", ts=time.time(),
                                              data={"plans": [p.model_dump() for p in plans], "recommended": recommended}))

        await emit_state("SIMULATION", "仿真各方案未来库存波动")
        await emit_tool("simulate_inventory", f"逐 SKU 模拟未来 {req.constraints.replenish_cycle_days} 天库存曲线")
        await emit_log("仿真推演完成，已生成库存走势序列")

        await emit_state("EVALUATE", "量化成本与风险并跨方案打分")
        await emit_tool("logistics_cost", "测算各方案物流运费")
        await emit_tool("overstock_risk", "仿真过量采购滞销损失")
        await emit_tool("plan_score", "多维度加权综合打分",
                        {"scores": {p.plan_id: p.metrics.score for p in plans}})
        await emit_log("方案评分完成")

        # 反思修正（最多 MAX_REFLECT_ROUNDS 轮）
        await emit_state("REFLECT", "自检预算与约束条件")
        reflect_round = 0
        while reflect_round < config.MAX_REFLECT_ROUNDS:
            new_plans, changed = planner.reflect(plans, context)
            if not changed:
                await emit_log("所有方案均在预算内，无需修正")
                break
            plans = new_plans
            reflect_round += 1
            recommended = next((p.plan_id for p in plans if p.plan_id == recommended), plans[0].plan_id)
            await emit_log(f"第 {reflect_round} 轮反思：存在超预算方案，已按比例缩放调整")
            await HUB.publish(task_id, AgentEvent(type="plan", message="方案已修正", ts=time.time(),
                                                  data={"plans": [p.model_dump() for p in plans], "recommended": recommended}))
            # 继续循环，直至预算内或达到最大反思轮次（收敛）

        # 最终推荐
        in_budget = [p for p in plans if p.within_budget]
        pool = in_budget if in_budget else plans
        recommended = max(pool, key=lambda p: p.metrics.score).plan_id

        summary = (
            f"综合成本、缺货率、滞销风险与服务水平，推荐采用【{next(p.name for p in plans if p.plan_id==recommended)}】。"
            f"该方案综合评分 {next(p.metrics.score for p in plans if p.plan_id==recommended)}，"
            f"预估缺货率 {next(p.metrics.stockout_rate for p in plans if p.plan_id==recommended):.1%}，"
            f"综合成本 ¥{next(p.metrics.total_cost for p in plans if p.plan_id==recommended):,.0f}。"
        )

        await emit_state("FINISH", "生成决策报告")
        report = build_report(req, TaskResult(task_id=task_id, status="done",
                                              recommended_plan_id=recommended, plans=plans,
                                              summary=summary), risks, context)
        result = TaskResult(
            task_id=task_id, status="done", recommended_plan_id=recommended,
            plans=plans, report_markdown=report, risks=risks, summary=summary,
        )
        HUB.set_result(task_id, result)
        db.save_task(
            task_id=task_id, created_at=started, status="done",
            constraints=json.dumps(req.constraints.model_dump(), ensure_ascii=False),
            input_summary=f"{len(context['skus'])} 个 SKU，演示数据：{req.demo}",
            plans=json.dumps([p.model_dump() for p in plans], ensure_ascii=False),
            report=report, summary=summary, recommended=recommended,
        )
        await HUB.publish(task_id, AgentEvent(type="result", message="调度完成", ts=time.time(),
                                              data=result.model_dump()))
    except Exception as e:  # 兜底，避免 Agent 静默挂死
        err = str(e)
        await HUB.publish(task_id, AgentEvent(type="error", message=f"执行异常：{err}", ts=time.time()))
        db.save_task(
            task_id=task_id, created_at=started, status="error",
            constraints=json.dumps(req.constraints.model_dump(), ensure_ascii=False),
            input_summary="执行异常", plans="[]", report="", summary="", recommended=None,
        )
        HUB.ensure(task_id)["status"] = "error"
