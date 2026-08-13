import { useCallback, useEffect, useState } from "react";
import {
  Layout, Typography, Button, Space, Drawer, message, ConfigProvider, Tabs,
  Tag, Spin,
} from "antd";
import { RobotOutlined, ExperimentOutlined, ReloadOutlined, HistoryOutlined, ThunderboltOutlined } from "@ant-design/icons";
import { useTaskStore } from "./store/useTaskStore";
import { startTask, subscribeStream, getDemo } from "./api/client";
import type { TaskRequest } from "./types";
import DataImport from "./components/DataImport";
import TaskConfig from "./components/TaskConfig";
import AgentFlow from "./components/AgentFlow";
import LogStream from "./components/LogStream";
import PlanCompare from "./components/PlanCompare";
import SimulationChart from "./components/SimulationChart";
import ReportView from "./components/ReportView";
import HistoryDrawer from "./components/History";

const { Header, Sider, Content } = Layout;

const defaultReq = (): TaskRequest => ({
  constraints: {
    replenish_cycle_days: 30, safety_stock_coef: 1.0,
    max_budget: 2_000_000, target_service_level: 0.95, holding_rate: 0.01,
  },
  inventory: [], sales: [], logistics: [], demo: false, llm_provider: "auto",
});

export default function App() {
  const [req, setReq] = useState<TaskRequest>(defaultReq());
  const [histOpen, setHistOpen] = useState(false);
  const [loadingDemo, setLoadingDemo] = useState(false);

  const status = useTaskStore((s) => s.status);
  const taskId = useTaskStore((s) => s.taskId);
  const begin = useTaskStore((s) => s.begin);
  const ingest = useTaskStore((s) => s.ingest);
  const stop = useTaskStore((s) => s.stop);
  const setEs = useTaskStore((s) => s.setEs);
  const reset = useTaskStore((s) => s.reset);

  // 挂载即拉取演示数据，保证可一键启动（面试演示零摩擦）
  useEffect(() => {
    getDemo().then((d) => setReq(d)).catch(() => {});
  }, []);

  const loadDemo = useCallback(async () => {
    setLoadingDemo(true);
    try {
      const d = await getDemo();
      setReq(d);
      message.success("已加载演示数据集（12 个 SKU）");
    } finally {
      setLoadingDemo(false);
    }
  }, []);

  const onStart = useCallback(async () => {
    if (req.inventory.length === 0) {
      message.warning("暂无数据，已自动加载演示数据");
      const d = await getDemo();
      setReq(d);
    }
    const r = await startTask(req.inventory.length ? req : await getDemo());
    begin(r.task_id);
    message.success("调度任务已启动");
    const es = subscribeStream(r.task_id, ingest, () => stop());
    setEs(es);
  }, [req, begin, ingest, stop, setEs]);

  const onReset = useCallback(() => {
    reset();
    message.info("已重置");
  }, [reset]);

  const running = status === "running";

  return (
    <ConfigProvider theme={{ token: { colorPrimary: "#2f54eb" } }}>
      <Layout style={{ height: "100vh" }}>
        <Header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", background: "#001529" }}>
          <Space>
            <RobotOutlined style={{ color: "#2f54eb", fontSize: 22 }} />
            <Typography.Title level={4} style={{ color: "#fff", margin: 0 }}>
              供应链智能调度 Agent 控制台
            </Typography.Title>
            <Tag color={running ? "processing" : "default"}>
              {running ? `运行中 · ${taskId}` : status === "done" ? "已完成" : status === "error" ? "异常" : "空闲"}
            </Tag>
          </Space>
          <Space>
            <Button icon={<ExperimentOutlined />} onClick={loadDemo} loading={loadingDemo}>加载演示数据</Button>
            <Button type="primary" icon={<ThunderboltOutlined />} onClick={onStart} disabled={running}>
              启动调度
            </Button>
            <Button icon={<ReloadOutlined />} onClick={onReset}>重置</Button>
            <Button icon={<HistoryOutlined />} onClick={() => setHistOpen(true)}>历史任务</Button>
          </Space>
        </Header>

        <Layout style={{ overflow: "hidden" }}>
          <Sider width={440} theme="light" style={{ borderRight: "1px solid #f0f0f0", overflow: "auto", flexShrink: 0 }}>
            <DataImport req={req} setReq={setReq} onLoadDemo={loadDemo} />
            <TaskConfig req={req} setReq={setReq} />
          </Sider>

          <Content style={{ display: "flex", flexDirection: "column", flex: 1, minWidth: 0, padding: 12, gap: 12, overflow: "hidden" }}>
            <div style={{ height: "42%", minHeight: 0, overflow: "hidden" }}>
              <AgentFlow />
            </div>
            <div style={{ flex: 1, minHeight: 0, overflow: "hidden" }}>
              <LogStream />
            </div>
          </Content>

          <Sider width={520} theme="light" style={{ borderLeft: "1px solid #f0f0f0", padding: 12, display: "flex", flexDirection: "column", flexShrink: 0 }}>
            <Tabs
              className="full-height-tabs"
              style={{ flex: 1, minHeight: 0 }}
              items={[
                { key: "compare", label: "多方案对比", children: <PlanCompare /> },
                { key: "sim", label: "仿真图表", children: <SimulationChart /> },
                { key: "report", label: "决策报告", children: <ReportView /> },
              ]}
            />
          </Sider>
        </Layout>
      </Layout>

      <Drawer title="历史调度任务" width={820} open={histOpen} onClose={() => setHistOpen(false)}>
        <HistoryDrawer onClose={() => setHistOpen(false)} />
      </Drawer>
    </ConfigProvider>
  );
}
