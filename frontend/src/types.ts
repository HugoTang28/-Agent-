// 与后端模型对应的前端类型
export interface Constraints {
  replenish_cycle_days: number;
  safety_stock_coef: number;
  max_budget: number;
  target_service_level: number;
  holding_rate: number;
}

export interface InventoryRecord {
  sku_id: string;
  name: string;
  current_stock: number;
  safety_stock: number;
  unit_cost: number;
  warehouse: string;
}

export interface SalesPoint {
  sku_id: string;
  date: string;
  qty: number;
}

export interface LogisticsRecord {
  sku_id: string;
  distance_km: number;
  lead_time_days: number;
  rate_per_unit_km: number;
  base_fee: number;
}

export interface TaskRequest {
  constraints: Constraints;
  inventory: InventoryRecord[];
  sales: SalesPoint[];
  logistics: LogisticsRecord[];
  demo: boolean;
  llm_provider: string; // auto | local | bigmodel | siliconflow
}

export interface PlanMetrics {
  total_replenish: number;
  total_cost: number;
  warehouse_cost: number;
  logistics_cost: number;
  stockout_rate: number;
  overstock_cost: number;
  service_level: number;
  score: number;
}

export interface PlanResult {
  plan_id: string;
  name: string;
  objective: string;
  strategy: string;
  per_sku_replenish: Record<string, number>;
  metrics: PlanMetrics;
  rationale: string;
  within_budget: boolean;
  projected_inventory: Record<string, number[]>;
  projected_total: number[];
}

export interface AgentEvent {
  type: "state_change" | "tool_call" | "log" | "plan" | "result" | "error" | "llm_think";
  state?: string;
  message: string;
  ts: number;
  data?: any;
}

export interface TaskResult {
  task_id: string;
  status: "running" | "done" | "error";
  recommended_plan_id?: string;
  plans: PlanResult[];
  report_markdown: string;
  risks: { level: string; sku: string; msg: string }[];
  summary: string;
}

export interface HistoryItem {
  task_id: string;
  created_at: string;
  status: string;
  input_summary: string;
  recommended: string;
  summary: string;
}
