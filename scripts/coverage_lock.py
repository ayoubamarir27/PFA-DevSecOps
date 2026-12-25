"""Require the image audit to cover every pinned Linux wheel."""
import json
from pathlib import Path
import re
import sys


def normalized(name):
    return re.sub("[-_.]+", "-", name).lower()


def validate(dependencies):
    expected = set()
    for line in Path("requirements.linux.lock").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, version = line.split()[0].split("==")
            expected.add((normalized(name), version))
    actual = {(normalized(d["name"]), d["version"]) for d in dependencies
              if "skip_reason" not in d and isinstance(d.get("vulns"), list)}
    if not expected or actual != expected or len(dependencies) != len(actual):
        raise ValueError("Image audit does not match the Linux lock")
    return len(actual)


if __name__ == "__main__":
    print("Audited locked wheels:", validate(json.loads(Path(sys.argv[1]).read_bytes())["dependencies"]))
