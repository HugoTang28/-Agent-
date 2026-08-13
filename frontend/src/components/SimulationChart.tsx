import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { Card, Empty, Tag } from "antd";
import { useTaskStore } from "../store/useTaskStore";

const PALETTE = ["#2f54eb", "#fa541c", "#52c41a", "#722ed1"];

export default function SimulationChart() {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const plans = useTaskStore((s) => s.plans);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: "canvas" });
    chartRef.current = chart;

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 0 && height > 0) {
          chart.resize();
        }
      }
    });
    ro.observe(ref.current);

    return () => {
      ro.disconnect();
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    if (plans.length === 0) {
      chart.clear();
      return;
    }
    const days = Math.max(...plans.map((p) => p.projected_total.length));
    const x = Array.from({ length: days }, (_, i) => `D${i + 1}`);
    const series = plans.map((p, i) => ({
      name: `${p.plan_id}·${p.name}`,
      type: "line",
      smooth: true,
      showSymbol: false,
      data: p.projected_total,
      lineStyle: { width: 2, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] },
    }));
    chart.setOption(
      {
        tooltip: { trigger: "axis" },
        legend: { top: 0 },
        grid: { left: 50, right: 16, top: 36, bottom: 30 },
        xAxis: { type: "category", data: x, name: "天数" },
        yAxis: { type: "value", name: "总库存" },
        series,
      },
      true,
    );
    requestAnimationFrame(() => chart.resize());
  }, [plans]);

  return (
    <Card
      size="small"
      title="⑤ 未来库存仿真趋势（30 天）"
      extra={<Tag color="blue">单位：件</Tag>}
      style={{ height: "100%", display: "flex", flexDirection: "column" }}
      styles={{ body: { flex: 1, padding: 0, overflow: "hidden", position: "relative" } }}
    >
      <div ref={ref} style={{ height: "100%", width: "100%" }} />
      {plans.length === 0 && (
        <Empty
          description="生成方案后展示库存走势"
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            transform: "translate(-50%, -50%)",
          }}
        />
      )}
    </Card>
  );
}
