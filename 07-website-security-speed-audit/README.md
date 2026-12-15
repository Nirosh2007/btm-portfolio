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
`test_audit.py` starts fake websites on your own computer (one with every security setting, one with none, and one that blocks requests) and confirms the tool grades each correctly. It also checks that unreachable sites and skipped checks are handled instead of crashing the tool or unfairly lowering a score.

## Results (scan of 10 GTA city and university websites, December 15, 2026)
| Site | Grade | Score |
|---|---|---|
| toronto.ca | A | 90 |
| mississauga.ca | B | 80 |
| ontario.ca | B | 80 |
| richmondhill.ca | B | 80 |
| utoronto.ca | B | 75 |
| brampton.ca | C | 65 |
| torontomu.ca | D | 47 |
| yorku.ca | F | 32 |
| markham.ca | Not graded | Couldn't connect securely (SSL certificate error) |
| vaughan.ca | Not graded | Blocked automated requests (HTTP 403) |

**Key findings**
- **Average score: 69/100**, ranging from an A (90) to an F (32)
- **7 of 8 graded sites had no Permissions-Policy**, and **5 of 8 had no Referrer-Policy**
- **4 of 8 had no Content-Security-Policy**, the main defence against injected scripts and the highest-priority fix
- **2 sites announced their exact web server version** (for example "Apache/2.4.52 (Ubuntu)"), which tells attackers which known flaws to try
- **Every graded site sent visitors to HTTPS**, and every certificate that could be checked had 30+ days left
- **Speed was good across the board:** every site loaded in under 1 second; 1 site wasn't compressing its pages

![Security scores](output/security_scores.png)

Full report with each site's fix-it list: [`output/audit_report.md`](output/audit_report.md)

**Notes on accuracy:** sites that block automated requests or fail the secure connection are reported as "not graded" instead of being scored on an error page. If the certificate check can't connect, that check is skipped rather than counted as a failure, and the score is calculated from the checks that did run.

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
