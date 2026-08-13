import { useEffect, useRef } from "react";
import { Graph } from "@antv/x6";
import { Card, Tag, Space } from "antd";
import { useTaskStore } from "../store/useTaskStore";

const NODES: { id: string; label: string; row: number; col: number }[] = [
  { id: "IDLE", label: "空闲", row: 0, col: 0 },
  { id: "DATA_CHECK", label: "数据校验", row: 0, col: 1 },
  { id: "RISK_ANALYSIS", label: "风险识别", row: 0, col: 2 },
  { id: "PLAN_GENERATE", label: "方案生成", row: 0, col: 3 },
  { id: "SIMULATION", label: "仿真推演", row: 1, col: 0 },
  { id: "EVALUATE", label: "对比评估", row: 1, col: 1 },
  { id: "REFLECT", label: "反思修正", row: 1, col: 2 },
  { id: "FINISH", label: "完成", row: 1, col: 3 },
];

const EDGES: [string, string, boolean][] = [
  ["IDLE", "DATA_CHECK", false],
  ["DATA_CHECK", "RISK_ANALYSIS", false],
  ["RISK_ANALYSIS", "PLAN_GENERATE", false],
  ["PLAN_GENERATE", "SIMULATION", false],
  ["SIMULATION", "EVALUATE", false],
  ["EVALUATE", "REFLECT", false],
  ["REFLECT", "FINISH", false],
  ["REFLECT", "PLAN_GENERATE", true], // 反思回环
];

// 缩小间距，使流程图在较窄的中间区域也能完整显示
const W = 108, H = 42, GAP_X = 116, GAP_Y = 120, OFF_X = 12, OFF_Y = 12;

const COLOR = {
  pending: { fill: "#fafafa", stroke: "#d9d9d9", text: "#8c8c8c" },
  done: { fill: "#f6ffed", stroke: "#52c41a", text: "#389e0d" },
  active: { fill: "#e6f4ff", stroke: "#2f54eb", text: "#1d39c4" },
  reflect: { fill: "#fff7e6", stroke: "#fa8c16", text: "#ad4e00" },
  error: { fill: "#fff1f0", stroke: "#ff4d4f", text: "#cf1322" },
};

export default function AgentFlow() {
  const ref = useRef<HTMLDivElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const graphRef = useRef<Graph | null>(null);
  const { currentState, completedStates, status } = useTaskStore();

  useEffect(() => {
    if (!ref.current || !wrapRef.current) return;
    const wrap = wrapRef.current;
    const graph = new Graph({
      container: ref.current,
      autoResize: false, // 手动控制尺寸，避免内容撑破父容器
      background: { color: "#fafafa" }, grid: true, interacting: false,
      panning: false, mousewheel: false,
    });
    const resize = () => {
      const w = wrap.clientWidth;
      const h = wrap.clientHeight;
      if (w > 0 && h > 0) graph.resize(w, h);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(wrap);
    NODES.forEach((n) => {
      graph.addNode({
        id: n.id,
        x: OFF_X + n.col * GAP_X,
        y: OFF_Y + n.row * GAP_Y,
        width: W, height: H,
        shape: "rect",
        attrs: {
          body: { rx: 6, ry: 6, fill: COLOR.pending.fill, stroke: COLOR.pending.stroke, strokeWidth: 1.5 },
          label: { text: n.label, fill: COLOR.pending.text, fontSize: 13, fontWeight: 600 },
        },
      });
    });
    EDGES.forEach(([s, t, loop]) => {
      graph.addEdge({
        source: s, target: t,
        attrs: {
          line: {
            stroke: loop ? "#fa8c16" : "#bfbfbf",
            strokeWidth: 1.5,
            strokeDasharray: loop ? "4 3" : "",
            targetMarker: { name: "block", size: 6 },
          },
        },
      });
    });
    graphRef.current = graph;
    return () => {
      ro.disconnect();
      graph.dispose();
    };
  }, []);

  useEffect(() => {
    const graph = graphRef.current;
    if (!graph) return;
    NODES.forEach((n) => {
      const cell = graph.getCellById(n.id);
      if (!cell) return;
      let c = COLOR.pending;
      if (status === "error" && n.id === currentState) c = COLOR.error;
      else if (n.id === currentState && n.id === "REFLECT") c = COLOR.reflect;
      else if (n.id === currentState) c = COLOR.active;
      else if (completedStates.includes(n.id)) c = COLOR.done;
      cell.attr("body/fill", c.fill);
      cell.attr("body/stroke", c.stroke);
      cell.attr("label/fill", c.text);
    });
  }, [currentState, completedStates, status]);

  return (
    <Card size="small" title="③ Agent 执行链路" extra={
      <Space size={4}>
        <Tag color="blue">进行中</Tag><Tag color="green">已完成</Tag><Tag color="orange">反思</Tag>
      </Space>
    } style={{ height: "100%", display: "flex", flexDirection: "column" }} styles={{ body: { flex: 1, padding: 0, overflow: "hidden" } }}>
      <div ref={wrapRef} style={{ position: "relative", height: "100%", width: "100%", overflow: "hidden" }}>
        <div ref={ref} style={{ position: "absolute", inset: 0 }} />
      </div>
    </Card>
  );
}
