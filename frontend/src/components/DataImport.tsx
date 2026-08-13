import { Button, Card, Upload, Table, InputNumber, Input, Space, Tag, message, Popconfirm } from "antd";
import { UploadOutlined, PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { useMemo } from "react";
import type { TaskRequest, InventoryRecord } from "../types";

interface Props {
  req: TaskRequest;
  setReq: (r: TaskRequest) => void;
  onLoadDemo: () => void;
}

function parseCSV(text: string): Record<string, string>[] {
  const lines = text.trim().split(/\r?\n/).filter(Boolean);
  if (lines.length < 2) return [];
  const headers = lines[0].split(",").map((h) => h.trim());
  return lines.slice(1).map((l) => {
    const cells = l.split(",");
    const o: Record<string, string> = {};
    headers.forEach((h, i) => (o[h] = (cells[i] ?? "").trim()));
    return o;
  });
}

export default function DataImport({ req, setReq, onLoadDemo }: Props) {
  const inv = req.inventory;

  const updateInv = (next: InventoryRecord[]) => setReq({ ...req, inventory: next });

  const addRow = () => {
    updateInv([...inv, { sku_id: `SKU-${inv.length + 1}`, name: "", current_stock: 0, safety_stock: 0, unit_cost: 1, warehouse: "华东仓" }]);
  };

  const editCell = (idx: number, key: keyof InventoryRecord, val: any) => {
    const next = inv.map((r, i) => (i === idx ? { ...r, [key]: val } : r));
    updateInv(next);
  };

  const delRow = (idx: number) => updateInv(inv.filter((_, i) => i !== idx));

  const importCSV = (kind: "inventory" | "sales" | "logistics") => async (file: File) => {
    const text = await file.text();
    const rows = parseCSV(text);
    if (kind === "inventory") {
      const mapped: InventoryRecord[] = rows.map((r) => ({
        sku_id: r.sku_id, name: r.name ?? "",
        current_stock: Number(r.current_stock) || 0,
        safety_stock: Number(r.safety_stock) || 0,
        unit_cost: Number(r.unit_cost) || 1,
        warehouse: r.warehouse ?? "华东仓",
      }));
      updateInv(mapped);
      message.success(`导入库存 ${mapped.length} 行`);
    } else if (kind === "sales") {
      const sales = rows.map((r) => ({ sku_id: r.sku_id, date: r.date ?? "", qty: Number(r.qty) || 0 }));
      setReq({ ...req, sales: [...req.sales, ...sales] });
      message.success(`导入销量 ${sales.length} 行`);
    } else {
      const logistics = rows.map((r) => ({
        sku_id: r.sku_id,
        distance_km: Number(r.distance_km) || 0,
        lead_time_days: Number(r.lead_time_days) || 3,
        rate_per_unit_km: Number(r.rate_per_unit_km) || 0.02,
        base_fee: Number(r.base_fee) || 20,
      }));
      setReq({ ...req, logistics: [...req.logistics, ...logistics] });
      message.success(`导入物流 ${logistics.length} 行`);
    }
    return false; // 阻止 antd 自动上传
  };

  const columns = useMemo(() => [
    { title: "SKU", dataIndex: "sku_id", width: 80, render: (v: string, _: any, i: number) =>
        <Input value={v} onChange={(e) => editCell(i, "sku_id", e.target.value)} size="small" /> },
    { title: "名称", dataIndex: "name", width: 110, render: (v: string, _: any, i: number) =>
        <Input value={v} onChange={(e) => editCell(i, "name", e.target.value)} size="small" /> },
    { title: "库存", dataIndex: "current_stock", width: 70, render: (v: number, _: any, i: number) =>
        <InputNumber style={{ width: "100%" }} value={v} onChange={(n) => editCell(i, "current_stock", n ?? 0)} size="small" /> },
    { title: "安全", dataIndex: "safety_stock", width: 70, render: (v: number, _: any, i: number) =>
        <InputNumber style={{ width: "100%" }} value={v} onChange={(n) => editCell(i, "safety_stock", n ?? 0)} size="small" /> },
    { title: "成本", dataIndex: "unit_cost", width: 70, render: (v: number, _: any, i: number) =>
        <InputNumber style={{ width: "100%" }} value={v} onChange={(n) => editCell(i, "unit_cost", n ?? 1)} size="small" /> },
    { title: "仓库", dataIndex: "warehouse", width: 80, render: (v: string, _: any, i: number) =>
        <Input value={v} onChange={(e) => editCell(i, "warehouse", e.target.value)} size="small" /> },
    { title: "", width: 40, render: (_: any, _2: any, i: number) =>
        <Button type="text" danger icon={<DeleteOutlined />} onClick={() => delRow(i)} /> },
  ], [inv]);

  return (
    <Card size="small" title="① 数据录入 / 导入" style={{ marginBottom: 12 }}>
      <Space wrap style={{ marginBottom: 8 }}>
        <Button size="small" icon={<UploadOutlined />}>
          <Upload showUploadList={false} beforeUpload={importCSV("inventory")} accept=".csv">导入库存CSV</Upload>
        </Button>
        <Button size="small" icon={<UploadOutlined />}>
          <Upload showUploadList={false} beforeUpload={importCSV("sales")} accept=".csv">导入销量CSV</Upload>
        </Button>
        <Button size="small" icon={<UploadOutlined />}>
          <Upload showUploadList={false} beforeUpload={importCSV("logistics")} accept=".csv">导入物流CSV</Upload>
        </Button>
        <Button size="small" icon={<PlusOutlined />} onClick={addRow}>手动添加</Button>
        <Button size="small" onClick={onLoadDemo}>演示数据</Button>
      </Space>
      <div style={{ maxHeight: 240, overflow: "auto" }}>
        <Table rowKey={(_, i) => String(i)} size="small" pagination={false}
          scroll={{ x: "max-content" }}
          columns={columns} dataSource={inv} />
      </div>
      <div style={{ marginTop: 6 }}>
        <Tag color="blue">SKU {inv.length}</Tag>
        <Tag color="green">销量 {req.sales.length}</Tag>
        <Tag color="purple">物流 {req.logistics.length}</Tag>
      </div>
    </Card>
  );
}
