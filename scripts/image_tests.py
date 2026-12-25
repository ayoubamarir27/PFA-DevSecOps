"""Run the Django suite inside the image, retaining only aggregate results."""
import json
from pathlib import Path
import re
import subprocess
import sys

command = """
test "$(id -u)" = 10001
SECRET_KEY=$(head -c 48 /dev/urandom | base64)
export SECRET_KEY
python manage.py check
python manage.py test
"""
process = subprocess.run([
    "docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges", "-e", "ALLOWED_HOSTS=localhost,testserver",
    "-e", "DEBUG=False", "-e", "DB_ENGINE=sqlite", "securetask:final", "sh", "-ec", command
], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
counts = re.findall(r"Ran (\d+) tests? in ([\d.]+)s", process.stdout)
count, elapsed = counts[-1] if counts else (0, 0)
ok = process.returncode == 0 and int(count) > 0
result = dict(tests=int(count), seconds=float(elapsed), success=ok, exit=process.returncode)
path = Path(sys.argv[1])
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(result), encoding="utf8")
print(result)
if not ok:
    for name in re.findall(r"^(?:FAIL|ERROR): ([\w.]+)", process.stdout, re.M):
        print("Failed test:", name)
    sys.exit(1)
