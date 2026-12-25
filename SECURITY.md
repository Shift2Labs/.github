# Security Policy

Shift 2 Labs takes security reports seriously. Please help us keep our users and systems safe by disclosing vulnerabilities privately.

## Reporting a vulnerability

**Do not** open a public GitHub issue for security vulnerabilities.

Use **GitHub Private Vulnerability Reporting** (Security Advisories) on the affected repository:

1. Open the repository that contains the vulnerable code.
2. Go to **Security → Advisories → Report a vulnerability** (or **New draft security advisory** if you are a maintainer).
3. Include:
   - Affected repo, package, or binary (and version / commit if known)
   - Impact and attack scenario
   - Steps to reproduce or a proof of concept
   - Any suggested remediation

If Private Vulnerability Reporting is unavailable on that repo, contact the maintainers through a private channel you already share with Shift 2 Labs, and request that an advisory be opened.

## Response targets

| Stage | Target |
|-------|--------|
| Initial acknowledgement | Within **3 business days** |
| Triage (severity / severity) | Within **7 business days** of acknowledgement |
| Fix or mitigation plan for accepted high/critical issues | Communicated as soon as practical; we aim to ship or mitigate promptly relative to severity and blast radius |

We may ask for clarification, request a coordinated disclosure date, and credit reporters who wish to be named once an advisory is published.

## Scope

In scope: vulnerabilities in Shift 2 Labs–owned repositories, published packages, and production services operated by Shift 2 Labs.

Out of scope (unless they demonstrate a novel impact on Shift 2 Labs systems): social engineering, physical attacks, denial-of-service volume testing against production without prior approval, and issues in third-party dependencies that are already publicly fixed (still welcome as Dependabot-style dependency reports via normal PRs).

## Safe harbor

We will not pursue legal action against researchers who:

- Make a good-faith effort to avoid privacy violations, data destruction, and service disruption
- Report promptly through private channels
- Do not exploit the issue beyond what is needed to demonstrate it
