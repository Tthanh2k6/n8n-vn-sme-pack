import csv
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WF_DIR = ROOT / "workflows"
TPL_DIR = ROOT / "templates"

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
    re.compile(r"EAAG[0-9A-Za-z]{20,}"),
    re.compile(r"\d{8,10}:AA[0-9A-Za-z_-]{30,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9_-]{15,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9_.~-]{20,}"),
    re.compile(r"EAA[A-Za-z0-9]{20,}"),
]


class TestN8nVnSmePack(unittest.TestCase):
    def test_01_all_workflows_valid_json_and_schema(self):
        files = sorted(WF_DIR.glob("*.json"))
        self.assertEqual(len(files), 6, "Expected exactly 6 workflow JSON files")
        for fp in files:
            raw = fp.read_text(encoding="utf-8")
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(raw), f"Potential secret found in {fp.name}")
            data = json.loads(raw)
            self.assertIn("name", data)
            self.assertIn("nodes", data)
            self.assertIn("connections", data)
            self.assertEqual(data.get("settings", {}).get("timezone"), "Asia/Ho_Chi_Minh")
            if not fp.name.startswith("06_"):
                self.assertEqual(data["settings"]["errorWorkflow"], "REPLACE_WITH_06_ERROR_WORKFLOW_ID")
            node_names = {n["name"] for n in data["nodes"]}
            self.assertEqual(len(node_names), len(data["nodes"]), fp.name)
            self.assertGreaterEqual(len(node_names), 4)
            # Every connection source & target must exist in nodes
            for src, conn_map in data["connections"].items():
                self.assertIn(src, node_names, f"Unknown source node '{src}' in {fp.name}")
                for outputs in conn_map.values():
                    for branch in outputs:
                        for edge in branch:
                            self.assertIn(edge["node"], node_names, f"Unknown target '{edge['node']}' in {fp.name}")

    def test_02_wf1_has_meta_verify_and_idempotency(self):
        wf1 = json.loads((WF_DIR / "01_fanpage_ai_cskh_sheets.json").read_text(encoding="utf-8"))
        raw = json.dumps(wf1)
        self.assertIn("hub.verify_token", raw)
        self.assertIn("hub.challenge", raw)
        self.assertIn("seenMids", raw)
        self.assertIn("is_echo", raw)
        self.assertIn("[CHUYEN_NHAN_VIEN]", raw)

    def test_03_wf2_has_zalo_upsert_and_phone_normalization(self):
        wf2 = json.loads((WF_DIR / "02_zalo_oa_order_sync_dedup.json").read_text(encoding="utf-8"))
        raw = json.dumps(wf2)
        self.assertIn("appendOrUpdate", raw)
        self.assertIn("Message_ID", raw)
        self.assertIn("CHO_XAC_NHAN", raw)

    def test_04_wf3_has_7am_schedule_and_low_stock_alert(self):
        wf3 = json.loads((WF_DIR / "03_bao_cao_7h_sang_canh_bao_ton.json").read_text(encoding="utf-8"))
        raw = json.dumps(wf3)
        self.assertIn("0 7 * * *", raw)
        self.assertIn("Nguong_Canh_Bao", raw)
        self.assertIn("CHO_XAC_NHAN", raw)

    def test_05_csv_templates_complete_and_valid(self):
        expected = {
            "SanPham_BangGia.csv": ["Ma_SP", "Ten_SP", "Gia_Ban_VND", "Ton_Kho", "Nguong_Canh_Bao"],
            "DonHang_KhachHang.csv": ["Message_ID", "Thoi_Gian", "Kenh", "So_Dien_Thoai", "Trang_Thai"],
            "CauHinh_Shop.csv": ["Khoa", "Gia_Tri", "Ghi_Chu"],
        }
        for fname, req_cols in expected.items():
            fp = TPL_DIR / fname
            self.assertTrue(fp.exists(), f"Missing template {fname}")
            with fp.open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertGreaterEqual(len(rows), 2, f"Template {fname} needs sample rows")
            for col in req_cols:
                self.assertIn(col, rows[0], f"Missing column {col} in {fname}")


if __name__ == "__main__":
    unittest.main()
