import { useEffect, useRef } from "react";
import { Card, Empty, Tag } from "antd";
import { BulbOutlined } from "@ant-design/icons";
import { useTaskStore } from "../store/useTaskStore";
import type { AgentEvent } from "../types";

const COLOR: Record<string, string> = {
  state_change: "#2f54eb",
  tool_call: "#722ed1",
  log: "#595959",
  plan: "#13c2c2",
  result: "#52c41a",
  error: "#ff4d4f",
};

function fmt(ts: number) {
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString("zh-CN", { hour12: false });
}

export default function LogStream() {
  const logs = useTaskStore((s) => s.logs);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [logs]);

  // 将连续的 llm_think 片段合并为一个"模型推理"流式块
  const blocks: { type: string; items: AgentEvent[] }[] = [];
  for (const e of logs) {
    const last = blocks[blocks.length - 1];
    if (e.type === "llm_think" && last && last.type === "llm_think") {
      last.items.push(e);
    } else {
      blocks.push({ type: e.type, items: [e] });
    }
  }

  return (
    <Card size="small" title="④ 实时消息流（SSE）" style={{ height: "100%", display: "flex", flexDirection: "column" }} styles={{ body: { flex: 1, overflow: "auto", padding: 8 } }}>
      {logs.length === 0 ? (
        <Empty description="启动调度后，Agent 的每一步思考将在此流式呈现" />
      ) : (
        <div style={{ fontFamily: "monospace", fontSize: 12.5, lineHeight: 1.7 }}>
          {blocks.map((b, i) => {
            if (b.type === "llm_think") {
              const text = b.items.map((x) => x.message).join("");
              const lastTs = b.items[b.items.length - 1].ts;
              return (
                <div key={i} style={{ margin: "6px 0", padding: "6px 8px", background: "#f6f8ff", borderLeft: "3px solid #2f54eb", borderRadius: 4 }}>
                  <Tag icon={<BulbOutlined />} color="blue" style={{ marginRight: 6 }}>模型推理</Tag>
                  <span style={{ color: "#bfbfbf" }}>{fmt(lastTs)} </span>
                  <span style={{ color: "#1d39c4", whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{text}</span>
                  <span className="llm-cursor" style={{ display: "inline-block", width: 6, height: 14, background: "#2f54eb", marginLeft: 2, verticalAlign: "text-bottom", animation: "llmBlink 1s steps(2) infinite" }} />
                </div>
              );
            }
            const e = b.items[0];
            return (
              <div key={i}>
                <span style={{ color: "#bfbfbf" }}>{fmt(e.ts)} </span>
                <span style={{ color: COLOR[e.type] || "#000", fontWeight: 600 }}>
                  [{e.type.toUpperCase()}]
                </span>{" "}
                <span style={{ color: "#262626" }}>{e.message}</span>
              </div>
            );
          })}
          <div ref={endRef} />
        </div>
      )}
      <style>{`@keyframes llmBlink{0%{opacity:1}50%{opacity:0}100%{opacity:1}}`}</style>
    </Card>
  );
}
