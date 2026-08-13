"""供应链智能调度 Agent —— 后端配置"""
from __future__ import annotations
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent  # backend/
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = os.getenv("SC_DB_PATH", str(DATA_DIR / "sc_agent.db"))

# 前端构建产物目录（生产模式下由 FastAPI 直接托管）
FRONTEND_DIST = ROOT_DIR.parent / "frontend" / "dist"


# ----------------------- .env 加载（轻量，无需第三方依赖） -----------------------
def _load_dotenv(path: Path) -> None:
    """读取 .env 文件注入环境变量（仅当对应变量尚未在进程中设置时）。"""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv(ROOT_DIR / ".env")


# ----------------------- 大模型供应商注册表 -----------------------
# 均为 OpenAI 兼容的 /chat/completions 接口。
# 用户提供的密钥经验证为「智谱 BigModel」可用；SiliconFlow 可留作自有密钥切换。
LLM_PROVIDERS = {
    "bigmodel": {
        "label": "智谱 BigModel · GLM-5.2",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "GLM-5.2",
    },
    "siliconflow": {
        "label": "SiliconFlow · DeepSeek-V3.2",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "deepseek-ai/DeepSeek-V3.2",
    },
}

LLM_PROVIDER = os.getenv("SC_LLM_PROVIDER", "bigmodel")  # bigmodel | siliconflow | （空=用本地启发式）
LLM_API_KEY = os.getenv("SC_LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("SC_LLM_BASE_URL", "")
LLM_MODEL = os.getenv("SC_LLM_MODEL", "")
LLM_TIMEOUT = float(os.getenv("SC_LLM_TIMEOUT", "45"))


def resolve_llm(provider: str | None = None) -> dict:
    """根据 provider 名称解析出 base_url / model；环境变量可覆盖默认值。"""
    prov = provider or LLM_PROVIDER
    reg = LLM_PROVIDERS.get(prov, {})
    base_url = LLM_BASE_URL or reg.get("base_url", "")
    model = LLM_MODEL or reg.get("model", "")
    return {"provider": prov, "base_url": base_url, "model": model}


# 可选：MySQL 连接（默认不启用，使用 SQLite）。如需切换，设置 SC_USE_MYSQL=1 并提供下方连接串。
USE_MYSQL = os.getenv("SC_USE_MYSQL", "0") == "1"
MYSQL_DSN = os.getenv("SC_MYSQL_DSN", "mysql+pymysql://root:root@127.0.0.1:3306/sc_agent")

# Agent 执行上限，防止死循环
MAX_AGENT_STEPS = int(os.getenv("SC_MAX_AGENT_STEPS", "64"))
MAX_REFLECT_ROUNDS = int(os.getenv("SC_MAX_REFLECT_ROUNDS", "3"))

# 多方案打分权重（成本↓、缺货↓、滞销↓、服务水平↑）
DEFAULT_SCORE_WEIGHTS = {
    "cost": 0.30,
    "stockout": 0.35,
    "overstock": 0.20,
    "service": 0.15,
}
