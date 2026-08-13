"""Agent 内置数值工具集（纯 Python 确定性计算，绝不依赖大模型做数学）

工具清单：
  T1  sales_forecast       销量预测（加权平均 / 移动平均）
  T2  inventory_health     库存健康计算（周转天数、缺货风险系数）
  T3  logistics_cost       物流成本测算
  T4  overstock_risk       滞销风险仿真（过量采购积压损失）
  T5  plan_score           多维度加权方案打分（跨方案归一化）
"""
from __future__ import annotations
from typing import Dict, List, Any


# ------------------------- T1 销量预测 -------------------------
def sales_forecast(history: Dict[str, List[float]], cycle_days: int,
                   method: str = "weighted") -> Dict[str, Dict[str, float]]:
    """基于历史日销量预测未来一个补货周期的需求。

    method='weighted'：越近的权重越高（线性加权），并叠加简单趋势修正。
    返回 {sku: {daily_avg, forecast, trend}}。
    """
    out: Dict[str, Dict[str, float]] = {}
    for sku, series in history.items():
        if not series:
            out[sku] = {"daily_avg": 0.0, "forecast": 0.0, "trend": 0.0}
            continue
        n = len(series)
        if method == "simple":
            daily_avg = sum(series) / n
        else:  # weighted：近期权重更高
            weights = [i + 1 for i in range(n)]
            wsum = sum(weights)
            daily_avg = sum(w * s for w, s in zip(weights, series)) / wsum
        # 趋势：后 1/3 均值 vs 前 1/3 均值
        trend = 0.0
        if n >= 6:
            k = max(1, n // 3)
            first = sum(series[:k]) / k
            last = sum(series[-k:]) / k
            trend = (last - first) / first if first else 0.0
        forecast = max(0.0, daily_avg * cycle_days * (1 + trend))
        out[sku] = {
            "daily_avg": round(daily_avg, 2),
            "forecast": round(forecast, 2),
            "trend": round(trend, 3),
        }
    return out


# ------------------------- T2 库存健康 -------------------------
def inventory_health(inventory: Dict[str, Dict[str, Any]], forecast: Dict[str, Dict[str, float]],
                     safety_coef: float = 1.0) -> Dict[str, Dict[str, Any]]:
    """计算周转天数、缺货风险系数，并标记状态（正常 / 缺货风险 / 滞销预警）。"""
    out: Dict[str, Dict[str, Any]] = {}
    for sku, inv in inventory.items():
        cur = float(inv["current_stock"])
        safety = float(inv.get("safety_stock", 0)) * safety_coef
        daily = forecast.get(sku, {}).get("daily_avg", 0.0)
        turnover = cur / daily if daily > 0 else float("inf")
        # 缺货风险系数：当现有库存低于安全库存时，缺口相对日均需求越大风险越高
        if daily > 0:
            deficit = max(0.0, safety - cur)
            risk = min(1.0, deficit / (daily * 7))  # 以 7 天缓冲衡量
        else:
            risk = 1.0 if cur <= safety else 0.0
        status = "正常"
        if cur <= safety:
            status = "缺货风险"
        elif turnover > 60:
            status = "滞销预警"
        out[sku] = {
            "current_stock": cur,
            "safety_stock": round(safety, 2),
            "turnover_days": (round(turnover, 1) if turnover != float("inf") else 999.0),
            "stockout_risk": round(risk, 3),
            "status": status,
        }
    return out


# ------------------------- T3 物流成本 -------------------------
def logistics_cost(replenish: Dict[str, float], logistics: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """根据运量、距离、时效测算运费：cost = base_fee + rate_per_unit_km * distance * qty。"""
    total = 0.0
    detail: Dict[str, float] = {}
    for sku, qty in replenish.items():
        if qty <= 0:
            detail[sku] = 0.0
            continue
        log = logistics.get(sku, {})
        dist = float(log.get("distance_km", 0))
        base = float(log.get("base_fee", 20.0))
        rate = float(log.get("rate_per_unit_km", 0.02))
        cost = base + rate * dist * qty
        detail[sku] = round(cost, 2)
        total += cost
    return {"total": round(total, 2), "detail": detail}


# ------------------------- T4 滞销风险仿真 -------------------------
def overstock_risk(replenish: Dict[str, float], forecast: Dict[str, Dict[str, float]],
                   inventory: Dict[str, Dict[str, Any]], unit_cost: Dict[str, float],
                   holding_rate: float = 0.01, cycle_days: int = 30) -> Dict[str, Any]:
    """预估过量采购带来的积压损失：期末库存超出安全缓冲的部分计入持有/折价成本。"""
    total_cost = 0.0
    overstock_units: Dict[str, float] = {}
    for sku, qty in replenish.items():
        fc = forecast.get(sku, {}).get("forecast", 0.0)
        cur = float(inventory.get(sku, {}).get("current_stock", 0))
        safety = float(inventory.get(sku, {}).get("safety_stock", 0)) * 1.5
        end_inv = cur + qty - fc
        over = max(0.0, end_inv - safety)
        cost = over * unit_cost.get(sku, 1.0) * holding_rate * (cycle_days / 30.0)
        overstock_units[sku] = round(over, 2)
        total_cost += cost
    return {"total_cost": round(total_cost, 2), "overstock_units": overstock_units}


# ------------------------- 仿真推演（供 T5 / 前端图表使用） -------------------------
def simulate_inventory(plan_replenish: Dict[str, float], inventory: Dict[str, Dict[str, Any]],
                       forecast: Dict[str, Dict[str, float]], logistics: Dict[str, Dict[str, Any]],
                       cycle_days: int = 30) -> Dict[str, Any]:
    """逐 SKU 模拟未来 cycle_days 天库存曲线。补货在 lead_time 当天到货。"""
    per_sku: Dict[str, List[float]] = {}
    stockout_sku_days = 0
    total_sku_days = 0
    for sku, inv in inventory.items():
        cur = float(inv["current_stock"])
        daily = forecast.get(sku, {}).get("daily_avg", 0.0)
        lead = float(logistics.get(sku, {}).get("lead_time_days", 3))
        qty = float(plan_replenish.get(sku, 0.0))
        series: List[float] = []
        running = cur
        for day in range(cycle_days):
            if abs(day - lead) < 0.5:  # 到货日
                running += qty
            running -= daily
            if running < 0:
                stockout_sku_days += 1
            else:
                pass
            series.append(round(running, 2))
            total_sku_days += 1
        per_sku[sku] = series
    # 汇总库存曲线
    skus = list(inventory.keys())
    total_series: List[float] = []
    for day in range(cycle_days):
        total_series.append(round(sum(per_sku[s][day] for s in skus), 2))
    stockout_rate = stockout_sku_days / total_sku_days if total_sku_days else 0.0
    return {
        "per_sku": per_sku,
        "total": total_series,
        "stockout_rate": round(stockout_rate, 4),
        "service_level": round(1 - stockout_rate, 4),
    }


# ------------------------- T5 方案打分（绝对基准加权） -------------------------
def plan_score(plans_metrics: List[Dict[str, float]], weights: Dict[str, float],
               budget: float = 1e9) -> List[float]:
    """多维度加权综合打分（0~100）。

    各维度以"绝对基准"换算为 0~1 的子分（越低越好的指标取 1-归一化）：
      - 成本：相对预算的占用率（cost/budget），越低分越高；
      - 缺货：1 - 缺货率；
      - 滞销：1 - 滞销成本/总成本；
      - 服务水平：直接取值。
    返回与输入等长的分数列表。绝对基准比跨方案 min-max 更可解释，且方案间天然分化。
    """
    if not plans_metrics:
        return []
    scores = []
    for m in plans_metrics:
        cost_score = max(0.0, 1.0 - m["total_cost"] / budget) if budget > 0 else 0.5
        stockout_score = 1.0 - min(1.0, max(0.0, m["stockout_rate"]))
        service_score = min(1.0, max(0.0, m["service_level"]))
        ref = max(1.0, m["total_cost"])
        overstock_score = 1.0 - min(1.0, m["overstock_cost"] / ref)
        sc = (weights["cost"] * cost_score + weights["stockout"] * stockout_score
              + weights["overstock"] * overstock_score + weights["service"] * service_score) * 100.0
        scores.append(round(sc, 2))
    return scores


__all__ = [
    "sales_forecast", "inventory_health", "logistics_cost",
    "overstock_risk", "simulate_inventory", "plan_score",
]
