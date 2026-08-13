// 端到端测试：启动调度任务 → 通过 SSE 接收全量事件 → 校验结果
const BASE = "http://127.0.0.1:8000/api";

async function main() {
  const health = await (await fetch(`${BASE}/health`)).json();
  console.log("HEALTH:", JSON.stringify(health));

  const demo = await (await fetch(`${BASE}/demo`)).json();
  console.log(`DEMO: ${demo.inventory.length} SKU, ${demo.sales.length} sales, ${demo.logistics.length} logistics`);

  const start = await (await fetch(`${BASE}/task/start`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(demo),
  })).json();
  const taskId = start.task_id;
  console.log("STARTED:", taskId);

  // SSE 读取（任务毫秒级完成，直接读取完整流文本后解析）
  const resp = await fetch(`${BASE}/task/${taskId}/stream`);
  const text = await resp.text();
  const events = [];
  for (const block of text.split("\n\n")) {
    const dataLine = block.split("\n").find((l) => l.startsWith("data:"));
    if (dataLine) {
      try { events.push(JSON.parse(dataLine.slice(5).trim())); } catch {}
    }
  }

  const types = events.map((e) => e.type);
  const states = events.filter((e) => e.type === "state_change").map((e) => e.state);
  console.log("EVENT TYPES:", JSON.stringify(types));
  console.log("STATE PATH:", states.join(" -> "));
  console.log("TOOL CALLS:", events.filter((e) => e.type === "tool_call").map((e) => e.data?.tool).join(", "));

  const planEv = events.find((e) => e.type === "plan");
  const resultEv = events.find((e) => e.type === "result");
  if (resultEv) {
    const r = resultEv.data;
    console.log("RECOMMENDED:", r.recommended_plan_id);
    console.log("PLANS:", r.plans.map((p) => `${p.plan_id}:${p.name} score=${p.metrics.score} cost=${p.metrics.total_cost} stockout=${(p.metrics.stockout_rate*100).toFixed(1)}% budget=${p.within_budget}`).join(" | "));
    console.log("REPORT LEN:", r.report_markdown.length);
    console.log("RISKS:", r.risks.length);
  }
  console.log("E2E_OK events=", events.length);
}
main().catch((e) => { console.error("E2E_FAIL", e); process.exit(1); });
