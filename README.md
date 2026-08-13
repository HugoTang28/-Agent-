# 供应链智能调度 Agent 可视化平台

面向商品补货场景的智能调度 Agent 系统。**前端**基于 React + TS + AntV X6 构建可视化操作台，
通过 **SSE** 实时流式接收 Agent 执行过程；**后端**基于 FastAPI 自研 Agent 状态机，内置 5 个确定性
数值计算工具完成需求预测、库存风险测算、物流/滞销成本与方案打分。

> 设计亮点：**区分「大模型推理」与「确定性数值运算」**——所有数学由纯 Python 工具函数完成，
> 大模型只负责规划推理（可选接入 DeepSeek/GLM，未配置时自动回退本地启发式规划器），
> 因此**整套系统无需任何 API Key 即可完整运行、可演示、可测试**。

---

## 功能清单

- 数据录入 / 导入：CSV 导入库存、历史销量、物流时效；表单手动录入；一键加载演示数据集（12 SKU / 90 天）
- Agent 任务约束：补货周期、安全库存系数、最大采购预算、目标服务水平
- **Agent 执行链路可视化**（AntV X6）：节点随状态机依次点亮（数据校验→风险识别→方案生成→仿真推演→对比评估→反思修正→完成）
- **多方案对比看板**：并列展示保守 / 激进 / 均衡三套方案，补货量、综合成本、缺货率、服务水平、滞销成本、综合评分，支持排序与筛选
- **库存仿真图表**（ECharts）：未来 30 天各方案库存走势
- **决策报告**（Monaco Editor）：结构化 Markdown 报告，支持导出 MD / PDF
- **实时消息流**（SSE）：Agent 每一步思考与工具调用渐进式渲染
- **历史任务回溯**：查看过往调度方案与完整 Agent 推演过程

## 目录结构

```
backend/                FastAPI 后端
  app/
    main.py             FastAPI 入口（CORS / 路由 / 托管前端构建产物）
    config.py           配置（LLM、SQLite、权重、上限）
    models.py           Pydantic 数据模型
    db.py               SQLite 持久化
    demo_data.py        内置演示数据集（确定性生成）
    agent/
      tools.py          T1~T5 五个数值工具（纯 Python 确定性计算）
      state_machine.py  状态机定义与迁移校验
      llm.py            可选 LLM 客户端（DeepSeek/GLM，OpenAI 兼容）
      planner.py        方案生成 + 仿真评估 + 反思修正
      runner.py         Agent 编排 + SSE 事件总线
    routers/            task / data / history 路由
  e2e_test.mjs          端到端 SSE 测试脚本
frontend/               React + TS + Vite 前端
  src/
    api/client.ts       REST + SSE 客户端
    store/useTaskStore  Zustand 状态管理
    components/         DataImport / TaskConfig / AgentFlow / LogStream
                        / PlanCompare / SimulationChart / ReportView / History
```

## 快速开始

### 1. 后端
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # 或你的虚拟环境
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# 健康检查： http://127.0.0.1:8000/api/health
```

### 2. 前端（开发模式，推荐）
```bash
cd frontend
npm install
npm run dev          # http://127.0.0.1:5173 （已配置 /api 代理到 8000）
```

### 3. 生产模式（单进程托管）
```bash
cd frontend && npm run build     # 产物输出到 frontend/dist
cd ../backend && uvicorn app.main:app --port 8000
# 访问 http://127.0.0.1:8000 即为完整应用（前端由 FastAPI 直接托管）
```

## 接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 / LLM 开关 |
| GET | `/api/demo` | 获取内置演示数据集 |
| POST | `/api/data/validate` | 仅做数据校验，不触发计算 |
| POST | `/api/task/start` | 启动一次调度任务，返回 `task_id` |
| GET | `/api/task/{id}/stream` | **SSE** 实时推送 Agent 事件流 |
| GET | `/api/task/{id}/result` | 获取最终任务结果 |
| GET | `/api/history` | 历史任务列表 |
| GET | `/api/history/{id}` | 历史任务详情 + 完整事件（用于回溯） |

## Agent 执行闭环

```
IDLE → DATA_CHECK → RISK_ANALYSIS → PLAN_GENERATE → SIMULATION → EVALUATE → REFLECT → FINISH
                                                                       ↑_________|
```

- **T1 销量预测**：加权平均 + 趋势修正，预测未来周期需求
- **T2 库存健康**：周转天数、缺货风险系数、滞销预警
- **T3 物流成本**：`运费 = 基础费 + 单位运距单价 × 距离 × 运量`
- **T4 滞销风险**：过量采购期末积压的损失仿真
- **T5 方案打分**：成本 / 缺货 / 滞销 / 服务水平 多维度加权（绝对基准）

## 大模型接入（可选，已默认开启）

系统支持多供应商 OpenAI 兼容接口。**数值运算始终由确定性工具完成，LLM 只负责规划推理并产出结构化方案**；
未配置或调用失败会自动回退本地启发式规划器，功能完全一致。

### 已验证可用的配置
本项目自带 `backend/.env`（已被 gitignore），默认接入 **智谱 BigModel · GLM-5.2**，已实测可用：
```ini
SC_LLM_API_KEY=你的密钥
SC_LLM_PROVIDER=bigmodel      # bigmodel | siliconflow
SC_LLM_TIMEOUT=45
```
> 注意：同一把密钥在 **SiliconFlow（DeepSeek-V3.2）** 上鉴权会返回 `Token is invalid`，
> 仅在 **BigModel/智谱** 端可用。若要用 DeepSeek-V3.2，请在 `backend/.env` 填入对应的
> SiliconFlow 密钥并把 `SC_LLM_PROVIDER` 改为 `siliconflow` 即可，无需改代码。

### 前端切换
控制台「② Agent 任务约束」面板提供 **大模型规划器** 下拉框，可逐任务选择：
`自动` / `本地启发式（无需 Key）` / `智谱 BigModel · GLM-5.2` / `SiliconFlow · DeepSeek-V3.2`。

### 工程要点（面试加分）
- GLM-5.2 为推理模型，规划调用时**关闭其显式思考（thinking）阶段**以直接产出 JSON，
  避免 reasoning 耗尽 token 预算导致最终方案被截断；模型自述的规划思路（JSON 内 `reasoning` 字段）
  仍实时推送到前端"模型推理"面板，演示观感不变。
- 解析策略：剥离 ```json 代码块、提取首尾花括号，解析失败即回退启发式，保证系统健壮。

## 数据库

默认使用 SQLite（`backend/data/sc_agent.db`，零部署）。如需 MySQL，设置
`SC_USE_MYSQL=1` 与 `SC_MYSQL_DSN`（默认 `mysql+pymysql://root:root@127.0.0.1:3306/sc_agent`）。
