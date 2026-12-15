"""
SSH Brute-Force Login Detector
------------------------------
Reads a real OpenSSH server log, finds IP addresses that are trying to guess
passwords, rates how serious each one is, and writes an incident report.

Run:  python detect.py
Data: data/OpenSSH_2k.log  (real server log from the Loghub project, see README)
"""

import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).parent
LOG_FILE = BASE / "data" / "OpenSSH_2k.log"
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

# Detection rule (a common industry starting point, similar to fail2ban's defaults):
# 10 or more failed logins from one IP inside any 10-minute window = brute-force attack.
WINDOW = timedelta(minutes=10)
THRESHOLD = 10
YEAR = 2015  # the log has no year; any fixed year works for time math

# ---------------------------------------------------------------------------
# 1. Parse each log line into an event
# ---------------------------------------------------------------------------
LINE = re.compile(r"^(\w{3}\s+\d+ \d\d:\d\d:\d\d) \S+ sshd\[\d+\]: (.*)$")
FAILED = re.compile(r"Failed (?:password|none) for (invalid user )?(.*?) from (\d+\.\d+\.\d+\.\d+)")
REPEAT = re.compile(r"message repeated (\d+) times: \[ Failed password for (invalid user )?(.*?) from (\d+\.\d+\.\d+\.\d+)")
ACCEPTED = re.compile(r"Accepted \w+ for (\S+) from (\d+\.\d+\.\d+\.\d+)")
BREAKIN = re.compile(r"POSSIBLE BREAK-IN ATTEMPT")
BREAKIN_IP = re.compile(r"\[(\d+\.\d+\.\d+\.\d+)\]")

events = []          # one row per failed or successful login
breakin_ips = set()  # IPs whose hostname didn't match (a classic warning sign)
total_lines = 0

for raw in LOG_FILE.read_text().splitlines():
    total_lines += 1
    m = LINE.match(raw)
    if not m:
        continue
    ts = datetime.strptime(f"{YEAR} {m.group(1)}", "%Y %b %d %H:%M:%S")
    msg = m.group(2)

    if (r := REPEAT.search(msg)):
        count, invalid, user, ip = int(r.group(1)), bool(r.group(2)), r.group(3).strip(), r.group(4)
        events += [dict(time=ts, ip=ip, user=user, invalid_user=invalid, result="failed")] * count
    elif (f := FAILED.search(msg)):
        events.append(dict(time=ts, ip=f.group(3), user=f.group(2).strip(),
                           invalid_user=bool(f.group(1)), result="failed"))
    elif (a := ACCEPTED.search(msg)):
        events.append(dict(time=ts, ip=a.group(2), user=a.group(1), invalid_user=False, result="success"))
    if BREAKIN.search(msg) and (b := BREAKIN_IP.search(msg)):
        breakin_ips.add(b.group(1))

df = pd.DataFrame(events)
failed = df[df.result == "failed"]
success = df[df.result == "success"]

# ---------------------------------------------------------------------------
# 2. Find the busiest 10-minute window for every IP (sliding window)
# ---------------------------------------------------------------------------
def peak_in_window(times):
    times = sorted(times)
    best, start = 0, 0
    for end in range(len(times)):
        while times[end] - times[start] > WINDOW:
            start += 1
        best = max(best, end - start + 1)
    return best

rows = []
for ip, g in failed.groupby("ip"):
    peak = peak_in_window(list(g.time))
    users = g.user.nunique()
    succeeded = ip in set(success.ip)
    if succeeded:
        severity = "Critical"          # guessing followed by a successful login
    elif peak >= THRESHOLD * 5:
        severity = "High"
    elif peak >= THRESHOLD:
        severity = "Medium"
    else:
        severity = "Low"
    # If most attempts hit one account, it's password guessing against that account.
    # If attempts are spread over many accounts, it's password spraying.
    top_user_share = g.user.value_counts(normalize=True).iloc[0]
    if peak >= THRESHOLD:
        technique = "T1110.001 Password Guessing" if top_user_share >= 0.5 else "T1110.003 Password Spraying"
    else:
        technique = "-"
    rows.append(dict(
        ip=ip,
        failed_attempts=len(g),
        peak_attempts_10min=peak,
        usernames_tried=users,
        top_username_share=round(top_user_share, 2),
        tried_root=bool((g.user == "root").any()),
        invalid_usernames=int(g.invalid_user.sum()),
        first_seen=g.time.min().strftime("%b %d %H:%M:%S"),
        last_seen=g.time.max().strftime("%b %d %H:%M:%S"),
        hostname_mismatch_warning=ip in breakin_ips,
        successful_login=succeeded,
        flagged_brute_force=peak >= THRESHOLD,
        severity=severity,
        mitre_attack=technique,
    ))

ips = pd.DataFrame(rows).sort_values(["flagged_brute_force", "failed_attempts"], ascending=False)
ips.to_csv(OUT / "ip_summary.csv", index=False)
flagged = ips[ips.flagged_brute_force]

# ---------------------------------------------------------------------------
# 3. Charts
# ---------------------------------------------------------------------------
top = ips.head(10).iloc[::-1]
colors = ["#c0392b" if f else "#7f8c8d" for f in top.flagged_brute_force]
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.barh(top.ip, top.failed_attempts, color=colors)
ax.set_xlabel("Failed login attempts")
ax.set_title("Top 10 IP addresses by failed SSH logins (red = flagged as brute force)")
for i, v in enumerate(top.failed_attempts):
    ax.text(v + 2, i, str(v), va="center", fontsize=9)
plt.tight_layout()
plt.savefig(OUT / "top_attacking_ips.png", dpi=150)
plt.close()

per_min = failed.set_index("time").resample("5min").size()
fig, ax = plt.subplots(figsize=(8, 3.5))
ax.plot(per_min.index, per_min.values, color="#2c3e50")
ax.set_ylabel("Failed logins per 5 min")
ax.set_title("Failed SSH logins over time")
fig.autofmt_xdate()
plt.tight_layout()
plt.savefig(OUT / "failed_logins_over_time.png", dpi=150)
plt.close()

# ---------------------------------------------------------------------------
# 4. Incident report
# ---------------------------------------------------------------------------
top_users = failed.user.value_counts().head(10)
pct_flagged = 100 * flagged.failed_attempts.sum() / len(failed)
start, end = df.time.min(), df.time.max()
hours = (end - start).total_seconds() / 3600

lines = [
    "# Incident Report: SSH Brute-Force Activity",
    "",
    "## Summary",
    f"- Log reviewed: {total_lines:,} lines from one Linux server's SSH service, "
    f"{start:%b %d %H:%M} to {end:%H:%M} (about {hours:.1f} hours)",
    f"- Failed login attempts: **{len(failed):,}** from **{failed.ip.nunique()}** IP addresses",
    f"- Successful logins: **{len(success)}**",
    f"- IP addresses flagged as brute-force attacks (>= {THRESHOLD} failures in {int(WINDOW.total_seconds()//60)} minutes): "
    f"**{len(flagged)}**, responsible for **{pct_flagged:.0f}%** of all failed attempts",
    f"- Attempts aimed at the `root` (administrator) account: **{(failed.user == 'root').sum():,}** "
    f"({100 * (failed.user == 'root').mean():.0f}% of failures)",
    "",
    "## Flagged IP addresses",
    "",
    "| IP address | Failed attempts | Peak in 10 min | Usernames tried | Severity | MITRE ATT&CK |",
    "|---|---|---|---|---|---|",
]
for r in flagged.itertuples():
    lines.append(f"| {r.ip} | {r.failed_attempts} | {r.peak_attempts_10min} | {r.usernames_tried} | "
                 f"{r.severity} | {r.mitre_attack} |")

lines += ["", "## Most-targeted usernames", "", "| Username | Failed attempts |", "|---|---|"]
for u, c in top_users.items():
    lines.append(f"| {u} | {c} |")

lines += ["", "## Successful logins"]
if len(success):
    for r in success.itertuples():
        came_from_attacker = r.ip in set(failed.ip)
        lines.append(f"- {r.time:%b %d %H:%M:%S}: user `{r.user}` from {r.ip} - "
                     + ("**came from an IP that also failed logins; investigate**" if came_from_attacker
                        else "no failed attempts from this IP in the log, so it looks like normal use"))
else:
    lines.append("- None")

lines += [
    "",
    "## Recommendations",
    "1. **Block the flagged IP addresses** at the firewall and turn on automatic blocking (for example fail2ban) "
    f"using the same rule: {THRESHOLD} failures in {int(WINDOW.total_seconds()//60)} minutes.",
    "2. **Turn off password logins for SSH and require SSH keys**, which removes password guessing as an option.",
    "3. **Block direct `root` logins** (`PermitRootLogin no`), since root was the most-targeted account.",
    "4. **Add multi-factor authentication** for any account that still needs a password.",
    "5. **Send these logs to a central monitoring tool (SIEM)** with an alert on the detection rule, "
    "so attacks are caught in real time instead of after the fact.",
    "",
    "_Generated by detect.py. Charts: top_attacking_ips.png, failed_logins_over_time.png. Full per-IP data: ip_summary.csv._",
]
(OUT / "incident_report.md").write_text("\n".join(lines))

print(f"Lines read:              {total_lines:,}")
print(f"Failed logins:           {len(failed):,} from {failed.ip.nunique()} IPs")
print(f"Successful logins:       {len(success)}")
print(f"Flagged brute-force IPs: {len(flagged)} ({pct_flagged:.0f}% of failed attempts)")
print(f"Root-targeted failures:  {(failed.user == 'root').sum():,}")
print(flagged[["ip", "failed_attempts", "peak_attempts_10min", "usernames_tried", "severity", "mitre_attack"]].to_string(index=False))
print("Reports written to", OUT)
