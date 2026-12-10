import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "audit" / "n8n_audit.py"
FIXTURES = ROOT / "tests" / "fixtures"


class TestAudit(unittest.TestCase):
    def audit(self, workflow):
        self.assertTrue(SCRIPT.exists(), "Audit script must exist")
        spec = importlib.util.spec_from_file_location("n8n_audit", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.audit_workflow(workflow)

    def fixture(self, name):
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    def test_bad_workflow(self):
        findings = self.audit(self.fixture("bad_workflow.json"))
        self.assertEqual({f["id"] for f in findings}, {
            "ERROR_HANDLER", "EARLY_ACK", "SILENT_BRANCH", "HTTP_RETRY",
            "SHEETS_DEDUP", "SECRET", "DEPRECATED_MODEL", "TIMEZONE",
            "UNBOUNDED", "INACTIVE",
        })
        for f in findings:
            self.assertEqual(set(f), {"id", "severity", "node", "message", "fix"})
            self.assertIn(f["severity"], ("high", "med", "low"))
            self.assertTrue(f["message"] and f["fix"])
        self.assertNotIn("sk-", json.dumps(findings))

    def test_clean_workflow(self):
        self.assertEqual(self.audit(self.fixture("clean_workflow.json")), [])

    def test_unconnected_lookup_does_not_hide_duplicate_risk(self):
        wf = self.fixture("clean_workflow.json")
        wf["connections"]["Lookup"] = {"main": [[]]}
        self.assertIn("SHEETS_DEDUP", {f["id"] for f in self.audit(wf)})

    def test_missing_if_output_and_switch_fallback(self):
        for node in [
            {"name": "Gate", "type": "n8n-nodes-base.if", "parameters": {}},
            {"name": "Gate", "type": "n8n-nodes-base.switch", "typeVersion": 3,
             "parameters": {"rules": {"values": [{}, {}]}, "options": {"fallbackOutput": "extra"}}},
        ]:
            wf = {"nodes": [node], "connections": {"Gate": {"main": [[{"node": "End"}]]}}}
            self.assertIn("SILENT_BRANCH", {f["id"] for f in self.audit(wf)})

    def test_cli_folder_json_and_markdown_out(self):
        self.assertTrue(SCRIPT.exists())
        result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), str(FIXTURES), "--json"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(len(report["workflows"]), 2)
        self.assertGreater(report["summary"]["high"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "report.md"
            result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), str(FIXTURES), "--out", str(out)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("##", out.read_text(encoding="utf-8"))

    def test_invalid_json_has_useful_error(self):
        self.assertTrue(SCRIPT.exists())
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "invalid.json"
            path.write_text("{", encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Traceback", result.stderr)

    def test_retry_each_failure_condition(self):
        for retry, tries, wait, expected in [(False, 3, 5000, True), (True, 1, 5000, True), (True, 3, 4999, True), (True, 3, 5000, False)]:
            wf = {"nodes": [{"name": "HTTP", "type": "n8n-nodes-base.httpRequest", "retryOnFail": retry, "maxTries": tries, "waitBetweenTries": wait}]}
            self.assertEqual("HTTP_RETRY" in {f["id"] for f in self.audit(wf)}, expected)

    def test_secret_families_and_model_versions(self):
        for secret in ["sk-" + "x" * 25, "xoxb-" + "x" * 25, "AIza" + "x" * 35, "Bearer " + "x" * 30, "EAA" + "x" * 30]:
            wf = {"nodes": [{"name": "Request", "type": "n8n-nodes-base.httpRequest", "parameters": {"nested": [{"value": secret}]}}]}
            findings = self.audit(wf)
            self.assertIn("SECRET", {f["id"] for f in findings})
            self.assertNotIn(secret, json.dumps(findings))
        for model in ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "gpt-4.1-mini-2025-04-14"]:
            wf = {"nodes": [{"name": "LLM", "type": "@n8n/n8n-nodes-langchain.lmChatOpenAi", "parameters": {"model": model}}]}
            self.assertIn("DEPRECATED_MODEL", {f["id"] for f in self.audit(wf)})

    def test_error_trigger_and_reachable_verification(self):
        wf = {"nodes": [
            {"name": "Error", "type": "n8n-nodes-base.errorTrigger"},
            {"name": "Webhook", "type": "n8n-nodes-base.webhook", "parameters": {"responseMode": "onReceived"}},
            {"name": "Verify stored row", "type": "n8n-nodes-base.noOp"},
        ], "connections": {"Webhook": {"main": [[{"node": "Verify stored row"}]]}}}
        self.assertEqual(self.audit(wf), [])
        wf["connections"] = {}
        self.assertIn("EARLY_ACK", {f["id"] for f in self.audit(wf)})

    def test_array_export(self):
        self.assertTrue(SCRIPT.exists())
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "exports.json"
            path.write_text(json.dumps([self.fixture("clean_workflow.json")] * 2), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(path), "--json"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["workflows"]), 2)
