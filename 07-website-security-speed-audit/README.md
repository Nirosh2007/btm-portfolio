# Website Security & Speed Audit Tool

**Tools:** Python, requests, pandas, matplotlib, pytest, HTTP security headers, TLS certificates

## The problem
Most organizations don't know whether their public website is missing basic security settings, or why it loads slowly, until something goes wrong. Paid scanners and consultants cost money, and their reports are often too technical for the managers who decide what gets fixed.

## What I built
A Python tool that visits each website on a list **once**, using a normal page request just like a browser, and produces a graded, plain-English fix-it report.

**Security checks (100 points total)**
| Check | Points | Why it matters |
|---|---|---|
| HTTP redirects to HTTPS | 15 | Visitors shouldn't ever get an unencrypted page |
| HSTS (Strict-Transport-Security) | 15 | Tells browsers to always use HTTPS |
| Content-Security-Policy | 15 | Makes injected scripts (cross-site scripting) much harder |
| Clickjacking protection | 10 | Stops the site being hidden inside another site's frame |
| X-Content-Type-Options | 10 | Stops browsers guessing file types |
| Hides server version | 10 | Doesn't advertise software versions to attackers |
| Secure cookies | 10 | Cookies use the Secure and HttpOnly flags |
| Referrer-Policy | 5 | Limits what page addresses leak to other sites |
| Permissions-Policy | 5 | Turns off browser features the site doesn't use |
| Valid certificate (30+ days left) | 5 | Avoids "Not secure" warnings from an expired certificate |

Grades: A (90+), B (75+), C (60+), D (45+), F (below 45).

**Speed checks:** server response time, full download time, page size, compression, and number of redirects.

**Output:** a report ranking each site's fixes as High, Medium or Low priority, a spreadsheet of every result, and a chart of scores.

## Testing
`test_audit.py` starts two fake websites on your own computer, one with every security setting and one with none, and confirms the tool grades both correctly. It also checks that unreachable sites are reported instead of crashing the tool.

## Results
_Run the tool (below) to fill this in with the latest scan._

## Run it
```
pip install requests pandas matplotlib pytest
python -m pytest test_audit.py      # run the tests
python audit.py                     # scan every site in sites.txt
python audit.py example.com         # or scan specific sites
```
Results are saved to `output/audit_report.md`, `output/audit_results.csv`, and `output/security_scores.png`.

## Responsible use
The tool only reads what any browser receives when it opens a public page. It doesn't try to log in, test for weaknesses, or send unusual traffic. Only scan sites you're allowed to, and share findings privately with the site owner.

## What I'd add next
- Check every page on a site, not just the home page
- Run on a schedule and alert when a score drops
- Add accessibility checks alongside security and speed
