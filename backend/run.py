"""后端启动入口

开发： uvicorn app.main:app --reload --port 8000
生产： python run.py
"""
import uvicorn
from app.main import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
