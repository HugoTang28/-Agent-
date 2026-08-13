import { useEffect, useState } from "react";
import { Card, InputNumber, Slider, Space, Typography, Select, Tag, Alert } from "antd";
import type { TaskRequest } from "../types";
import { getHealth } from "../api/client";

interface Props {
  req: TaskRequest;
  setReq: (r: TaskRequest) => void;
}

interface ProviderMeta { id: string; label: string; }

export default function TaskConfig({ req, setReq }: Props) {
  const c = req.constraints;
  const set = (patch: Partial<TaskRequest["constraints"]>) =>
    setReq({ ...req, constraints: { ...c, ...patch } });

  const [providers, setProviders] = useState<ProviderMeta[]>([]);
  const [llmEnabled, setLlmEnabled] = useState(false);

  useEffect(() => {
    getHealth().then((h: any) => {
      setProviders(h.providers || []);
      setLlmEnabled(!!h.llm_enabled);
    }).catch(() => {});
  }, []);

  const setProvider2 = (v: string) => setReq({ ...req, llm_provider: v });

  return (
    <Card size="small" title="② Agent 任务约束">
      <Space direction="vertical" style={{ width: "100%" }} size="small">
        <div>
          <Typography.Text strong>大模型规划器</Typography.Text>
          <Select
            style={{ width: "100%", marginTop: 4 }}
            value={req.llm_provider}
            onChange={setProvider2}
            options={providers.map((p) => ({ value: p.id, label: p.label }))}
          />
          {req.llm_provider === "local" ? (
            <Alert type="info" showIcon style={{ marginTop: 6 }} message="使用本地启发式规划器，无需任何 API Key。" />
          ) : llmEnabled ? (
            <Tag color="success" style={{ marginTop: 6 }}>✓ 服务端已配置大模型密钥，将真实调用 LLM</Tag>
          ) : (
            <Alert type="warning" showIcon style={{ marginTop: 6 }}
              message="服务端未配置 API Key，非 local 选项将自动回退到本地启发式。" />
          )}
        </div>
        <div>
          <Typography.Text>补货周期（天）：{c.replenish_cycle_days}</Typography.Text>
          <Slider min={7} max={90} value={c.replenish_cycle_days}
            onChange={(v) => set({ replenish_cycle_days: v })} />
        </div>
        <div>
          <Typography.Text>安全库存系数：{c.safety_stock_coef.toFixed(2)}</Typography.Text>
          <Slider min={0.5} max={2} step={0.05} value={c.safety_stock_coef}
            onChange={(v) => set({ safety_stock_coef: v })} />
        </div>
        <div>
          <Typography.Text>目标服务水平：{(c.target_service_level * 100).toFixed(0)}%</Typography.Text>
          <Slider min={0.8} max={1} step={0.01} value={c.target_service_level}
            onChange={(v) => set({ target_service_level: v })} />
        </div>
        <Space>
          <Typography.Text>最大采购预算(¥)：</Typography.Text>
          <InputNumber style={{ width: 160 }} min={0} step={10000}
            value={c.max_budget} onChange={(v) => set({ max_budget: v ?? 0 })} />
        </Space>
        <Space>
          <Typography.Text>月仓储持有率：</Typography.Text>
          <InputNumber style={{ width: 120 }} min={0} step={0.005}
            value={c.holding_rate} onChange={(v) => set({ holding_rate: v ?? 0.01 })} />
        </Space>
      </Space>
    </Card>
  );
}
