import { Card, Button, Space, Empty, message } from "antd";
import { DownloadOutlined, FilePdfOutlined } from "@ant-design/icons";
import Editor from "@monaco-editor/react";
import { useTaskStore } from "../store/useTaskStore";

export default function ReportView() {
  const result = useTaskStore((s) => s.result);
  const md = result?.report_markdown ?? "";

  const exportMd = () => {
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `调度报告_${result?.task_id ?? "task"}.md`;
    a.click();
    URL.revokeObjectURL(url);
    message.success("已导出 Markdown");
  };

  const exportPdf = () => {
    // 利用浏览器打印（另存为 PDF）
    const w = window.open("", "_blank");
    if (!w) { message.warning("请允许弹出窗口以导出 PDF"); return; }
    w.document.write(`<pre style="font-family:monospace;padding:24px;white-space:pre-wrap;">${md.replace(/</g, "&lt;")}</pre>`);
    w.document.close();
    w.print();
  };

  return (
    <Card
      size="small"
      title="⑥ 决策报告（Monaco）"
      extra={
        <Space>
          <Button size="small" icon={<DownloadOutlined />} onClick={exportMd} disabled={!md}>导出MD</Button>
          <Button size="small" icon={<FilePdfOutlined />} onClick={exportPdf} disabled={!md}>导出PDF</Button>
        </Space>
      }
      style={{ height: "100%", display: "flex", flexDirection: "column" }}
      styles={{ body: { flex: 1, padding: 0, overflow: "hidden" } }}
    >
      {!md ? (
        <Empty description="调度完成后生成结构化决策报告" style={{ marginTop: 60 }} />
      ) : (
        <Editor
          height="100%"
          defaultLanguage="markdown"
          theme="light"
          value={md}
          options={{ readOnly: true, minimap: { enabled: false }, fontSize: 13, wordWrap: "on" }}
        />
      )}
    </Card>
  );
}
