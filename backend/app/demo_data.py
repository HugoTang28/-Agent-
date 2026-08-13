"""内置演示数据集：12 个 SKU，近 90 天销量 + 库存 + 物流

使用确定性伪随机（固定种子）生成，保证每次演示数据一致、可复现。
"""
from __future__ import annotations
import math
import random
from .models import TaskRequest, InventoryRecord, SalesPoint, LogisticsRecord, Constraints


SKU_CATALOG = [
    ("SKU-A01", "无线蓝牙耳机", 35.0),
    ("SKU-A02", "机械键盘", 88.0),
    ("SKU-A03", "游戏鼠标", 45.0),
    ("SKU-B01", "USB-C 充电线", 6.5),
    ("SKU-B02", "65W 氮化镓充电器", 79.0),
    ("SKU-C01", "4K 显示器 27寸", 1100.0),
    ("SKU-C02", "笔记本支架", 59.0),
    ("SKU-D01", "人体工学椅", 690.0),
    ("SKU-D02", "桌面收纳盒", 22.0),
    ("SKU-E01", "智能台灯", 129.0),
    ("SKU-E02", "降噪耳塞", 15.0),
    ("SKU-F01", "便携固态硬盘 1T", 420.0),
]


def get_demo_request() -> TaskRequest:
    rng = random.Random(20240813)
    inventory: List[InventoryRecord] = []
    sales: List[SalesPoint] = []
    logistics: List[LogisticsRecord] = []

    base_demand = [12, 8, 20, 40, 18, 6, 30, 25, 9, 14, 22, 11]
    for i, (sku, name, cost) in enumerate(SKU_CATALOG):
        bd = base_demand[i]
        # 当前库存与是否缺货风险（部分 SKU 制造缺货场景）
        if i in (1, 4, 8):
            cur = rng.uniform(0, bd * 2)          # 偏低库存 → 缺货风险
        elif i in (5, 10):
            cur = bd * rng.uniform(40, 70)         # 极高库存 → 滞销预警
        else:
            cur = bd * rng.uniform(6, 16)
        safety = bd * 5
        inventory.append(InventoryRecord(
            sku_id=sku, name=name, current_stock=round(cur, 1),
            safety_stock=round(safety, 1), unit_cost=cost, warehouse="华东仓",
        ))
        # 90 天销量：正弦季节 + 趋势 + 固定噪声
        for d in range(90):
            seasonal = 1 + 0.25 * math.sin(2 * math.pi * d / 30.0)
            trend = 1 + 0.002 * d
            noise = 1 + (rng.random() - 0.5) * 0.2
            qty = max(0.0, bd * seasonal * trend * noise)
            sales.append(SalesPoint(sku_id=sku, date=f"day-{d+1:02d}", qty=round(qty, 1)))
        logistics.append(LogisticsRecord(
            sku_id=sku,
            distance_km=round(rng.uniform(120, 1800), 0),
            lead_time_days=round(rng.uniform(2, 7), 0),
            rate_per_unit_km=round(rng.uniform(0.008, 0.05), 3),
            base_fee=round(rng.uniform(10, 60), 0),
        ))

    return TaskRequest(
        constraints=Constraints(
            replenish_cycle_days=30, safety_stock_coef=1.0,
            max_budget=2_000_000.0, target_service_level=0.95, holding_rate=0.01,
        ),
        inventory=inventory, sales=sales, logistics=logistics, demo=True,
    )
