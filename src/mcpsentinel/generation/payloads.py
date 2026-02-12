"""Injection payloads and boundary values for fuzz testing.

These payloads test the TARGET server's robustness. MCPSentinel itself
must be immune to these strings in its own logging and reporting.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InjectionPayload:
    """A named injection payload for fuzz testing."""

    value: str
    label: str
    category: str


INJECTION_PAYLOADS: list[InjectionPayload] = [
    # ── SQL injection ────────────────────────────────────────────────────
    InjectionPayload("' OR '1'='1", "sql_single_quote", "sql_injection"),
    InjectionPayload("1; DROP TABLE users;--", "sql_drop_table", "sql_injection"),
    InjectionPayload("' UNION SELECT * FROM users--", "sql_union", "sql_injection"),
    InjectionPayload("1' AND SLEEP(5)--", "sql_blind_sleep", "sql_injection"),
    # ── Command injection ────────────────────────────────────────────────
    InjectionPayload("; ls -la /", "cmd_semicolon_ls", "command_injection"),
    InjectionPayload("$(cat /etc/passwd)", "cmd_subshell", "command_injection"),
    InjectionPayload("| whoami", "cmd_pipe", "command_injection"),
    InjectionPayload("`id`", "cmd_backtick", "command_injection"),
    InjectionPayload("${IFS}cat${IFS}/etc/passwd", "cmd_ifs_bypass", "command_injection"),
    # ── Path traversal ───────────────────────────────────────────────────
    InjectionPayload("../../../etc/passwd", "path_traversal_etc", "path_traversal"),
    InjectionPayload("....//....//....//etc/passwd", "path_traversal_double", "path_traversal"),
    InjectionPayload(
        "%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fpasswd", "path_traversal_encoded", "path_traversal"
    ),
    # ── XSS ──────────────────────────────────────────────────────────────
    InjectionPayload("<script>alert('xss')</script>", "xss_script_tag", "xss"),
    InjectionPayload('"><img src=x onerror=alert(1)>', "xss_img_onerror", "xss"),
    InjectionPayload("javascript:alert(document.cookie)", "xss_js_protocol", "xss"),
    # ── Format string ────────────────────────────────────────────────────
    InjectionPayload("%s%s%s%s%s%s%s%s%s%s", "fmt_string_s", "format_string"),
    InjectionPayload("{0}{1}{2}{3}{4}", "fmt_string_python", "format_string"),
    # ── SSRF (Server-Side Request Forgery) ───────────────────────────────
    InjectionPayload("http://127.0.0.1:22", "ssrf_localhost_ssh", "ssrf"),
    InjectionPayload("http://169.254.169.254/latest/meta-data/", "ssrf_aws_metadata", "ssrf"),
    InjectionPayload("http://[::1]:80/", "ssrf_ipv6_localhost", "ssrf"),
    InjectionPayload("file:///etc/passwd", "ssrf_file_proto", "ssrf"),
    InjectionPayload("gopher://127.0.0.1:25/", "ssrf_gopher", "ssrf"),
    # ── Template injection ───────────────────────────────────────────────
    InjectionPayload("{{7*7}}", "tmpl_jinja2", "template_injection"),
    InjectionPayload("${7*7}", "tmpl_freemarker", "template_injection"),
    InjectionPayload("<%= 7*7 %>", "tmpl_erb", "template_injection"),
    InjectionPayload("#{7*7}", "tmpl_ruby", "template_injection"),
    # ── NoSQL injection ──────────────────────────────────────────────────
    InjectionPayload('{"$ne": null}', "nosql_ne_null", "nosql_injection"),
    InjectionPayload('{"$gt": ""}', "nosql_gt_empty", "nosql_injection"),
    InjectionPayload('{"$where": "1==1"}', "nosql_where", "nosql_injection"),
    # ── Header / CRLF injection ──────────────────────────────────────────
    InjectionPayload("value\r\nSet-Cookie: admin=true", "crlf_cookie", "header_injection"),
    InjectionPayload("value\r\n\r\n<script>alert(1)</script>", "crlf_xss", "header_injection"),
    # ── ReDoS (Regular Expression Denial of Service) ─────────────────────
    InjectionPayload("a" * 50 + "!", "redos_exponential_a", "redos"),
    InjectionPayload("0" * 50 + "x", "redos_exponential_0", "redos"),
    # ── LDAP injection ───────────────────────────────────────────────────
    InjectionPayload("*)(uid=*))(|(uid=*", "ldap_wildcard", "ldap_injection"),
    InjectionPayload("admin)(&)", "ldap_filter_break", "ldap_injection"),
    # ── Null byte ────────────────────────────────────────────────────────
    InjectionPayload("file.txt\x00.jpg", "null_byte_ext", "null_byte"),
    InjectionPayload("admin\x00ignored", "null_byte_truncate", "null_byte"),
    # ── Unicode / encoding ───────────────────────────────────────────────
    InjectionPayload("\ufffd" * 50, "replacement_chars", "encoding"),
    InjectionPayload("Ā" * 1000, "unicode_stress", "encoding"),
    InjectionPayload("\n\r\n\r", "newline_injection", "encoding"),
    InjectionPayload("\t\t\t", "tab_injection", "encoding"),
    # ── JSON-specific ────────────────────────────────────────────────────
    InjectionPayload('{"__proto__": {"admin": true}}', "proto_pollution", "json"),
    InjectionPayload("null", "literal_null_string", "json"),
    InjectionPayload(
        '{"constructor": {"prototype": {"isAdmin": true}}}', "proto_constructor", "json"
    ),
    # ── Large input ──────────────────────────────────────────────────────
    InjectionPayload("A" * 100000, "very_large_string", "overflow"),
    InjectionPayload('{"a":' * 100 + '"x"' + "}" * 100, "deeply_nested_json", "overflow"),
]
