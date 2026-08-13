import type { TaskRequest, TaskResult, AgentEvent, HistoryItem } from "../types";

const BASE = "/api"; // 经 vite 代理 / 生产同源

export async function startTask(req: TaskRequest): Promise<{ task_id: string }> {
  const r = await fetch(`${BASE}/task/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  return r.json();
}

export async function getResult(taskId: string): Promise<TaskResult> {
  const r = await fetch(`${BASE}/task/${taskId}/result`);
  return r.json();
}

export async function getDemo(): Promise<TaskRequest> {
  const r = await fetch(`${BASE}/demo`);
  return r.json();
}

export async function validateData(req: TaskRequest) {
  const r = await fetch(`${BASE}/data/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  return r.json();
}

export async function getHistory(): Promise<HistoryItem[]> {
  const r = await fetch(`${BASE}/history`);
  return r.json();
}

export async function getHealth() {
  const r = await fetch(`${BASE}/health`);
  return r.json();
}

export async function getHistoryDetail(taskId: string) {
  const r = await fetch(`${BASE}/history/${taskId}`);
  return r.json();
}

/** 订阅 SSE 实时事件流 */
export function subscribeStream(
  taskId: string,
  onEvent: (ev: AgentEvent) => void,
  onDone?: () => void,
): EventSource {
  const es = new EventSource(`${BASE}/task/${taskId}/stream`);
  es.addEventListener("agent", (e: MessageEvent) => {
    try {
      const ev: AgentEvent = JSON.parse(e.data);
      onEvent(ev);
      if (ev.type === "result" || ev.type === "error") onDone?.();
    } catch {
      /* ignore */
    }
  });
  es.onerror = () => {
    // SSE 断开后由调用方决定是否关闭
  };
  return es;
}
