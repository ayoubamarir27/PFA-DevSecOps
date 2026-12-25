"""Render only aggregate evidence. Never embed traces, payloads or secrets."""
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import sys


def render(folder):
    def read(name):
        return (folder / name).read_text(encoding="utf-8-sig").strip()

    def data(name):
        return json.loads(read(name))

    def gitleaks():
        verdict = data("gitleaks.json")["status"]
        return {"success": ("ok", "Contrôle réussi"), "failure": ("bad", "Échec du contrôle")}[verdict]

    def bandit():
        report = data("bandit.json")
        n = len(report["results"])
        errors = len(report["errors"])
        return ("bad" if n or errors else "ok", f"{n} alerte(s) · {errors} erreur(s)")

    def audit():
        dependencies = data("pip-audit.json")["dependencies"]
        image = data("pip-image.json")["dependencies"]
        if not dependencies or not image or any("skip_reason" in d for d in dependencies + image):
            raise ValueError
        n = len({(d["name"], v["id"]) for d in dependencies + image for v in d["vulns"]})
        return ("bad" if n else "ok", f"{n} vulnérabilité(s) · {len(image)} paquets dans l’image")

    def django():
        tests = data("django.json")
        return ("ok" if tests["success"] and tests["tests"] else "bad",
                f'{int(tests["tests"])} tests · {float(tests["seconds"]):.2f} s')

    def trivy():
        rows = data("trivy.json")["Results"]
        if not rows or "CRITICAL fix=" not in read("gate.txt"):
            raise ValueError
        vulns = [v for r in rows for v in r.get("Vulnerabilities", [])]
        counts = Counter(v["Severity"] for v in vulns)
        fixes = sum(v["Severity"] == "HIGH" and bool((v.get("FixedVersion") or "").strip()) for v in vulns)
        state = "bad" if counts["CRITICAL"] or fixes else "ok"
        return state, f'{counts["CRITICAL"]} CRITICAL · {counts["HIGH"]} HIGH dont {fixes} corrigibles'

    def zap():
        result = read("zap-gate.txt")
        if "BLOCK:" in result:
            return "bad", "Rapport refusé ou seuil dépassé"
        if "PASS:" not in result:
            raise ValueError
        alerts = data("zap/baseline.json")["site"][0]["alerts"]
        counts = Counter()
        for alert in alerts:
            counts[int(alert["riskcode"])] += int(alert["count"])
        detail = " · ".join(f"{counts[i]} {name}" for i, name in
                            enumerate(["INFO", "LOW", "MEDIUM", "HIGH"]))
        return ("bad" if counts[2] or counts[3] else "warn" if counts[1] else "ok", detail)

    def checkov():
        reports = data("checkov.json")
        summary = Counter()
        for report in reports:
            summary.update({k: int(report["summary"][k]) for k in
                            ("failed", "passed", "parsing_errors", "skipped")})
        status = read("checkov-status.txt")
        ok = (status == "success" and summary["passed"] and
              not any(summary[k] for k in ("failed", "parsing_errors", "skipped")))
        return ("ok" if ok else "bad", f'{summary["passed"]} conformes · {summary["failed"]} écarts')

    def sbom():
        report = data("sbom.cdx.json")
        if report["bomFormat"] != "CycloneDX" or not report["components"]:
            raise ValueError
        return "ok", f'{len(report["components"])} composants'

    labels = {"ok": "Conforme", "bad": "Blocage", "warn": "Attention", "na": "Indisponible"}
    rows = []
    for label, parser in [("Gitleaks", gitleaks), ("Bandit", bandit), ("pip-audit", audit),
                          ("Django · conteneur", django), ("Checkov · seuil IaC", checkov),
                          ("Trivy · seuil image", trivy), ("ZAP · seuil web", zap),
                          ("SBOM · CycloneDX", sbom)]:
        try:
            state, detail = parser()
        except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError):
            state, detail = "na", "Rapport absent ou incomplet"
        rows.append(f'<article><b>{label}</b><span class="{state}">{labels[state]}</span>'
                    f'<p>{escape(detail)}</p></article>')

    now = datetime.now(timezone.utc)
    try:
        raw = read("start.txt")
        start = (datetime.fromtimestamp(int(raw), timezone.utc) if raw.isdigit()
                 else datetime.fromisoformat(raw.replace("Z", "+00:00")))
        end = datetime.fromtimestamp(int(read("end.txt")), timezone.utc) if raw.isdigit() else now
        elapsed = int((end - start).total_seconds())
        if elapsed < 0:
            raise ValueError
        duration = f"{elapsed // 60} min {elapsed % 60:02} s"
    except (ValueError, OSError, TypeError, OverflowError):
        duration = "Indisponible"
    ci = os.getenv("GITHUB_ACTIONS") == "true"
    origin = "GitHub Actions · jusqu’à la synthèse" if ci else "Vérifications locales chronométrées"
    jobs = " · ".join(f"{k.lower()} {escape(os.environ[k])}" for k in
                      ("TESTS", "IAC", "CONTAINER", "SIGN", "VERIFY", "DEPLOY") if ci and k in os.environ)
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>SecureTask | Sécurité</title>
<style>
*{{box-sizing:border-box}}body{{background:#f2f5fa;color:#102743;font:16px system-ui;margin:0}}
main{{max-width:1060px;margin:auto;padding:5vw 4vw}}header{{background:#102743;color:white;border-radius:18px;
padding:32px;border-left:7px solid #46d6ba}}h1{{font-size:clamp(25px,4vw,40px);margin:10px 0}}
small{{letter-spacing:2px;color:#7aebd3}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:14px;margin:22px 0}}
article{{background:white;border:1px solid #dbe3ed;border-radius:14px;padding:22px}}
span{{float:right;font-weight:bold;font-size:13px}}p{{clear:both;color:#405672;margin-bottom:0;font-size:15px}}
.ok{{color:#006551}}.bad{{color:#a11b31}}.warn{{color:#924800}}.na{{color:#53677d}}
footer{{line-height:1.8;font-size:14px;color:#435873}}@media print{{article{{break-inside:avoid}}}}
</style><main><header><small>SECURETASK / DEVSECOPS</small>
<h1>Contrôles de sécurité</h1>{origin} · {duration}</header>
<section>{''.join(rows)}</section><footer>{jobs}<br>
Trivy bloque les CRITICAL et les HIGH corrigibles. ZAP bloque les HIGH et MEDIUM.
Les alertes restent dans les rapports sources.<br>
Généré le {now:%d/%m/%Y à %H:%M UTC} · Une mesure indisponible ne valide aucun contrôle.</footer></main></html>"""


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "dashboard.html").write_text(render(directory), encoding="utf8")
