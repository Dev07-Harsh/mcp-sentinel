# Changelog

All notable changes to MCPSentinel will be documented in this file.

This project follows [Semantic Versioning](https://semver.org/).

---

## [0.1.0] - 2026-02-12

### Added

- **Core testing pipeline**: connect → discover → generate → execute → check → report
- **Schema mode**: validates tools against their declared JSON schemas
  - Valid minimal/full inputs, missing required fields, type mismatches
  - Enum boundary testing, min/max constraint validation
  - Format-aware value generation (uuid, date-time, email, uri, ipv4, etc.)
  - Response time threshold checks (>5s warning)
- **Fuzz mode**: adversarial input testing for robustness
  - 45 injection payloads across 15 categories (SQL, XSS, command injection, SSRF, template injection, NoSQL, path traversal, CRLF, ReDoS, LDAP, null byte, encoding, format string, JSON, overflow)
  - Type mismatch, boundary violation, null injection, empty value, extra fields
  - Exclusive boundary handling (exclusiveMinimum / exclusiveMaximum)
- **4 report formats**: rich terminal, self-contained HTML (dark/light theme), JSON, JUnit XML
- **Auto-detected transport**: pass a command (stdio), URL (SSE), or HTTP endpoint (streamable-http)
- **`--retry-failed`**: re-run only previously failed test cases
- **`--watch` / `-w`**: file watcher mode — re-runs tests on source changes
- **`--watch-path`**: custom directory to watch for changes
- **`--version` / `-V`**: show version and exit
- **`mcpsentinel discover`**: list all tools on a server with parameter details
- **`mcpsentinel init`**: generate a default `mcpsentinel.toml` config file
- **Tool filtering**: `--tools` and `--exclude` glob patterns
- **Reproducible fuzz runs**: `--fuzz-seed` for deterministic test generation
- **TOML configuration**: persistent settings for CI/CD pipelines
- **Timestamped report files**: each run creates new files, never overwrites
- **Extensible architecture**: pluggable generators (`BaseGenerator`), checkers (`BaseChecker`), reporters (`BaseReporter`)
- **PEP 561 typed package**: `py.typed` marker for mypy support
- **Streamable HTTP transport**: support for the MCP streamable-http protocol alongside stdio and SSE

### Security

- Safe command parsing via `shlex.split()` (prevents shell injection)
- Adversarial payload library for testing server-side input validation
