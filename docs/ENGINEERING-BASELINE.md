# Shift 2 Labs Engineering Baseline

This document is the engineering standard for every Shift 2 Labs repository:

| Repo | Stack |
|------|--------|
| [`anzel`](https://github.com/Shift2Labs/anzel) | Node / npm (web/SaaS) |
| [`Systom.IO`](https://github.com/Shift2Labs/Systom.IO) | Swift / macOS app |
| [`Systom.Text`](https://github.com/Shift2Labs/Systom.Text) | Swift / macOS app |
| [`Systom.Shot`](https://github.com/Shift2Labs/Systom.Shot) | Swift / macOS app |
| [`SystomSyntax`](https://github.com/Shift2Labs/SystomSyntax) | Swift library |
| [`shift2labs.github.io`](https://github.com/Shift2Labs/shift2labs.github.io) | Static site |

Canonical reusable workflows live in [`Shift2Labs/.github`](https://github.com/Shift2Labs/.github). Callers should pin to `@main` (or a release tag once published).

---

## CI, Tests & Linting

Every PR and every push to `main` must run:

| Check | Expectation |
|-------|-------------|
| **Tests** | Repo test suite (or logic tests / check script) must pass |
| **Lint** | Strict mode (e.g. SwiftLint `--strict`, ESLint/tsc-era lint with zero warnings-as-errors) |
| **Typecheck** | Language typecheck must pass (`tsc --noEmit`, `swiftc` / `./scripts/check.sh`, etc.) |
| **Gitleaks** | Secret scan must pass (no new secrets) |

Required status checks are enforced via branch protection (see [Branch Governance](#branch-governance)). Prefer the reusable workflows in this repo over copy-pasted job YAML.

### CI path filtering

Docs-only PRs should skip expensive build/test/SBOM work without weakening rulesets:

- Always set `predicate-quantifier: every` on `dorny/paths-filter` filters that use negation patterns (`!docs/**`, `!**/*.md`, …). Default `some` makes `**` always match and ignores negations.
- Path-filter only on `pull_request`. Push to `main` (and tags / `workflow_dispatch` / schedule) always runs the full suite.
- Security scans (secrets/Gitleaks, SAST, dependency review/audit) are **never** path-filtered.
- Skipped required checks must still report. Job-level `if:` → conclusion `skipped` satisfies required checks when `strict_required_status_checks_policy` is false. For nested reusable-workflow jobs required by name (e.g. `ci / sbom / sbom-swift`), do **not** skip the calling job — pass a no-op input so the nested check still reports.

Swift apps use this in `swift-app-ci.yml` (`changes` → `check` / `lint` skip on docs-only; `security` always runs; `sbom` always calls with `skip`).

---

## SBOM Contract (CycloneDX 1.5 JSON)

All product repos emit a Software Bill of Materials on CI and on releases.

### Format

- **Spec**: [CycloneDX](https://cyclonedx.org/) **1.5** JSON
- **Required fields**:
  - Component `purl` where applicable
  - `licenses` on the root component (and on dependencies when known)
  - `metadata.component` containing:
    - repo / app name
    - version or git tag (e.g. `v1.2.3` or commit-derived version)
    - commit SHA

### Filenames & delivery

| Context | Name |
|---------|------|
| CI artifact | Artifact name `sbom-cyclonedx`, file `<repo>-sbom.cdx.json` |
| GitHub Release asset | `<repo>-<tag>-sbom.cdx.json` (e.g. `Systom.IO-v1.0.0-sbom.cdx.json`) |

### Retention

| Context | Retention |
|---------|-----------|
| CI on `main` | 90 days |
| CI on pull requests | 14 days |
| GitHub Release (`v*` tags) | Permanent (release asset) |

### Ecosystem rules

**Node / npm (`anzel`)**

- Scan `package-lock.json` with [`@cyclonedx/cyclonedx-npm`](https://www.npmjs.com/package/@cyclonedx/cyclonedx-npm).
- Preserve production vs. development dependency scope in the SBOM.
- Use reusable workflow: `Shift2Labs/.github/.github/workflows/sbom-node.yml@main`.
- After generation, the workflow runs the [OSS license gate](#oss-license-compliance) against `<repo>-sbom.cdx.json`.

**Swift (`Systom.*`, `SystomSyntax`)**

- Emit valid CycloneDX 1.5 JSON even when there are zero third-party packages today.
- Capture the app/library as `metadata.component`, Swift/Xcode version metadata as properties, and any entries from `Package.resolved` as components.
- Use reusable workflow: `Shift2Labs/.github/.github/workflows/sbom-swift.yml@main`.
- After generation, the workflow runs the [OSS license gate](#oss-license-compliance) against `<repo>-sbom.cdx.json`.

---

## Dependency Hygiene

- **Dependabot**: configure `github-actions` plus every *active* package ecosystem for the repo. Do not leave dormant ecosystem configs (e.g. no `pip` block in a pure Swift app).
- **Alerts & security updates**: Dependabot alerts and automated security updates enabled on every repo.
- **Lockfiles committed**: `package-lock.json`, `Package.resolved`, and equivalents are committed and reviewed in PRs.

---

## Security Scanning

| Control | Applies to |
|---------|------------|
| GitHub secret scanning + push protection | Every repo |
| Gitleaks in CI | Every repo |
| CodeQL (code scanning) | Every repo — see [Code Scanning](#code-scanning-codeql) |
| Semgrep | Web / SaaS apps |
| OWASP ZAP baseline | Deployed web apps with a reachable URL |

Native apps still run Gitleaks and follow the SBOM + signing/provenance rules below.

---

## Code Scanning (CodeQL)

Every Shift 2 Labs repository must upload [CodeQL](https://codeql.github.com/) results to GitHub code scanning.

| Repo visibility | Expectation |
|-----------------|-------------|
| **Public** | Enable now via the reusable workflow |
| **Private** (e.g. `anzel`) | Requires **GitHub Code Security** on the org — **pending Kelly’s cost approval** before private CodeQL can run |

### Reusable workflow

Use `Shift2Labs/.github/.github/workflows/codeql.yml@main`:

| Input | Notes |
|-------|--------|
| `languages` | e.g. `javascript-typescript`, `swift`, `actions` (prefer one language per matrix job) |
| `build-mode` | `none` (default; JS/TS/actions), `autobuild`, or `manual` |
| `runs_on` | Default `ubuntu-latest`; use `macos-latest` for Swift |
| `build_command` | Required when `build-mode: manual` |

Callers should trigger on **push to `main`**, **pull requests**, and a **weekly schedule**. Example:

```yaml
name: CodeQL
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  schedule:
    - cron: "17 7 * * 1"  # weekly

permissions:
  contents: read
  actions: read
  security-events: write

jobs:
  analyze:
    strategy:
      fail-fast: false
      matrix:
        include:
          - language: javascript-typescript
            build-mode: none
            runs_on: ubuntu-latest
          # Swift:
          # - language: swift
          #   build-mode: autobuild
          #   runs_on: macos-latest
    uses: Shift2Labs/.github/.github/workflows/codeql.yml@main
    with:
      languages: ${{ matrix.language }}
      build-mode: ${{ matrix.build-mode }}
      runs_on: ${{ matrix.runs_on }}
    permissions:
      contents: read
      actions: read
      security-events: write
```

CodeQL / code-scanning alerts follow the [Vulnerability Remediation](#vulnerability-remediation) SLA ([ADR 0004](adr/0004-vulnerability-remediation-sla.md)): fix when a fix exists unless a stated functional-impact risk justifies delay.

---

## Vulnerability Remediation

Policy detail: [ADR 0004](adr/0004-vulnerability-remediation-sla.md).

- Fix every Dependabot, CodeQL, or other security alert (any severity) as soon as a fix exists and there is no concern it breaks functionality.
- Delay only for real functional risk, and **state that risk** on the alert or fix PR.
- **`@S2L - CISO`** triages alerts org-wide, ensures every alert has a fix PR, and flags delays with reasons.
- Product bots (`@S2L - Anzel - Dev`, `@S2L - Systom - Dev`) merge green security fix PRs immediately.
- Security fix PRs follow [ADR 0003](adr/0003-agentic-pr-review-policy.md) tiers, except green **dependency-only** security fixes are **Tier 1** in product repos; changes to `Shift2Labs/.github` stay **Tier 3**.
- Dependabot alerts and automated security updates remain enabled on all Shift2Labs repos (see [Dependency Hygiene](#dependency-hygiene)).

---

## Branch Governance

- Protect `main` (and `prod` where that branch exists).
- Block branch deletion and force-push.
- Require the status checks listed under CI before merge.
- **No bypass actors** — admins and bots must also satisfy required checks.
- Prefer merge queues or linear history where the team already uses them; do not weaken protection to land hotfixes without review.

---

## Agentic PR Review

Shift 2 Labs uses a **3-layer** review model so builder agents do not self-approve merges, while human attention stays on high-risk changes:

1. **Deterministic CI** (mandatory) — tests, lint, typecheck, Gitleaks, Semgrep/CodeQL, SBOM + license gates. Nothing merges red.
2. **Independent AI review** — GitHub Copilot Code Review (`Lite` by default; `Balanced` on elevated tiers), guided by [`.github/copilot-instructions.md`](../.github/copilot-instructions.md).
3. **Risk-tiered merge authority** — Tier 1 (low risk) may merge after CI + Copilot; Tier 2 needs independent `@S2L - CTO` / `@S2L - CISO` review then Kelly; Tier 3 (auth, billing, migrations, `prod`, `.github` governance, licensing) always requires Kelly’s explicit merge.

Full policy, spend guardrails, and activation checklist: [ADR 0003](adr/0003-agentic-pr-review-policy.md).

---

## Releases, Provenance & Signing

### Versioning & artifacts

- Ship with semver **`v*`** git tags (e.g. `v1.2.3`).
- Every GitHub Release includes:
  - product artifacts (DMG, tarball, etc.)
  - SBOM: `<repo>-<tag>-sbom.cdx.json`
  - `SHA256SUMS.txt` covering all release artifacts **and** the SBOM
- Public repos run [`actions/attest-build-provenance`](https://github.com/actions/attest-build-provenance) over primary artifacts and the SBOM.

### Apple Developer ID signing (deferred)

**Apple Developer ID macOS code signing and notarization are deferred pending Shift 2 Labs LLC filing.**

Until the LLC exists and Apple signing secrets are provisioned:

- Packaging workflows may produce **unsigned / ad-hoc** builds.
- `require_signing` defaults to `false` (and/or `RELEASE_REQUIRE_SIGNING=0`).

When the LLC and Apple secrets are live, flip the fail-closed switch:

- Set workflow input `require_signing: true`, **or**
- Set environment variable `RELEASE_REQUIRE_SIGNING=1`

With that switch on, the package job **must fail** if any of these secrets are missing:

- `APPLE_CERTIFICATE_BASE64`
- `APPLE_CERTIFICATE_PASSWORD`
- `APPLE_SIGNING_IDENTITY`
- `APPLE_NOTARY_KEY_BASE64`
- `APPLE_NOTARY_KEY_ID`
- `APPLE_NOTARY_ISSUER_ID`

Reusable workflow: `Shift2Labs/.github/.github/workflows/swift-app-package.yml@main`.

---

## OSS License Compliance

Policy detail: [ADR 0002](adr/0002-oss-license-compliance-policy.md). Enforced by `scripts/license_gate.py` in the reusable SBOM workflows (`enforce_license_policy`, default `true`).

### First-party code

Every repo must contain an explicit `LICENSE` file that matches the intended license.

- **Commercial products**: Proprietary (`All Rights Reserved`) unless explicitly approved for open source.
- Do not ship ambiguity (missing LICENSE, mismatched SPDX, or copy-pasted open-source licenses on closed products).

### Third-party dependency tiers

| Tier | Examples | CI (production components) |
|------|----------|----------------------------|
| **Permissive (auto-pass)** | `MIT`, `MIT-0`, `ISC`, `BSD-2-Clause`, `BSD-3-Clause`, `Apache-2.0`, `0BSD`, `Unlicense`, `CC0-1.0`, `Zlib`, `BlueOak-1.0.0`, `Python-2.0`, `WTFPL`, `Artistic-2.0` | Pass |
| **Weak-copyleft / attribution** | `LGPL-*`, `MPL-2.0`, `EPL-2.0`, `CDDL-*`, `CC-BY-4.0` | Warn (Step Summary); fail if `strict_license_gate`; pass if listed in `allowed_weak_copyleft` |
| **Hard-blocked** | `GPL-*`, `AGPL-*`, `SSPL-*`, `BSL-*`/`BUSL-*`, `Commons-Clause`, `CC-BY-NC*`, `EUPL-*`, `OSL-*`, `Sleepycat`, `UNLICENSED`, unknown/missing | **Fail** |

SPDX `OR`: any permissive branch → permissive. SPDX `AND`: every branch checked (worst tier wins).

`scope: excluded` / npm development components never hard-fail the production gate; strong-copyleft in those scopes is reported as a warning.

### Workflow inputs

| Input | Default | Purpose |
|-------|---------|---------|
| `enforce_license_policy` | `true` | Run the gate after SBOM generation |
| `allowed_weak_copyleft` | `LGPL-3.0-or-later,MPL-2.0,EPL-2.0,CC-BY-4.0` | CTO-approved SPDX ids/prefixes or package names |
| `strict_license_gate` | `false` | Promote weak-copyleft / missing-license production findings to failures |

---

## Data Lifecycle

Applies to every product that stores user data on our servers (today: `anzel`). Systom apps with on-device-only data and no telemetry are exempt until a server-side feature lands. Full policy: [ADR 0005](adr/0005-data-deletion-export-retention.md).

- **In-app account deletion** on every platform where accounts are created; soft delete → 30-day grace → sweep hard-purge; Sign in with Apple tokens revoked on delete. **Exception:** profile-only members (no login) are hard-purged immediately on manager-confirmed removal — see [ADR 0005 amendment 2027-01-01](adr/0005-data-deletion-export-retention.md#2027-01-01--immediate-hard-purge-for-profile-only-members).
- **Self-service JSON export** of the requester’s own personal data; single-use download link ≤ 24h.
- **Data inventory + CI classification** for every user-related store (purge / de-identify / retain-with-reason); erasure integration test is the CISO verification gate.
- **Retention ceilings:** logs ~30 days; off-site DB backups 30 days (encrypted, write-only backup credentials; subprocessors + Privacy Policy updated in the enabling PR). Restores replay the deletion audit log before going live.
- Deletion/export PRs are **ADR 0003 Tier 3** (`@S2L - CISO` verifies; Kelly merges).

---

## Documentation & ADRs

- Keep `README.md` accurate: purpose, how to build/test, how to release.
- Record architectural decisions under `docs/adr/` using the [ADR guide](adr/README.md) and [template](adr/template.md).
- Org-wide baseline decisions for Shift 2 Labs start at [ADR 0001](adr/0001-engineering-baseline-and-governance.md); OSS license policy is [ADR 0002](adr/0002-oss-license-compliance-policy.md).
- Agentic PR review and Copilot Code Review policy: [ADR 0003](adr/0003-agentic-pr-review-policy.md).
- Vulnerability remediation SLA (Dependabot + CodeQL): [ADR 0004](adr/0004-vulnerability-remediation-sla.md).
- User data deletion, export, and retention: [ADR 0005](adr/0005-data-deletion-export-retention.md).
