# Security Policy — Clobr Charts (`v1.0.1`)

**Made by Clobr** &middot; Copyright (c) 2026 **Clobr Contributors**

## Supported Versions

| Version | Supported |
| --- | --- |
| `1.0.1` | Yes (Active Hardened Release) |
| `< 1.0.1` | Upgrade to `1.0.1` |

## Security Architecture Highlights

- **Strict `127.0.0.1` Loopback & Anti-DNS-Rebinding Protection**: Rejects non-loopback `--host` binds and non-loopback OAuth2 callback URIs, enforces `Host` (`127.0.0.1` / `localhost`) and `Origin` headers, and requires per-session cryptographic `X-Clobr-CSRF` tokens on all mutating API routes.
- **Single-Use OAuth2 `state` Nonces & One-Shot Callback Shutdown**: Generates cryptographic `state` nonces per authorization flow and closes the temporary OAuth2 callback socket immediately after code capture.
- **Owner-Only Local Secret Storage**: Stores BYO Schwab API credentials in `~/.clobr_charts/schwab_config.json` with `0700`/`0600` POSIX permissions and Windows `icacls` owner-only ACL + optional DPAPI sealing.

## Reporting a Vulnerability

Please **do not open public GitHub issues** for suspected security, cryptographic, or isolation vulnerabilities.

Report vulnerabilities privately through either official channel:
1. **GitHub Private Vulnerability Reporting**: `https://github.com/Clobrlm/charts/security/advisories/new`
2. **Clobr Security Disclosure Portal**: `https://clobrlm.com/security`

Include reproduction steps, affected version/commit SHA, and platform details. We acknowledge verified reports within 48 hours and coordinate patched releases and advisories with credit to reporters.
