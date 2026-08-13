"""生成供应链调度示例数据集（可直接被前端 CSV 导入）。

输出：
  sample_data/inventory.csv   列: sku_id,name,current_stock,safety_stock,unit_cost,warehouse
  sample_data/sales.csv       列: sku_id,date,qty
  sample_data/logistics.csv   列: sku_id,distance_km,lead_time_days,rate_per_unit_km,base_fee

使用固定种子，保证可复现。
"""
from __future__ import annotations
import csv
import math
import os
import random
from datetime import date, timedelta

OUT_DIR = os.path.join(os.path.dirname(__file__), "sample_data")
os.makedirs(OUT_DIR, exist_ok=True)

# 与内置演示数据一致的 SKU 目录：(sku_id, 名称, 单位成本)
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

# 每个 SKU 的日均基础需求（用于构造销量与库存场景）
BASE_DEMAND = [12, 8, 20, 40, 18, 6, 30, 25, 9, 14, 22, 11]

# 仓库分配（演示多仓）
WAREHOUSES = ["华东仓", "华南仓", "华北仓"]
WAREHOUSE_OF = {i: WAREHOUSES[i % len(WAREHOUSES)] for i in range(len(SKU_CATALOG))}

DAYS = 90
END_DATE = date(2026, 8, 12)  # 截至演示日前一天
START_DATE = END_DATE - timedelta(days=DAYS - 1)


def gen():
    rng = random.Random(20240813)
    inventory_rows = []
    sales_rows = []
    logistics_rows = []

    for i, (sku, name, cost) in enumerate(SKU_CATALOG):
        bd = BASE_DEMAND[i]

        # ---- 库存：刻意制造三类场景（正常 / 缺货风险 / 滞销预警）----
        if i in (1, 4, 8):                       # 偏低库存 → 缺货风险
            cur = rng.uniform(0, bd * 2)
        elif i in (5, 10):                       # 极高库存 → 滞销预警
            cur = bd * rng.uniform(40, 70)
        else:                                    # 正常区间
            cur = bd * rng.uniform(6, 16)
        safety = bd * 5
        inventory_rows.append({
            "sku_id": sku, "name": name,
            "current_stock": round(cur, 1),
            "safety_stock": round(safety, 1),
            "unit_cost": cost,
            "warehouse": WAREHOUSE_OF[i],
        })

        # ---- 销量：正弦季节 + 轻微上升趋势 + 固定噪声 ----
        for d in range(DAYS):
            seasonal = 1 + 0.25 * math.sin(2 * math.pi * d / 30.0)
            trend = 1 + 0.002 * d
            noise = 1 + (rng.random() - 0.5) * 0.2
            qty = max(0.0, bd * seasonal * trend * noise)
            day = (START_DATE + timedelta(days=d)).isoformat()
            sales_rows.append({
                "sku_id": sku, "date": day, "qty": round(qty, 1),
            })

        # ---- 物流：距离 / 时效 / 费率 / 基础费 ----
        logistics_rows.append({
            "sku_id": sku,
            "distance_km": round(rng.uniform(120, 1800), 0),
            "lead_time_days": round(rng.uniform(2, 7), 0),
            "rate_per_unit_km": round(rng.uniform(0.008, 0.05), 3),
            "base_fee": round(rng.uniform(10, 60), 0),
        })

    _write("inventory.csv",
           ["sku_id", "name", "current_stock", "safety_stock", "unit_cost", "warehouse"],
           inventory_rows)
    _write("sales.csv", ["sku_id", "date", "qty"], sales_rows)
    _write("logistics.csv",
           ["sku_id", "distance_km", "lead_time_days", "rate_per_unit_km", "base_fee"],
           logistics_rows)

    print(f"已生成示例数据 -> {OUT_DIR}")
    print(f"  库存 {len(inventory_rows)} 行 | 销量 {len(sales_rows)} 行(={len(SKU_CATALOG)}SKU×{DAYS}天) | 物流 {len(logistics_rows)} 行")


def _write(name, headers, rows):
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    gen()
