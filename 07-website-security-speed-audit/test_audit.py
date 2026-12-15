"""
Tests for audit.py using two fake websites on this computer:
one with every security header set, and one with none.
Run:  python -m pytest test_audit.py   (or just: python test_audit.py)
"""
import gzip
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import audit

GOOD_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
BODY = b"<html><body>" + b"hello " * 2000 + b"</body></html>"


class Good(BaseHTTPRequestHandler):
    def do_GET(self):
        data = gzip.compress(BODY)
        self.send_response(200)
        for k, v in GOOD_HEADERS.items():
            self.send_header(k, v)
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Set-Cookie", "session=abc; Secure; HttpOnly")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def version_string(self):
        return "nginx"

    def log_message(self, *a):
        pass


class Bad(Good):
    def do_GET(self):
        self.send_response(200)
        self.send_header("X-Powered-By", "PHP/7.2.1")
        self.send_header("Set-Cookie", "session=abc")
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    def version_string(self):
        return "Apache/2.4.29 (Ubuntu)"


class Blocked(Good):
    def do_GET(self):
        self.send_response(403)
        self.send_header("Content-Length", "6")
        self.end_headers()
        self.wfile.write(b"denied")


def serve(handler):
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


def test_good_site_passes_header_checks():
    r = audit.audit(serve(Good), check_cert=False)
    for k in ["csp", "clickjacking", "nosniff", "referrer", "permissions", "no_version_leak", "secure_cookies"]:
        assert r[k], k
    assert r["compressed"]
    assert r["hsts"] is False  # HSTS only counts over HTTPS, and this test server is plain HTTP


def test_bad_site_fails_header_checks():
    r = audit.audit(serve(Bad), check_cert=False)
    for k in ["hsts", "csp", "clickjacking", "nosniff", "referrer", "permissions",
              "no_version_leak", "secure_cookies", "https_redirect", "cert_ok"]:
        assert not r[k], k
    assert not r["compressed"]
    assert r["grade"] == "F"
    assert "isn't compressed" in r["speed_issues"]


def test_unreachable_site_reports_error():
    r = audit.audit("http://127.0.0.1:1", check_cert=False)
    assert r["error"]


def test_blocked_site_is_reported_not_graded():
    r = audit.audit(serve(Blocked), check_cert=False)
    assert "403" in r["error"]
    assert "grade" not in r


def test_unchecked_certificate_is_not_a_failure():
    r = {k: True for k in audit.CHECKS}
    r["cert_ok"] = None
    assert audit.score_result(r)["security_score"] == 100


def test_report_is_written():
    results = [audit.audit(serve(Good), check_cert=False), audit.audit(serve(Bad), check_cert=False)]
    ok = audit.write_report(results)
    assert len(ok) == 2
    assert (audit.OUT / "audit_report.md").exists()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("passed:", name)
