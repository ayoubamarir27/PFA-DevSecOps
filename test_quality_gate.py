import unittest
from contextlib import redirect_stdout
from io import StringIO

from quality_gate import evaluate


class GateTests(unittest.TestCase):
    def test_policy(self):
        for severity, fix, expected in [
            ("CRITICAL", "", 1), ("CRITICAL", "2", 1),
            ("HIGH", "2", 1), ("HIGH", None, 0), ("MEDIUM", "2", 0),
        ]:
            with self.subTest(severity=severity, fix=fix), redirect_stdout(StringIO()):
                finding = {"Severity": severity}
                if fix is not None:
                    finding["FixedVersion"] = fix
                report = {"Results": [
                    {"Class": "os-pkgs", "Packages": [{}]},
                    {"Type": "python-pkg", "Packages": [{}], "Vulnerabilities": [finding]},
                ]}
                self.assertEqual(evaluate(report), expected)

    def test_missing_inventory(self):
        with self.assertRaises(ValueError):
            evaluate({"Results": []})
