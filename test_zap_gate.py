import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from zap_gate import TARGET, gate


def finding(risk):
    return {"pluginid": "10031", "alert": "Example", "riskcode": risk,
            "riskdesc": {"0": "Informational", "1": "Low", "2": "Medium",
                         "3": "High"}.get(risk, "Unknown") + " (Low)",
            "count": "1", "instances": [{"uri": TARGET + "/connexion/"}]}


class ZapGateTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "baseline.json"
        self.alerts = [finding("0")]
        self.report = {
            "@programName": "ZAP",
            "site": [{"@name": TARGET, "alerts": self.alerts}],
            "insights": [{"site": TARGET, "key": key, "statistic": "1"}
                         for key in ("insight.endpoint.total", "insight.code.2xx")],
        }

    def run_gate(self, status=2, raw=None):
        self.path.write_text(json.dumps(self.report) if raw is None else raw, encoding="utf8")
        with redirect_stdout(StringIO()) as output:
            code = gate(self.path, status)
        self.log = output.getvalue()
        return code

    def test_info_retained(self):
        self.assertEqual(self.run_gate(), 0)
        self.assertIn("INFO ZAP-10031", self.log)

    def test_low_warns(self):
        self.alerts.append(finding("1"))
        self.assertEqual(self.run_gate(), 0)
        self.assertIn("::warning::LOW", self.log)
        self.assertIn("INFO=1 LOW=1", self.log)

    def test_medium_and_high_override_scan_success_or_warn(self):
        for risk in ("2", "3"):
            for status in (0, 2):
                with self.subTest(risk=risk, status=status):
                    self.alerts[:] = [finding(risk), finding("1"), finding("0")]
                    self.assertEqual(self.run_gate(status), 1)
                    self.assertIn("INFO=1 LOW=1", self.log)

    def test_fail_and_errors_block_even_with_valid_report(self):
        for status in (1, 3, 125, 137, -1):
            self.assertEqual(self.run_gate(status), 1)

    def test_no_alerts_requires_success(self):
        self.alerts.clear()
        self.assertEqual(self.run_gate(0), 0)
        self.assertEqual(self.run_gate(2), 1)

    def test_missing_and_invalid_json(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(gate(self.path, 2), 1)
        for raw in ("", "{", "null", "[]", "{}", '{"site":[],"site":[]}', "NaN"):
            for status in (0, 2):
                self.assertEqual(self.run_gate(status, raw), 1)

    def test_invalid_risk_and_incomplete_alerts(self):
        for risk in (None, 0, "4", "-1", "HIGH", True):
            self.alerts[:] = [finding(risk)]
            self.assertEqual(self.run_gate(), 1)
        for patch in ({"count": "2"}, {"instances": []}, {"pluginid": ""}, {"riskdesc": "High"},
                      {"instances": [{}]}, {"alert": None}):
            self.alerts[:] = [finding("0") | patch]
            self.assertEqual(self.run_gate(), 1)

    def test_wrong_target_or_missing_alerts(self):
        for sites in ([], [{}], [{"@name": TARGET}], [{"@name": "other", "alerts": []}],
                      self.report["site"] * 2):
            self.report["site"] = sites
            self.assertEqual(self.run_gate(0), 1)

    def test_no_successful_coverage(self):
        self.report["insights"][1]["statistic"] = "0"
        self.assertEqual(self.run_gate(), 1)
        self.report["insights"] = []
        self.assertEqual(self.run_gate(0), 1)

    def test_target_error_blocks_despite_partial_coverage(self):
        self.report["insights"].append({"site": TARGET, "key": "insight.network.failure",
                                        "statistic": "1"})
        self.assertEqual(self.run_gate(), 1)
