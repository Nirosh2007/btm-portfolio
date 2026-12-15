"""
Website Security & Speed Audit Tool
-----------------------------------
Visits each website in sites.txt once (a normal page request, the same as a
browser), checks it for missing security settings and slow loading, gives it
a grade, and writes a plain-English fix-it report.

Run:   python audit.py                 (uses sites.txt)
       python audit.py site1 site2 ... (checks the sites you type)
"""

import socket
import ssl
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

BASE = Path(__file__).parent
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)
TIMEOUT = 15
HEADERS = {"User-Agent": "Mozilla/5.0 (website-security-speed-audit; student portfolio project)"}

# Each security check: (name, points, plain-English risk if missing, fix)
CHECKS = {
    "https_redirect": (15, "Visitors who type the address without https can be sent an unencrypted page",
                       "Redirect every http:// request to https://"),
    "hsts": (15, "Browsers aren't told to always use HTTPS, so connections can be downgraded",
             "Add a Strict-Transport-Security header (max-age of at least 6 months)"),
    "csp": (15, "No Content-Security-Policy, so injected scripts (cross-site scripting) are easier to run",
            "Add a Content-Security-Policy header that lists the allowed script sources"),
    "clickjacking": (10, "The site can be loaded inside another site's frame to trick users into clicking",
                     "Add X-Frame-Options: DENY (or CSP frame-ancestors 'none')"),
    "nosniff": (10, "Browsers may guess file types, which attackers can abuse",
                "Add X-Content-Type-Options: nosniff"),
    "referrer": (5, "Full page addresses (which can include private details) leak to other sites",
                 "Add Referrer-Policy: strict-origin-when-cross-origin"),
    "permissions": (5, "No limits on browser features like camera, microphone, or location",
                    "Add a Permissions-Policy header that turns off unused features"),
    "no_version_leak": (10, "The server announces its software version, helping attackers find known flaws",
                        "Remove version numbers from the Server and X-Powered-By headers"),
    "secure_cookies": (10, "Cookies can be read by scripts or sent over unencrypted connections",
                       "Set the Secure and HttpOnly flags on every cookie"),
    "cert_ok": (5, "The security certificate expires within 30 days or couldn't be checked",
                "Renew the certificate and turn on automatic renewal"),
}


LABELS = {
    "https_redirect": "HTTP redirects to HTTPS", "hsts": "HSTS (force HTTPS)", "csp": "Content-Security-Policy",
    "clickjacking": "Clickjacking protection", "nosniff": "X-Content-Type-Options", "referrer": "Referrer-Policy",
    "permissions": "Permissions-Policy", "no_version_leak": "Hides server version", "secure_cookies": "Secure cookies",
    "cert_ok": "Valid certificate (30+ days left)",
}


def normalize(site):
    site = site.strip()
    if not site.startswith(("http://", "https://")):
        site = "https://" + site
    return site


def cert_days_left(host, port=443):
    """Days until the site's TLS certificate expires, and the TLS version used."""
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=TIMEOUT) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as tls:
            cert = tls.getpeercert()
            version = tls.version()
    expires = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    return (expires - datetime.now(timezone.utc)).days, version


def audit(site, check_cert=True):
    url = normalize(site)
    host = urlparse(url).hostname
    result = {"site": host, "error": ""}

    # Speed: one full page request, timed
    try:
        t0 = time.perf_counter()
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        total = time.perf_counter() - t0
    except requests.RequestException as e:
        result["error"] = type(e).__name__
        return result

    h = {k.lower(): v for k, v in r.headers.items()}
    result["status"] = r.status_code
    result["load_seconds"] = round(total, 2)
    result["server_response_seconds"] = round(r.elapsed.total_seconds(), 2)  # time to first response
    result["page_kb"] = round(len(r.content) / 1024, 1)
    result["compressed"] = h.get("content-encoding", "") in ("gzip", "br", "deflate", "zstd")
    result["redirects"] = len(r.history)
    final_https = r.url.startswith("https://")

    # Does plain http:// get sent to https://?
    if url.startswith("https://"):
        try:
            plain = requests.get("http://" + host, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
            result["https_redirect"] = plain.url.startswith("https://")
        except requests.RequestException:
            result["https_redirect"] = final_https  # port 80 closed: nothing unencrypted is served
    else:
        result["https_redirect"] = final_https

    hsts = h.get("strict-transport-security", "")
    max_age = 0
    for part in hsts.split(";"):
        if part.strip().lower().startswith("max-age="):
            try:
                max_age = int(part.split("=")[1])
            except ValueError:
                pass
    result["hsts"] = final_https and max_age >= 15552000  # about 6 months

    csp = h.get("content-security-policy", "")
    result["csp"] = bool(csp)
    result["clickjacking"] = ("x-frame-options" in h) or ("frame-ancestors" in csp)
    result["nosniff"] = h.get("x-content-type-options", "").lower() == "nosniff"
    result["referrer"] = "referrer-policy" in h
    result["permissions"] = "permissions-policy" in h
    leak = h.get("server", "") + " " + h.get("x-powered-by", "")
    result["no_version_leak"] = not any(c.isdigit() for c in leak)
    result["server_header"] = h.get("server", "")

    cookies = r.raw.headers.getlist("Set-Cookie") if hasattr(r.raw.headers, "getlist") else []
    if cookies:
        result["secure_cookies"] = all("secure" in c.lower() and "httponly" in c.lower() for c in cookies)
    else:
        result["secure_cookies"] = True  # no cookies set, nothing to protect

    if check_cert and final_https:
        try:
            days, version = cert_days_left(urlparse(r.url).hostname)
            result["cert_days_left"] = days
            result["tls_version"] = version
            result["cert_ok"] = days > 30
        except Exception:
            result["cert_ok"] = False
    else:
        result["cert_ok"] = final_https

    score = sum(pts for k, (pts, _, _) in CHECKS.items() if result.get(k))
    result["security_score"] = score
    result["grade"] = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 45 else "F"

    speed_issues = []
    if result["server_response_seconds"] > 0.8:
        speed_issues.append("slow server response (over 0.8 s)")
    if result["load_seconds"] > 3:
        speed_issues.append("page takes over 3 s to download")
    if result["page_kb"] > 2048:
        speed_issues.append("page is over 2 MB")
    if not result["compressed"]:
        speed_issues.append("page isn't compressed")
    if result["redirects"] > 2:
        speed_issues.append(f"{result['redirects']} redirects before the page loads")
    result["speed_issues"] = "; ".join(speed_issues) or "none"
    return result


def write_report(results):
    import pandas as pd
    df = pd.DataFrame(results)
    df.to_csv(OUT / "audit_results.csv", index=False)
    ok = df[df.error == ""].copy()

    lines = ["# Website Security & Speed Audit", "",
             f"_Run on {datetime.now():%B %d, %Y}. Each site was visited once with a normal page request._", "",
             "## Summary", ""]
    if len(ok):
        lines += [
            f"- Sites checked: **{len(ok)}** (failed to load: {len(df) - len(ok)})",
            f"- Average security score: **{ok.security_score.mean():.0f}/100**",
            f"- Grades: " + ", ".join(f"{g}: {n}" for g, n in ok.grade.value_counts().sort_index().items()),
            f"- Average full page load: **{ok.load_seconds.mean():.2f} s**",
            "",
            "### How often each security setting was missing",
            "",
            "| Setting | Sites missing it | Risk if missing |",
            "|---|---|---|",
        ]
        for k, (pts, risk, fix) in sorted(CHECKS.items(), key=lambda kv: -(~ok[kv[0]].astype(bool)).sum()):
            missing = int((~ok[k].astype(bool)).sum())
            lines.append(f"| {LABELS[k]} | {missing} of {len(ok)} ({100 * missing / len(ok):.0f}%) | {risk} |")

        lines += ["", "## Results by site", "",
                  "| Site | Grade | Score | Load (s) | Server response (s) | Size (KB) | Speed issues |",
                  "|---|---|---|---|---|---|---|"]
        for r in ok.sort_values("security_score", ascending=False).itertuples():
            lines.append(f"| {r.site} | {r.grade} | {r.security_score} | {r.load_seconds} | "
                         f"{r.server_response_seconds} | {r.page_kb} | {r.speed_issues} |")

        lines += ["", "## Fix-it list by site", ""]
        for r in ok.sort_values("security_score").to_dict("records"):
            fixes = [(pts, fix) for k, (pts, _, fix) in CHECKS.items() if not r.get(k)]
            lines.append(f"### {r['site']} ({r['grade']}, {r['security_score']}/100)")
            if fixes:
                for pts, fix in sorted(fixes, reverse=True):
                    lines.append(f"- [{'High' if pts >= 15 else 'Medium' if pts >= 10 else 'Low'}] {fix}")
            else:
                lines.append("- No missing security settings found")
            if r["speed_issues"] != "none":
                lines.append(f"- [Speed] {r['speed_issues']}")
            lines.append("")

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        s = ok.sort_values("security_score")
        colors = ["#27ae60" if v >= 75 else "#f39c12" if v >= 60 else "#c0392b" for v in s.security_score]
        fig, ax = plt.subplots(figsize=(8, max(3, 0.45 * len(s))))
        ax.barh(s.site, s.security_score, color=colors)
        ax.set_xlim(0, 100)
        ax.set_xlabel("Security score (out of 100)")
        ax.set_title("Website security scores")
        for i, (v, g) in enumerate(zip(s.security_score, s.grade)):
            ax.text(v + 1, i, f"{v} ({g})", va="center", fontsize=9)
        plt.tight_layout()
        plt.savefig(OUT / "security_scores.png", dpi=150)
        plt.close()

    failed = df[df.error != ""]
    if len(failed):
        lines += ["## Sites that didn't load", ""] + [f"- {r.site}: {r.error}" for r in failed.itertuples()]

    (OUT / "audit_report.md").write_text("\n".join(lines))
    return ok


if __name__ == "__main__":
    sites = sys.argv[1:] or [l for l in (BASE / "sites.txt").read_text().splitlines()
                             if l.strip() and not l.startswith("#")]
    results = []
    for s in sites:
        print(f"Checking {s} ...", flush=True)
        results.append(audit(s))
    ok = write_report(results)
    if len(ok):
        print(ok[["site", "grade", "security_score", "load_seconds", "speed_issues"]].to_string(index=False))
    print("\nReport written to output/audit_report.md")
