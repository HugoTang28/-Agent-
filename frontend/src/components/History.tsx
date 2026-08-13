import { useEffect, useState } from "react";
import { Table, Button, Tag, Space, Typography, message } from "antd";
import { useTaskStore } from "../store/useTaskStore";
import { getHistory, getHistoryDetail } from "../api/client";
import type { HistoryItem } from "../types";

interface Props {
  onClose: () => void;
}

export default function History({ onClose }: Props) {
  const [list, setList] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const { begin, ingest, stop } = useTaskStore();

  const load = async () => {
    setLoading(true);
    try {
      setList(await getHistory());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const replay = async (taskId: string) => {
    const d = await getHistoryDetail(taskId);
    if (d.detail) { message.error("任务不存在"); return; }
    stop();
    begin(d.task_id);
    (d.events as any[]).forEach((ev) => ingest(ev));
    message.success("已回溯该任务的 Agent 推演过程");
    onClose();
  };

  const columns = [
    { title: "任务编号", dataIndex: "task_id", width: 150 },
    { title: "时间", dataIndex: "created_at", width: 150 },
    { title: "状态", dataIndex: "status", width: 70, render: (s: string) =>
        <Tag color={s === "done" ? "green" : s === "error" ? "red" : "default"}>{s}</Tag> },
    { title: "推荐方案", dataIndex: "recommended", width: 70, render: (r: string) => r || "-" },
    { title: "摘要", dataIndex: "summary", ellipsis: true },
    { title: "操作", width: 80, render: (_: any, r: HistoryItem) =>
        <Button size="small" type="link" onClick={() => replay(r.task_id)}>回溯</Button> },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 8 }}>
        <Button size="small" onClick={load} loading={loading}>刷新</Button>
        <Typography.Text type="secondary">共 {list.length} 条历史调度</Typography.Text>
      </Space>
      <Table rowKey="task_id" size="small" pagination={{ pageSize: 8 }} columns={columns} dataSource={list} />
    </div>
  );
}
