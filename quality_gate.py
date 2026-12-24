"""Evaluate the full Trivy image report without filtering unfixed CVEs."""
import json
import sys
from collections import Counter
from pathlib import Path


def evaluate(report):
    results = report["Results"]
    if not any(r.get("Class") == "os-pkgs" and r.get("Packages") for r in results):
        raise ValueError("Missing OS inventory")
    if not any(r.get("Type") == "python-pkg" and r.get("Packages") for r in results):
        raise ValueError("Missing Python inventory")
    counts = Counter()
    for result in results:
        for vuln in result.get("Vulnerabilities", []):
            severity = vuln["Severity"]
            fixed = bool((vuln.get("FixedVersion") or "").strip())
            counts[severity, fixed] += 1
    for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"):
        print(f"{severity} fix={counts[severity, True]} no_fix={counts[severity, False]}")
    return int(bool(counts["CRITICAL", True] or counts["CRITICAL", False]
                    or counts["HIGH", True]))


if __name__ == "__main__":
    sys.exit(evaluate(json.loads(Path(sys.argv[1]).read_bytes())))
