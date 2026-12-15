# Website Security & Speed Audit

_Run on December 15, 2026. Each site was visited once with a normal page request._

## Summary

- Sites graded: **2** (couldn't be graded: 0)
- Average security score: **32/100**
- Grades: C: 1, F: 1
- Average full page load: **0.00 s**

### How often each security setting was missing

| Setting | Sites missing it | Risk if missing |
|---|---|---|
| HTTP redirects to HTTPS | 2 of 2 (100%) | Visitors who type the address without https can be sent an unencrypted page |
| HSTS (force HTTPS) | 2 of 2 (100%) | Browsers aren't told to always use HTTPS, so connections can be downgraded |
| Valid certificate (30+ days left) | 2 of 2 (100%) | The security certificate expires within 30 days |
| Content-Security-Policy | 1 of 2 (50%) | No Content-Security-Policy, so injected scripts (cross-site scripting) are easier to run |
| Clickjacking protection | 1 of 2 (50%) | The site can be loaded inside another site's frame to trick users into clicking |
| X-Content-Type-Options | 1 of 2 (50%) | Browsers may guess file types, which attackers can abuse |
| Referrer-Policy | 1 of 2 (50%) | Full page addresses (which can include private details) leak to other sites |
| Permissions-Policy | 1 of 2 (50%) | No limits on browser features like camera, microphone, or location |
| Hides server version | 1 of 2 (50%) | The server announces its software version, helping attackers find known flaws |
| Secure cookies | 1 of 2 (50%) | Cookies can be read by scripts or sent over unencrypted connections |

## Results by site

| Site | Grade | Score | Load (s) | Server response (s) | Size (KB) | Speed issues |
|---|---|---|---|---|---|---|
| 127.0.0.1 | C | 65 | 0.0 | 0.0 | 11.7 | none |
| 127.0.0.1 | F | 0 | 0.0 | 0.0 | 11.7 | page isn't compressed |

## Fix-it list by site

### 127.0.0.1 (F, 0/100)
- [High] Redirect every http:// request to https://
- [High] Add a Strict-Transport-Security header (max-age of at least 6 months)
- [High] Add a Content-Security-Policy header that lists the allowed script sources
- [Medium] Set the Secure and HttpOnly flags on every cookie
- [Medium] Remove version numbers from the Server and X-Powered-By headers
- [Medium] Add X-Frame-Options: DENY (or CSP frame-ancestors 'none')
- [Medium] Add X-Content-Type-Options: nosniff
- [Low] Renew the certificate and turn on automatic renewal
- [Low] Add a Permissions-Policy header that turns off unused features
- [Low] Add Referrer-Policy: strict-origin-when-cross-origin
- [Speed] page isn't compressed

### 127.0.0.1 (C, 65/100)
- [High] Redirect every http:// request to https://
- [High] Add a Strict-Transport-Security header (max-age of at least 6 months)
- [Low] Renew the certificate and turn on automatic renewal
