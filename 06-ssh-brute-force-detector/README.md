# SSH Brute-Force Login Detector

**Tools:** Python, pandas, matplotlib, regular expressions, MITRE ATT&CK
**Data:** 2,000 lines of a real Linux server's SSH log (OpenSSH sample from the public [Loghub](https://github.com/logpai/loghub) research dataset)

## The problem
Any server open to the internet gets hit by bots trying to guess passwords. The attempts are buried in thousands of log lines, so a small IT team can't tell by eye **which IP addresses are real attacks, which accounts are being targeted, or whether anyone actually got in**.

## What I built
A Python script that reads the raw server log and turns it into an incident report a manager can act on:

1. **Parses each log line** with regular expressions to pull out the time, IP address, username, and whether the login failed or succeeded.
2. **Applies a detection rule:** 10 or more failed logins from one IP within any 10-minute window = brute-force attack. This is a common starting threshold, similar to the default in the blocking tool fail2ban.
3. **Rates severity:** Critical if the IP later logged in successfully, High at 50+ attempts in 10 minutes, Medium at 10+.
4. **Maps each attack to MITRE ATT&CK**, the industry's standard list of attacker techniques:
   - **T1110.001 Password Guessing** – most attempts hit one account
   - **T1110.003 Password Spraying** – attempts are spread across many accounts
5. **Checks every successful login** to see if it came from an attacking IP.
6. **Writes the results:** a per-IP spreadsheet, two charts, and an incident report with recommendations.

## Results
- **532 failed logins from 24 IP addresses** in about 4 hours, versus only **1 successful login**
- **6 IP addresses flagged as brute-force attacks**, responsible for **89%** of all failed attempts
- One IP made **286 attempts, 279 of them within 10 minutes**, almost all against `root`
- **71% of failed attempts targeted `root`**, the server's administrator account
- The one successful login came from an IP with no failed attempts, so **no sign of a breach**

![Top attacking IPs](output/top_attacking_ips.png)

## Recommendations (from the report)
1. Block the flagged IPs and turn on automatic blocking with the same rule
2. Turn off password logins for SSH and require SSH keys
3. Block direct `root` logins
4. Add multi-factor authentication where passwords are still needed
5. Send logs to a central monitoring tool (SIEM) with this rule as a live alert

## Files
| File | What it is |
|---|---|
| `detect.py` | The detection script |
| `data/OpenSSH_2k.log` | The raw server log |
| `output/incident_report.md` | The incident report |
| `output/ip_summary.csv` | One row per IP with attempts, usernames tried, severity, and MITRE technique |
| `output/*.png` | Charts |

## Run it
```
pip install pandas matplotlib
python detect.py
```

## What I'd add next
- Run it on the full 28-day log (655,000+ lines) and compare thresholds
- Look up each IP's country and known-bad reputation
- Turn the rule into a live alert in a SIEM such as Splunk or Microsoft Sentinel

**Data source:** Zhu et al., *Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics*, IEEE ISSRE 2023.
