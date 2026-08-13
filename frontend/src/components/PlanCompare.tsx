import { useMemo, useState } from "react";
import { Card, Row, Col, Statistic, Tag, Empty, Switch, Typography, Table, Space } from "antd";
import { useTaskStore } from "../store/useTaskStore";
import type { PlanResult } from "../types";

export default function PlanCompare() {
  const plans = useTaskStore((s) => s.plans);
  const recommended = useTaskStore((s) => s.recommended);
  const [sortByScore, setSortByScore] = useState(true);
  const [onlyBudget, setOnlyBudget] = useState(false);

  const shown = useMemo(() => {
    let list = [...plans];
    if (onlyBudget) list = list.filter((p) => p.within_budget);
    if (sortByScore) list.sort((a, b) => b.metrics.score - a.metrics.score);
    return list;
  }, [plans, sortByScore, onlyBudget]);

  if (plans.length === 0) return <Empty description="方案生成后将在此对比" />;

  return (
    <div>
      <Space style={{ marginBottom: 8 }}>
        <Typography.Text>按评分排序</Typography.Text>
        <Switch checked={sortByScore} onChange={setSortByScore} />
        <Typography.Text>仅看预算内</Typography.Text>
        <Switch checked={onlyBudget} onChange={setOnlyBudget} />
      </Space>
      <Row gutter={12}>
        {shown.map((p: PlanResult) => {
          const rec = p.plan_id === recommended;
          const m = p.metrics;
          return (
            <Col span={24} key={p.plan_id} style={{ marginBottom: 12 }}>
              <Card
                size="small"
                title={
                  <Space>
                    <Tag color={rec ? "gold" : "default"}>{p.plan_id}</Tag>
                    <span>{p.name}</span>
                    {rec && <Tag color="green">推荐</Tag>}
                  </Space>
                }
                style={{ borderColor: rec ? "#faad14" : undefined, boxShadow: rec ? "0 0 0 2px #fff7e6" : undefined }}
                extra={<Tag color="blue">{p.strategy}</Tag>}
              >
                <Row gutter={8}>
                  <Col span={8}><Statistic title="综合评分" value={m.score} valueStyle={{ color: rec ? "#fa8c16" : "#000" }} /></Col>
                  <Col span={8}><Statistic title="综合成本(¥)" value={m.total_cost} precision={0} /></Col>
                  <Col span={8}><Statistic title="补货量" value={m.total_replenish} precision={0} /></Col>
                  <Col span={8}><Statistic title="缺货率" value={m.stockout_rate * 100} precision={1} suffix="%" valueStyle={{ color: m.stockout_rate > 0.1 ? "#cf1322" : "#389e0d" }} /></Col>
                  <Col span={8}><Statistic title="服务水平" value={m.service_level * 100} precision={1} suffix="%" /></Col>
                  <Col span={8}><Statistic title="滞销成本(¥)" value={m.overstock_cost} precision={0} /></Col>
                </Row>
                <div style={{ marginTop: 6 }}>
                  <Space size={4}>
                    <Tag color={p.within_budget ? "green" : "red"}>{p.within_budget ? "预算内" : "超预算"}</Tag>
                    <span style={{ color: "#8c8c8c", fontSize: 12 }}>仓储 ¥{m.warehouse_cost.toFixed(0)} · 物流 ¥{m.logistics_cost.toFixed(0)}</span>
                  </Space>
                </div>
                <Details plan={p} />
              </Card>
            </Col>
          );
        })}
      </Row>
    </div>
  );
}

function Details({ plan }: { plan: PlanResult }) {
  const [open, setOpen] = useState(false);
  const top = useMemo(
    () => Object.entries(plan.per_sku_replenish).sort((a, b) => b[1] - a[1]).slice(0, 8),
    [plan],
  );
  return (
    <div style={{ marginTop: 6 }}>
      <Typography.Link onClick={() => setOpen(!open)}>{open ? "收起明细" : "展开 Top 补货明细"}</Typography.Link>
      {open && (
        <Table
          size="small" pagination={false} style={{ marginTop: 6 }}
          columns={[
            { title: "SKU", dataIndex: "sku" },
            { title: "建议补货量", dataIndex: "qty", render: (v: number) => v.toFixed(1) },
          ]}
          dataSource={top.map(([sku, qty]) => ({ sku, qty }))}
        />
      )}
    </div>
  );
}
