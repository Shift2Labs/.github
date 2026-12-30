# Architecture Decision Records (ADRs)

ADRs capture significant engineering decisions so future contributors understand *why* the system looks the way it does.

## When to write an ADR

Write an ADR when you:

- Choose (or change) a cross-repo standard, protocol, or contract (CI gates, SBOM format, signing policy, auth model).
- Introduce a dependency or platform that is hard to reverse.
- Accept a deliberate trade-off (e.g. deferring Apple code signing until LLC filing).
- Reject a plausible alternative that others will rediscover.

Skip an ADR for routine bug fixes, refactors with no durable policy change, or decisions already covered by an existing ADR.

## How to write one

1. Copy [`template.md`](template.md) to `NNNN-short-title.md` (next free number, kebab-case title).
2. Fill **Status**, **Date**, **Context**, **Decision**, and **Consequences**.
3. Keep it short — one or two pages. Link out for deep design docs.
4. Open a PR. Reference the ADR from the PR description and from any affected README / baseline docs.
5. When superseded, set Status to `Superseded by NNNN` and leave the file in place.

## Status values

| Status | Meaning |
|--------|---------|
| Proposed | Under discussion |
| Accepted | In force |
| Deprecated | Still true historically; do not start new work from it |
| Superseded by NNNN | Replaced by a newer ADR |

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-engineering-baseline-and-governance.md) | Engineering baseline and governance repository | Accepted |
| [0002](0002-oss-license-compliance-policy.md) | OSS license compliance policy | Accepted |
| [0003](0003-agentic-pr-review-policy.md) | Agentic PR review policy | Accepted |
| [0004](0004-vulnerability-remediation-sla.md) | Vulnerability remediation SLA | Accepted |
| [0005](0005-data-deletion-export-retention.md) | User data deletion, export and retention | Accepted |
