"""可选的 LLM 客户端（智谱 BigModel / SiliconFlow 等 OpenAI 兼容接口）

关键设计（面试核心）：
- 仅在配置了 API Key 时启用；否则 Agent 使用本地启发式规划器，整套系统无需联网/密钥即可完整运行。
- 即使接入 LLM，也只让它做"规划推理"与"结构化方案产出"，所有数值运算
  （预测/成本/风险/打分）都由 tools.py 的确定性函数完成，避免大模型做数学产生幻觉。
- 支持流式输出：把模型的推理/thinking 过程实时推送前端，强化"Agent 在思考"的观感。
"""
from __future__ import annotations
import json
import re
import httpx
from typing import AsyncIterator, Optional
from .. import config


class LLMClient:
    def __init__(self, provider: Optional[str] = None, api_key: Optional[str] = None,
                 base_url: Optional[str] = None, model: Optional[str] = None):
        """
        provider: bigmodel | siliconflow | None(跟随服务端配置)
        api_key / base_url / model: 显式传参 > 环境变量 > 供应商注册表默认值
        """
        resolved = config.resolve_llm(provider)
        self.provider = resolved["provider"]
        self.api_key = api_key or config.LLM_API_KEY
        self.base_url = (base_url or resolved["base_url"]).rstrip("/")
        self.model = model or resolved["model"]
        # 没有密钥则视为不可用（走本地启发式）
        self.enabled = bool(self.api_key) and bool(self.base_url) and bool(self.model)

    async def chat(self, system: str, user: str, temperature: float = 0.3) -> str:
        if not self.enabled:
            raise RuntimeError("LLM 未配置")
        url = self.base_url + "/chat/completions"
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}",
                   "Content-Type": "application/json; charset=utf-8"}
        async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"] or ""

    async def stream_chat(self, system: str, user: str,
                          temperature: float = 0.4,
                          disable_thinking: bool = False) -> AsyncIterator[dict]:
        """流式对话，逐块 yield {"reasoning": str, "content": str}。

        兼容 GLM 等推理模型：思考过程在 reasoning_content，最终答案在 content。
        调用方应把 reasoning 用于实时展示、把 content 拼接用于结构化解析。
        disable_thinking: 关闭模型的显式思考（推理）阶段，直接产出答案，
        可避免 reasoning 耗尽 token 预算导致最终 JSON 被截断。
        """
        if not self.enabled:
            raise RuntimeError("LLM 未配置")
        url = self.base_url + "/chat/completions"
        payload = {
            "model": self.model,
            "temperature": temperature,
            "stream": True,
            "max_tokens": 6000,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if disable_thinking:
            payload["thinking"] = {"type": "disabled"}
        headers = {"Authorization": f"Bearer {self.api_key}",
                   "Content-Type": "application/json; charset=utf-8"}
        async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    chunk = line[len("data:"):].strip()
                    if chunk == "[DONE]":
                        break
                    try:
                        obj = json.loads(chunk)
                    except json.JSONDecodeError:
                        continue
                    try:
                        delta = obj["choices"][0]["delta"]
                    except (KeyError, IndexError):
                        continue
                    r = delta.get("reasoning_content") or ""
                    c = delta.get("content") or ""
                    if r or c:
                        yield {"reasoning": r, "content": c}

    async def generate_plans_json(self, prompt: str) -> dict:
        """一次性（非流式）要求模型产出结构化 JSON 方案，解析失败抛异常由调用方重试/回退。"""
        raw = await self.chat(
            "你是一个供应链调度规划器。只输出可被 JSON.parse 解析的对象，不要任何解释性文字与代码块标记。",
            prompt, temperature=0.4,
        )
        return parse_plans_json(raw)


def parse_plans_json(raw: str) -> dict:
    """鲁棒解析：剥离 ```json 代码块、提取第一个 { 到最后一个 } 之间的 JSON。"""
    if raw is None:
        raise ValueError("空响应")
    text = raw.strip()
    # 去掉 ```json ... ``` 包裹
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    # 提取最外层花括号
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("响应中未找到 JSON 对象")
    text = text[start:end + 1]
    data = json.loads(text)
    if not isinstance(data, dict) or "plans" not in data:
        raise ValueError("JSON 缺少 plans 字段")
    if not isinstance(data["plans"], list) or not data["plans"]:
        raise ValueError("plans 为空")
    return data
