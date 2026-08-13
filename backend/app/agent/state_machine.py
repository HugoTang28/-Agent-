"""Agent 执行状态机

固定闭环：
  IDLE → DATA_CHECK → RISK_ANALYSIS → PLAN_GENERATE → SIMULATION → EVALUATE → FINISH
                                ↑________ 反思修正（REFLECT，可多轮）________|
"""
from __future__ import annotations
from enum import Enum
from typing import Dict, List

STATE_ORDER = [
    "IDLE",
    "DATA_CHECK",
    "RISK_ANALYSIS",
    "PLAN_GENERATE",
    "SIMULATION",
    "EVALUATE",
    "REFLECT",
    "FINISH",
]

# 节点元信息（供前端 X6 拓扑渲染）
NODE_META: Dict[str, Dict[str, str]] = {
    "IDLE": {"label": "空闲", "desc": "等待任务"},
    "DATA_CHECK": {"label": "数据校验", "desc": "检查库存/销量缺失与异常值"},
    "RISK_ANALYSIS": {"label": "风险识别", "desc": "识别缺货风险与滞销商品"},
    "PLAN_GENERATE": {"label": "方案生成", "desc": "生成保守/激进等差异化补货策略"},
    "SIMULATION": {"label": "仿真推演", "desc": "模拟各方案未来库存波动"},
    "EVALUATE": {"label": "对比评估", "desc": "量化成本与风险并打分"},
    "REFLECT": {"label": "反思修正", "desc": "自检预算/约束并重新调整"},
    "FINISH": {"label": "完成", "desc": "输出决策报告"},
}

VALID_TRANSITIONS: Dict[str, List[str]] = {
    "IDLE": ["DATA_CHECK"],
    "DATA_CHECK": ["RISK_ANALYSIS", "FINISH"],  # 校验失败可提前终止
    "RISK_ANALYSIS": ["PLAN_GENERATE"],
    "PLAN_GENERATE": ["SIMULATION"],
    "SIMULATION": ["EVALUATE"],
    "EVALUATE": ["REFLECT", "FINISH"],
    "REFLECT": ["PLAN_GENERATE", "FINISH"],  # 修正后回方案生成，或达标后完成
    "FINISH": [],
}


class StateMachine:
    def __init__(self):
        self.current = "IDLE"

    def can_transition(self, target: str) -> bool:
        return target in VALID_TRANSITIONS.get(self.current, [])

    def transition(self, target: str) -> bool:
        if not self.can_transition(target):
            raise ValueError(f"非法状态迁移：{self.current} → {target}")
        self.current = target
        return True

    def reset(self):
        self.current = "IDLE"
