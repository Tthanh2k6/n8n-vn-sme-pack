#!/usr/bin/env python3
"""Offline, heuristic audit of n8n exports. Python standard library only."""
import argparse
import json
import re
import sys
from pathlib import Path


SECRET = re.compile(r"sk-[\w-]{20,}|xox[baprs]-[\w-]{15,}|AIza[\w-]{30,}|Bearer\s+[\w.~-]{20,}|EAA[\w]{20,}|\d{8,12}:AA[\w-]{30,}")
MODEL = re.compile(r"(?<![\w-])gpt-(?:4o|4\.1)(?:-mini)?(?:-\d{4}-\d{2}-\d{2})?(?![\w-])")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def related(start, graph):
    """Cycle-safe transitive graph walk."""
    seen, pending = {start}, list(graph.get(start, ()))
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph.get(name, ()))
    return seen - {start}


def audit_workflow(workflow):
    findings = []
    nodes = workflow.get("nodes", [])
    by_name = {n.get("name", "?"): n for n in nodes}
    connections = workflow.get("connections", {})
    forward, backward = {}, {}
    for source, groups in connections.items():
        for branch in groups.get("main", []):
            for edge in branch:
                target = edge["node"]
                forward.setdefault(source, set()).add(target)
                backward.setdefault(target, set()).add(source)

    def add(rule, severity, node, message, fix):
        findings.append(dict(id=rule, severity=severity, node=node, message=message, fix=fix))

    settings = workflow.get("settings", {})
    error_workflow = settings.get("errorWorkflow")
    # Export placeholders count as configured, but blank values do not.
    has_error_workflow = isinstance(error_workflow, str) and bool(error_workflow.strip())
    if not has_error_workflow and not any(n.get("type", "").endswith(".errorTrigger") for n in nodes):
        add("ERROR_HANDLER", "high", "(workflow)", "Chưa có workflow xử lý lỗi hoặc Error Trigger.", "Gắn errorWorkflow và thử gửi cảnh báo khi chạy lỗi.")
    if workflow.get("active") is False:
        add("INACTIVE", "med", "(workflow)", "Workflow đang tắt.", "Kiểm tra lịch chạy rồi kích hoạt nếu cần vận hành.")

    for node in nodes:
        name, kind = node.get("name", "?"), node.get("type", "").split(".")[-1]
        params = node.get("parameters", {})
        text = "\n".join(strings(params))
        ancestors = [by_name[n] for n in related(name, backward) if n in by_name]
        descendants = [by_name[n] for n in related(name, forward) if n in by_name]
        if kind == "webhook" and params.get("responseMode", "onReceived") == "onReceived":
            # Meta/Zalo need fast ACKs. A reachable dedup step plus an error
            # workflow makes that design intentional; verification alone does not.
            dedup = any(not n.get("disabled") and re.search(r"dedup|idempot|chong trung|chống trùng", n.get("name", "") + " " + " ".join(strings(n.get("parameters", {}))), re.I) for n in descendants)
            if not (dedup and has_error_workflow):
                add("EARLY_ACK", "high", name, "Webhook trả 200 trước xử lý, thiếu dedup downstream hoặc errorWorkflow.", "Giữ phản hồi nhanh cho Meta/Zalo; thêm bước idempotency/dedup sau webhook và gắn errorWorkflow để cảnh báo lỗi.")
        if kind in ("if", "switch"):
            outputs = connections.get(name, {}).get("main", [])
            if kind == "if":
                expected = 2
            elif params.get("mode") == "expression":
                expected = params.get("numberOutputs", 4)
                expected = expected if isinstance(expected, int) else len(outputs) + 1
            else:
                rules = params.get("rules", {})
                expected = len(rules.get("values", rules.get("rules", [])))
                expected += params.get("options", {}).get("fallbackOutput") == "extra"
            if len(outputs) < expected or any(not branch for branch in outputs):
                add("SILENT_BRANCH", "med", name, "Có nhánh IF/Switch không nối bước tiếp theo, dễ bỏ qua dữ liệu mà vẫn báo thành công.", "Nối các nhánh vào xử lý, ghi lý do bỏ qua hoặc cảnh báo.")
        if kind == "httpRequest":
            tries, wait = node.get("maxTries", 3), node.get("waitBetweenTries", 1000)
            if not node.get("retryOnFail", False) or not isinstance(tries, (int, float)) or tries <= 1 or not isinstance(wait, (int, float)) or wait < 5000:
                add("HTTP_RETRY", "med", name, "Retry HTTP chưa bật hoặc số lần/khoảng chờ chưa đủ (trên 1 lần, ít nhất 5000 ms).", "Bật retryOnFail, maxTries=3, waitBetweenTries=5000; dùng khóa idempotency cho thao tác ghi.")
        if kind == "googleSheets" and params.get("operation") in ("append", "update", "appendOrUpdate"):
            lookup = any((n.get("type", "").endswith(".googleSheets") and n.get("parameters", {}).get("operation", "read") in ("read", "lookup")) or re.search(r"dedup|idempot|chong trung|chống trùng", n.get("name", "") + " " + " ".join(strings(n.get("parameters", {}))), re.I) for n in ancestors)
            if not lookup:
                add("SHEETS_DEDUP", "high", name, "Chưa thấy lookup/dedup trước khi ghi Sheets; có nguy cơ trùng hoặc ghi đè đồng thời.", "Tra khóa duy nhất trước khi ghi và tuần tự hóa tác vụ ghi; upsert không bảo đảm chống race.")
        if SECRET.search(text):
            add("SECRET", "high", name, "Tham số có chuỗi giống khóa API/token viết cứng (đã ẩn giá trị).", "Chuyển sang credential, xoay khóa đã lộ và kiểm tra lịch sử git/log.")
        if (kind == "httpRequest" or re.search(r"openai|llm|lmChat|agent|chain", node.get("type", ""), re.I)) and MODEL.search(text):
            add("DEPRECATED_MODEL", "high", name, "Tham chiếu GPT-4o/GPT-4.1 thuộc danh sách ngừng API ngày 14/01/2027.", "Đối chiếu https://developers.openai.com/api/docs/deprecations và thử model thay thế trước khi đổi.")
        if kind in ("scheduleTrigger", "cron") and not settings.get("timezone"):
            add("TIMEZONE", "med", name, "Lịch chạy chưa có timezone tường minh trong settings.", "Đặt settings.timezone, ví dụ Asia/Ho_Chi_Minh.")
        if kind in ("code", "function", "functionItem", "splitInBatches", "loopOverItems"):
            # Plain field normalization/map is finite input processing, not
            # evidence of an unbounded loop. Explicit loops remain reviewable.
            loops = kind in ("splitInBatches", "loopOverItems") or re.search(r"\b(?:while|for)\s*(?:await\s*)?\(|\bdo\s*\{|^\s*(?:while|for)\s+.+:", text, re.M)
            bounded = re.search(r"\b(?:limit|maxIterations|maxItems|maxPages|slice)\b|\b(?:i|index|count)\s*<\s*\d+", text, re.I)
            if loops and not bounded:
                add("UNBOUNDED", "low", name, "Heuristic: chưa thấy giới hạn rõ ràng cho Code/vòng lặp.", "Kiểm tra điều kiện dừng, giới hạn số mục/lần lặp và trần chi phí; batchSize không phải tổng giới hạn.")
    return findings


def make_report(paths):
    workflows = []
    summary = dict(high=0, med=0, low=0)
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        exports = data if isinstance(data, list) else [data]
        for wf in exports:
            if not isinstance(wf, dict) or not isinstance(wf.get("nodes"), list) or any(not isinstance(n, dict) for n in wf["nodes"]):
                raise ValueError(f"{path}: cần workflow có danh sách nodes")
            findings = audit_workflow(wf)
            for finding in findings:
                summary[finding["severity"]] += 1
            workflows.append(dict(name=wf.get("name", path.stem), source=str(path), findings=findings))
    return dict(summary=summary, workflows=workflows)


def markdown(report):
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
    counts = report["summary"]
    lines = ["# Báo cáo kiểm tra n8n", "", f"Tổng phát hiện: high={counts['high']}, med={counts['med']}, low={counts['low']}.", "", "Kiểm tra tĩnh theo heuristic; cần xác minh vận hành, quyền credential và ghi đồng thời. Không có phát hiện không có nghĩa là hệ thống an toàn."]
    for wf in report["workflows"]:
        lines += ["", "## " + cell(wf["name"]), "", "Nguồn: " + cell(wf["source"]), ""]
        if not wf["findings"]:
            lines += ["Không phát hiện vấn đề theo các quy tắc hiện có."]
        else:
            lines += ["| ID | Mức | Node | Phát hiện | Gợi ý sửa |", "|---|---|---|---|---|"]
            for f in wf["findings"]:
                lines.append("| " + " | ".join(cell(f[k]) for k in ("id", "severity", "node", "message", "fix")) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Kiểm tra offline workflow n8n, không gọi mạng.")
    parser.add_argument("path", type=Path, help="File JSON hoặc thư mục (quét đệ quy)")
    parser.add_argument("--out", type=Path, help="Ghi báo cáo UTF-8 vào file")
    parser.add_argument("--json", action="store_true", help="Xuất JSON thay Markdown")
    args = parser.parse_args(argv)
    try:
        paths = sorted(args.path.rglob("*.json")) if args.path.is_dir() else [args.path]
        if not paths:
            raise ValueError("Không tìm thấy file JSON")
        report = make_report(paths)
        output = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.json else markdown(report)
        if args.out:
            args.out.write_text(output, encoding="utf-8")
        else:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")
            sys.stdout.write(output)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(2, f"Không thể kiểm tra: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
