import { create } from "zustand";
import type { AgentEvent, TaskRequest, TaskResult, PlanResult } from "../types";

interface TaskState {
  taskId: string | null;
  status: "idle" | "running" | "done" | "error";
  currentState: string | null;
  completedStates: string[];
  logs: AgentEvent[];
  plans: PlanResult[];
  recommended: string | null;
  result: TaskResult | null;
  es: EventSource | null;

  start: (req: TaskRequest) => void;
  begin: (taskId: string) => void;
  setEs: (es: EventSource | null) => void;
  reset: () => void;
  ingest: (ev: AgentEvent) => void;
  setResult: (r: TaskResult) => void;
  stop: () => void;
}

export const useTaskStore = create<TaskState>((set, get) => ({
  taskId: null,
  status: "idle",
  currentState: null,
  completedStates: [],
  logs: [],
  plans: [],
  recommended: null,
  result: null,
  es: null,

  start: (req: TaskRequest) => {
    get().stop();
    set({
      taskId: null, status: "running", currentState: null,
      completedStates: [], logs: [], plans: [], recommended: null, result: null,
    });
    (window as any).__pendingReq = req;
  },

  begin: (taskId: string) =>
    set({
      taskId, status: "running", currentState: null,
      completedStates: [], logs: [], plans: [], recommended: null, result: null,
    }),

  setEs: (es: EventSource | null) => set({ es }),

  ingest: (ev: AgentEvent) => {
    set((s) => {
      const logs = [...s.logs, ev].slice(-500);
      if (ev.type === "state_change" && ev.state) {
        const completed = s.currentState ? [...s.completedStates, s.currentState] : s.completedStates;
        return { logs, currentState: ev.state, completedStates: Array.from(new Set(completed)) };
      }
      if (ev.type === "plan" && ev.data?.plans) {
        const dedupe = ev.data.plans as PlanResult[];
        const recommended = ev.data.recommended ?? s.recommended;
        return { logs, plans: dedupe, recommended };
      }
      if (ev.type === "result" && ev.data) {
        const r = ev.data as TaskResult;
        return { logs, status: "done", result: r, plans: r.plans, recommended: r.recommended_plan_id };
      }
      if (ev.type === "error") {
        return { logs, status: "error" };
      }
      return { logs };
    });
  },

  setResult: (r: TaskResult) => set({ result: r, status: "done", plans: r.plans, recommended: r.recommended_plan_id }),
  stop: () => {
    const es = get().es;
    if (es) es.close();
    set({ es: null });
  },
  reset: () => {
    get().stop();
    set({
      taskId: null, status: "idle", currentState: null, completedStates: [],
      logs: [], plans: [], recommended: null, result: null,
    });
  },
}));
