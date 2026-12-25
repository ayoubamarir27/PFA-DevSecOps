"""Validate resolved Compose boundaries without printing environment values."""
import json
import os
import subprocess


def config(*files):
    args = ["docker", "compose", "--env-file", os.devnull]
    for name in files:
        args.extend(["-f", name])
    return json.loads(subprocess.check_output(
        args + ["config", "--format", "json"], env={**os.environ, "SECURETASK_IMAGE": "securetask:final"}
    ))


def check(ok, name):
    if not ok:
        raise SystemExit("Compose policy failed: " + name)


for paths, service, persistent in [
    (["compose.zap.yml"], "staging", False),
    (["infra/compose.release.yml"], "web", True),
    (["infra/compose.release.yml", "infra/smoke.override.yml"], "web", False)
]:
    spec = config(*paths)
    app = spec["services"][service]
    check(spec["networks"]["default"]["internal"], "isolated network")
    check(app["read_only"] and "ALL" in app["cap_drop"] and not app.get("privileged"), "least privilege")
    check("no-new-privileges:true" in app["security_opt"], "no privilege escalation")
    check(app["environment"]["DB_ENGINE"] == "sqlite" and "SECRET_KEY" not in app["environment"], "isolated DB and key")
    check(app["pull_policy"] == "never" and "build" not in app, "no unverified build or pull")
    check(bool(app.get("healthcheck", {}).get("test")), "health check")
    if persistent:
        ports = app["ports"]
        check(len(ports) == 1 and ports[0]["host_ip"] == "127.0.0.1" and
              ports[0]["published"] == "18081", "release loopback only")
        check(app["user"] == "10001:10001" and list(spec["volumes"]) == ["release_data"]
              and app["volumes"][0]["source"] == "release_data", "dedicated storage")
    else:
        check(not app.get("ports") and not app.get("volumes"), "no published port or durable storage")
    print("OK", *paths)
