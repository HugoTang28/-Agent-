"""FastAPI 入口：CORS、路由挂载、生产环境托管前端构建产物"""
from __future__ import annotations
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, db
from .routers import task, data, history

app = FastAPI(title="供应链智能调度 Agent API", version="1.0.0")
db.init_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(task.router)
app.include_router(data.router)
app.include_router(history.router)


@app.get("/api/health")
async def health():
    providers = [
        {"id": "auto", "label": "自动（跟随服务端配置）"},
        {"id": "local", "label": "本地启发式（无需 API Key）"},
    ]
    for pid, meta in config.LLM_PROVIDERS.items():
        providers.append({"id": pid, "label": meta["label"]})
    return {
        "status": "ok",
        "llm_enabled": bool(config.LLM_API_KEY),
        "provider": config.LLM_PROVIDER,
        "providers": providers,
        "db": config.DB_PATH,
        "time": __import__("datetime").datetime.now().isoformat(),
    }


# 生产环境：若前端已构建（frontend/dist），由 FastAPI 直接托管
if config.FRONTEND_DIST.exists():
    dist = config.FRONTEND_DIST
    app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def spa(full_path: str):
        if full_path.startswith("api"):
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="not found")
        index = dist / "index.html"
        return FileResponse(str(index))
