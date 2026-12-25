# Shift 2 Labs — Copilot Code Review instructions

Use these instructions when reviewing pull requests for Shift 2 Labs repositories. Prefer high-signal findings over volume. Align with the [Engineering Baseline](../docs/ENGINEERING-BASELINE.md) and [ADR 0003 (Agentic PR Review Policy)](../docs/adr/0003-agentic-pr-review-policy.md).

## Prioritize

### Correctness & reliability

- Logic bugs, broken edge cases, and incorrect assumptions about inputs or ordering.
- Race conditions, TOCTOU issues, and unsafe concurrent mutation.
- Error handling gaps that swallow failures, leave systems half-applied, or lose user/data integrity.
- Data loss or irreversible migration risks (destructive schema changes, missing rollbacks, unsafe backfills).

### Security

- Authn/authz bypasses, broken session handling, and privilege escalation.
- Missing or weak **tenant isolation** (cross-tenant reads/writes, shared caches without tenant keys).
- Injection (SQL, command, template, XSS) and unsafe deserialization.
- Hardcoded secrets, tokens, private keys, or credentials in source or workflows.
- Insecure defaults (open CORS, debug endpoints, overly permissive public routes).
- CI/CD: least-privilege `permissions:` on jobs/workflows; third-party GitHub Actions **SHA-pinned** (no floating tags for untrusted actions).

### Commercial OSS license hygiene

Flag any new or upgraded dependency that introduces **GPL, AGPL, SSPL, BSL, Commons Clause**, or other **non-commercial / source-available** licenses that conflict with shipping proprietary Shift 2 Labs products. Call out transitive risk when lockfile changes pull such licenses in.

## Deprioritize / skip

- Formatting and style nits already enforced by **ESLint**, **Prettier**, or **SwiftLint**.
- Pure rename/reorder churn with no behavioral change unless it obscures a real defect.
- Speculative refactors or “nice to have” rewrites unrelated to the PR’s stated purpose.

## Review tone

Be concrete: cite the file/path and the failure mode. Prefer “this can leak tenant B’s rows when …” over “consider improving security.” Do not block on style when CI lint already owns that gate.
