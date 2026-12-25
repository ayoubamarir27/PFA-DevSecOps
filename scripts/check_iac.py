"""Scan a minimal source tree, never .env, state files or previous reports."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def validate(data):
    reports = {r["check_type"]: r for r in data}
    if not {"dockerfile", "ansible"} <= reports.keys():
        raise ValueError("Missing Checkov framework")
    for report in reports.values():
        stats = report["summary"]
        print(report["check_type"], stats)
        if not stats["passed"] or any(stats[k] for k in ("failed", "skipped", "parsing_errors")):
            raise ValueError("Checkov policy failure")
    checked = {Path(item["file_path"]).name
               for item in reports["dockerfile"]["results"]["passed_checks"]}
    if not {"Dockerfile", "Dockerfile.v2", "Dockerfile.final"} <= checked:
        raise ValueError("Incomplete Dockerfile coverage")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/checkov.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for path in Path(".").glob("Dockerfile*"):
            shutil.copyfile(path, Path(tmp) / path.name)
        folder = Path(tmp) / "infra"
        folder.mkdir()
        for path in Path("infra").glob("*.yml"):
            shutil.copyfile(path, folder / path.name)
        with args.output.open("wb") as output:
            scan = subprocess.run(["checkov", "-d", tmp, "--framework", "ansible", "dockerfile",
                                   "--output", "json"], stdout=output)
    data = json.loads(args.output.read_bytes())
    for report in data:
        for item in report["results"]["failed_checks"]:
            print(item["check_id"], item["file_path"])
    validate(data)
    scan.check_returncode()
