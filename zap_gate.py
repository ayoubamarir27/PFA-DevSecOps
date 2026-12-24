"""Validate the pinned ZAP Baseline JSON report before interpreting its exit code."""
import argparse
import json
from collections import Counter
from pathlib import Path

TARGET = "http://staging:8000"
LEVELS = {"0": "INFO", "1": "LOW", "2": "MEDIUM", "3": "HIGH"}
DESCRIPTIONS = {"0": "Informational", "1": "Low", "2": "Medium", "3": "High"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field")
    return result


def invalid_number(_):
    raise ValueError("invalid JSON number")


def validate(report):
    require(isinstance(report, dict) and report.get("@programName") == "ZAP",
            "not a ZAP report")
    sites = report.get("site")
    require(isinstance(sites, list) and len(sites) == 1, "expected one site")
    site = sites[0]
    require(isinstance(site, dict) and site.get("@name") == TARGET, "wrong target")
    insights = report.get("insights")
    require(isinstance(insights, list) and all(isinstance(i, dict) for i in insights),
            "invalid insights")
    for key in ("insight.endpoint.total", "insight.code.2xx"):
        values = [str(i.get("statistic")) for i in insights
                  if i.get("site") == TARGET and i.get("key") == key]
        require(len(values) == 1 and values[0].isascii() and values[0].isdigit()
                and int(values[0]) > 0, "no successful coverage")
    for item in insights:
        key = item.get("key")
        if key in ("insight.log.error", "insight.network.failure"):
            value = str(item.get("statistic"))
            require(value.isascii() and value.isdigit(), "invalid diagnostic")
            print(f"Diagnostic {key}={value}")
            require(not (item.get("site") == TARGET and int(value)), "target error")
    alerts = site.get("alerts")
    require(isinstance(alerts, list), "invalid alerts")
    findings = []
    for alert in alerts:
        require(isinstance(alert, dict), "invalid alert")
        risk = alert.get("riskcode")
        require(isinstance(risk, str) and risk in LEVELS, "unknown riskcode")
        description = alert.get("riskdesc")
        require(isinstance(description, str)
                and description.partition(" (")[0] == DESCRIPTIONS[risk],
                "inconsistent risk description")
        plugin = alert.get("pluginid")
        require(isinstance(plugin, str) and plugin.isascii() and plugin.isdigit(),
                "invalid pluginid")
        require(isinstance(alert.get("alert"), str) and alert["alert"].strip(),
                "missing alert name")
        instances = alert.get("instances")
        require(isinstance(instances, list) and instances
                and alert.get("count") == str(len(instances)), "invalid occurrence count")
        for instance in instances:
            require(isinstance(instance, dict) and isinstance(instance.get("uri"), str)
                    and instance["uri"].startswith(TARGET + "/"), "invalid instance")
        findings.append((LEVELS[risk], plugin, len(instances)))
    return findings


def gate(path, status):
    print(f"ZAP exit={status}")
    try:
        report = json.loads(path.read_bytes(), object_pairs_hook=unique_object,
                            parse_constant=invalid_number)
        findings = validate(report)
    except (OSError, ValueError, RecursionError):
        print("BLOCK: missing, malformed or incomplete staging report")
        return 1

    totals = Counter()
    for level, plugin, count in findings:
        totals[level] += count
        prefix = "::warning::" if level == "LOW" else ""
        print(f"{prefix}{level} ZAP-{plugin} occurrences={count}")
    print(" ".join(f"{level}={totals[level]}" for level in LEVELS.values()))
    if status not in (0, 2):
        print("BLOCK: ZAP FAIL or scan error")
        return 1
    if status == 2 and not findings:
        print("BLOCK: ZAP WARN without findings")
        return 1
    if totals["HIGH"] or totals["MEDIUM"]:
        print("BLOCK: HIGH or MEDIUM")
        return 1
    print("PASS: validated report, no blocking findings")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--exit-code", type=int, required=True)
    args = parser.parse_args()
    raise SystemExit(gate(args.report, args.exit_code))
