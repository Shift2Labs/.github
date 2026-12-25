# 0003. Agentic PR review policy

- **Status:** Accepted
- **Date:** 2026-12-25
- **Deciders:** Kelly Brownsberger

## Context

Shift 2 Labs ships primarily through coding agents (`@S2L - Anzel - Dev`, `@S2L - Systom - Dev`, Grok Build cloud agents). Builder agents must not grade their own homework: an agent that authored a PR cannot be the sole authority that merges it.

Human review bandwidth is limited and must stay focused on high-risk changes (auth, billing, migrations, governance). Routine, low-risk PRs need an independent automated review path so they can land without consuming Kelly’s attention on every diff.

## Decision

Adopt a **3-layer agentic PR review model**.

### Layer 1 — Deterministic CI (mandatory, free)

Every PR must pass the Engineering Baseline gates before merge:

- Tests, strict linting, and typechecking
- Gitleaks
- Semgrep / CodeQL where the baseline requires them
- CycloneDX 1.5 SBOM + OSS license policy gate ([ADR 0002](0002-oss-license-compliance-policy.md); see [OSS License Compliance](../ENGINEERING-BASELINE.md#oss-license-compliance) and [SBOM](../ENGINEERING-BASELINE.md#sbom-contract-cyclonedx-15-json) in the baseline)

Nothing merges red. CI failure is a hard merge block regardless of review tier.

### Layer 2 — Independent AI code review (GitHub Copilot Code Review)

Use **GitHub Copilot Pro** ($10/mo, $15 included AI Credits) with a hard monthly spend cap for independent cross-model review (different stack from Cursor/Claude builder agents).

| Effort | Approx. cost | When |
|--------|--------------|------|
| **`Lite`** (default) | ~$0.25 / review | Automatically on every PR |
| **`Balanced`** | ~$1.50 / review | Manual request (or Adaptive capped at Balanced) on Tier 2/3 PRs — auth, payments, DB migrations, security-sensitive paths |
| **`Max`** | ~$10 / review | **Never** auto-escalate |

Review behavior is guided by [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md) so feedback enforces Shift 2 Labs standards (correctness, security, license hygiene) instead of style nitpicks already covered by linters.

### Layer 3 — Risk-tiered merge authority

| Tier | Examples | Merge authority |
|------|----------|-----------------|
| **1 — Low risk** | Docs, routine dependency bumps, UI polish, isolated tests/fixes | CI green + Copilot review clean → builder agent may merge (where repo rules / required approvals allow) |
| **2 — Medium risk** | New features, API/contract changes, cross-file refactors | CI green + Copilot review clean + independent `@S2L - CTO` (or `@S2L - CISO` for security/auth paths) review pass → ready for Kelly to merge |
| **3 — High risk** | Auth/session/crypto, Stripe/billing, DB schema migrations, `prod` promotions, `.github` governance/workflows, licensing changes | Always requires Kelly’s explicit approval and merge |

### Cost & spend guardrails

- Hard monthly AI Credits budget cap on GitHub.
- Default to **`Lite`** so ~60 PRs/mo fit inside the $10/mo Pro plan.
- Never auto-escalate to **`Max`**.

## Consequences

**Easier**

- Builder agents get independent, cross-model feedback without self-review.
- Kelly’s merge attention concentrates on Tier 2/3 and high-risk paths.
- Tier 1 throughput improves without weakening CI gates.

**Harder / newly required**

- Copilot Pro must be enabled and spend-capped org-wide.
- App repos should mirror or reference [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md) so review focus stays consistent.
- Tier classification is a judgment call on each PR; when unsure, treat as the higher tier.

**Rollout — GitHub activation checklist**

1. Enable **GitHub Copilot Pro** for the Shift2Labs org (or reviewing account) and set a hard monthly AI Credits spend cap.
2. Turn on **automatic Copilot Code Review** for PRs, default effort **`Lite`**, with Adaptive/escalation capped at **`Balanced`** (never `Max`). Confirm [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md) is present in this org `.github` repo (and mirrored in product repos as needed).
