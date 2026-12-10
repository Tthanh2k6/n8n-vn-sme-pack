import json
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestMonitoring(unittest.TestCase):
    def workflow(self, filename):
        path = ROOT / "workflows" / filename
        self.assertTrue(path.exists(), "Monitoring workflow must exist")
        return json.loads(path.read_text(encoding="utf-8"))

    def run_code(self, wf, name, payload):
        self.assertIsNotNone(shutil.which("node"), "Node.js is needed to test workflow Code nodes")
        code = next(n["parameters"]["jsCode"] for n in wf["nodes"] if n["name"] == name)
        harness = """
const fs = require('fs');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const state = p.state || {};
const $ = name => ({first: () => ({json: p.nodes[name][0]}), all: () => p.nodes[name].map(json => ({json}))});
const $input = {all: () => (p.input || []).map(json => ({json})), first: () => ({json: (p.input || [])[0]})};
try {
  const result = new Function('$', '$input', '$getWorkflowStaticData', p.code)($, $input, () => state);
  process.stdout.write(JSON.stringify({result, state}));
} catch (error) {
  process.stdout.write(JSON.stringify({error: error.message, state}));
}
"""
        result = subprocess.run(["node", "-e", harness], input=json.dumps(dict(payload, code=code)), text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_watchdog_silence_deactivation_errors_and_dedup(self):
        wf = self.workflow("04_watchdog_executions.json")
        now = 1800000000000
        nodes = {
            "Chuan bi kiem tra": [{"checkAt": now, "since": now - 900000, "watchedWorkflows": [{"id": "a", "maxSilenceHours": 1}, {"id": "b", "maxSilenceHours": 2}], "errorCountThreshold": 0, "errorRateThreshold": 0.2, "alertChannel": "telegram"}],
            "API workflow dang bat": [{"data": [{"id": "a", "active": True}]}],
            "API executions loi": [{"data": [{"id": "e1", "workflowId": "a", "stoppedAt": "2027-01-15T07:59:00.000Z"}]}],
            "API executions thanh cong": [{"data": []}],
        }
        # Use a relative ISO timestamp without depending on the wall clock.
        from datetime import datetime, timezone
        nodes["API executions loi"][0]["data"][0]["stoppedAt"] = datetime.fromtimestamp((now - 1000) / 1000, timezone.utc).isoformat()
        first = self.run_code(wf, "Danh gia va chong trung 6h", {"nodes": nodes})
        keys = {i["json"]["issue"] for i in first["result"]}
        self.assertEqual(keys, {"a:silence", "a:errors", "b:inactive"})
        second = self.run_code(wf, "Danh gia va chong trung 6h", {"nodes": nodes, "state": first["state"]})
        self.assertEqual(second["result"], [])
        nodes["Chuan bi kiem tra"][0]["checkAt"] += 6 * 3600000
        third = self.run_code(wf, "Danh gia va chong trung 6h", {"nodes": nodes, "state": first["state"]})
        self.assertEqual(len(third["result"]), 3)

    def test_watchdog_healthy_and_old_errors(self):
        wf = self.workflow("04_watchdog_executions.json")
        now = 1800000000000
        from datetime import datetime, timezone
        recent = datetime.fromtimestamp((now - 1000) / 1000, timezone.utc).isoformat()
        nodes = {
            "Chuan bi kiem tra": [{"checkAt": now, "since": now - 900000, "watchedWorkflows": [{"id": "a", "maxSilenceHours": 1}], "errorCountThreshold": 0, "errorRateThreshold": 0.2}],
            "API workflow dang bat": [{"data": [{"id": "a"}]}],
            "API executions loi": [{"data": [{"workflowId": "a", "stoppedAt": "2020-01-01T00:00:00Z"}]}],
            "API executions thanh cong": [{"data": [{"workflowId": "a", "stoppedAt": recent}]}],
        }
        self.assertEqual(self.run_code(wf, "Danh gia va chong trung 6h", {"nodes": nodes})["result"], [])

    def test_canary_exact_marker_and_empty_sheet(self):
        wf = self.workflow("05_canary_lead.json")
        for rows, expected in [([{}], False), ([{"Canary_ID": "other"}], False), ([{"Canary_ID": "CANARY-123", "row_number": 9}], True)]:
            result = self.run_code(wf, "Kiem tra marker Sheets", {"nodes": {"Tao lead canary": [{"marker": "CANARY-123", "markerColumn": "Canary_ID"}]}, "input": rows})
            self.assertEqual(result["result"][0]["json"]["found"], expected)

    def test_credentials_and_optional_branches(self):
        wf = self.workflow("04_watchdog_executions.json")
        http = [n for n in wf["nodes"] if n["type"].endswith(".httpRequest")]
        self.assertEqual(len(http), 3)
        for n in http:
            self.assertIn("httpHeaderAuth", n["credentials"])
            self.assertIn("pagination", n["parameters"]["options"])
        email = next(n for n in wf["nodes"] if n["type"].endswith(".emailSend"))
        self.assertTrue(email["disabled"])

    def test_monitoring_io_errors_have_alert_routes(self):
        for filename in ("04_watchdog_executions.json", "05_canary_lead.json"):
            wf = self.workflow(filename)
            for n in wf["nodes"]:
                if n["type"].endswith((".httpRequest", ".googleSheets")):
                    self.assertEqual(n.get("onError"), "continueErrorOutput")
                    self.assertTrue(wf["connections"][n["name"]]["main"][1])

    def test_truncated_api_history_keeps_checkpoint(self):
        wf = self.workflow("04_watchdog_executions.json")
        result = self.run_code(wf, "Danh gia va chong trung 6h", {
            "state": {"lastCheck": 123},
            "nodes": {"Chuan bi kiem tra": [{"checkAt": 456}],
                      "API workflow dang bat": [{"data": [], "nextCursor": "more"}]},
        })
        self.assertIn("API", result["error"])
        self.assertEqual(result["state"], {"lastCheck": 123})

    def test_all_workflow_code_parses(self):
        for filename in ("04_watchdog_executions.json", "05_canary_lead.json"):
            wf = self.workflow(filename)
            scripts = [n["parameters"]["jsCode"] for n in wf["nodes"] if n["type"].endswith(".code")]
            result = subprocess.run(["node", "-e", "JSON.parse(require('fs').readFileSync(0, 'utf8')).forEach(s => new Function(s));"], input=json.dumps(scripts), text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_error_alert_payload_and_optional_email(self):
        wf = self.workflow("06_error_alert.json")
        payload = {"workflow": {"name": "Shop"}, "execution": {
            "lastNodeExecuted": "Sheets", "error": {"message": "Permission denied"},
            "url": "https://example.invalid/execution/123"}}
        result = self.run_code(wf, "Dinh dang loi tieng Viet", {"input": [payload]})
        message = result["result"][0]["json"]["message"]
        for value in ("Shop", "Sheets", "Permission denied", "https://example.invalid/execution/123", "Lỗi"):
            self.assertIn(value, message)
        trigger = {"workflow": {"name": "Shop"}, "trigger": {"error": {"message": "Trigger failed", "node": {"name": "Schedule"}}}}
        message = self.run_code(wf, "Dinh dang loi tieng Viet", {"input": [trigger]})["result"][0]["json"]["message"]
        self.assertIn("Trigger failed", message)
        self.assertIn("Schedule", message)
        self.assertNotIn("undefined", message)
        self.assertIn("result", self.run_code(wf, "Dinh dang loi tieng Viet", {"input": [{}]}))
        email = next(n for n in wf["nodes"] if n["type"].endswith(".emailSend"))
        self.assertTrue(email["disabled"])
        self.assertIn("smtp", email["credentials"])
        telegram = next(n for n in wf["nodes"] if n["type"].endswith(".telegram"))
        self.assertIn("telegramApi", telegram["credentials"])
        targets = {e["node"] for e in wf["connections"]["Dinh dang loi tieng Viet"]["main"][0]}
        self.assertEqual(targets, {email["name"], telegram["name"]})

    def test_zalo_dedup_preserves_new_payload_and_skips_existing(self):
        wf = self.workflow("02_zalo_oa_order_sync_dedup.json")
        payload = {"message_id": "evt-123", "so_dien_thoai": "'0901234567"}
        for rows, expected in [([{}], [dict(json=payload, pairedItem={"item": 0})]), ([{"Message_ID": "evt-123"}], [])]:
            result = self.run_code(wf, "Chong trung Message_ID", {
                "input": rows, "nodes": {"Chuan hoa SDT VN & Tach event_id": [payload]}})
            self.assertEqual(result["result"], expected)
