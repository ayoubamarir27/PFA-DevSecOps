"""Exercise the actual blocking policy against a disposable copy, then the real tree."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent.parent
out = root / "reports" / "demo"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as work:
    for path in root.glob("Dockerfile*"):
        shutil.copy(path, work)
    shutil.copytree(root / "infra", Path(work) / "infra")
    probe = Path(work) / "infra" / "activate.yml"
    probe.write_text(probe.read_text().replace("https://127.0.0.1:", "http://127.0.0.1:"))
    before = out / "before.json"
    cmd = [sys.executable, str(root / "scripts" / "check_iac.py"), "--output"]
    result = subprocess.run(cmd + [str(before)], cwd=work)
    failures = {item["check_id"] for r in json.loads(before.read_bytes())
                for item in r["results"]["failed_checks"]}
    if result.returncode == 0 or failures != {"CKV2_ANSIBLE_1"}:
        raise SystemExit("Unexpected demo outcome")
    print("Expected refusal: CKV2_ANSIBLE_1", flush=True)
subprocess.run(cmd + [str(out / "after.json")], cwd=root, check=True)
print("Corrected policies passed. Publication and deployment remain manual.")
