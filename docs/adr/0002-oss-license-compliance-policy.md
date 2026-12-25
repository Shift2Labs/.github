# 0002. OSS license compliance policy

- **Status:** Accepted
- **Date:** 2026-12-25
- **Deciders:** Shift 2 Labs engineering (CTO)

## Context

Product repositories pull in large dependency graphs (especially Node/npm). A single GPL, AGPL, SSPL, or non-commercial license in a production dependency can contaminate commercial distribution or conflict with proprietary first-party code. CycloneDX 1.5 SBOMs already capture license metadata in CI; without an automated gate, review is manual and easy to miss on PRs.

We also depend on some weak-copyleft or attribution-only packages that are acceptable for hosted SaaS or unmodified dynamic linking when notices are preserved (e.g. LGPL/MPL/EPL/CC-BY). Those should not silently break every repo, but they must be visible and explicitly allowlisted when approved.

## Decision

1. **First-party code** in commercial Shift 2 Labs repos uses Proprietary (`All Rights Reserved`) `LICENSE` files unless explicitly approved for open source.

2. **Dependency license tiers** (evaluated against CycloneDX 1.5 JSON from reusable SBOM workflows):

   | Tier | SPDX / patterns | CI behavior |
   |------|-----------------|-------------|
   | Permissive (auto-pass) | `MIT`, `MIT-0`, `ISC`, `BSD-2-Clause`, `BSD-3-Clause`, `Apache-2.0`, `0BSD`, `Unlicense`, `CC0-1.0`, `Zlib`, `BlueOak-1.0.0`, `Python-2.0`, `WTFPL`, `Artistic-2.0` | Pass |
   | Weak-copyleft / attribution (review-required) | `LGPL-*`, `MPL-2.0`, `EPL-2.0`, `CDDL-*`, `CC-BY-4.0` | Warn by default; fail when `strict_license_gate` is true, unless allowlisted via `allowed_weak_copyleft` |
   | Hard-blocked | `GPL-*`, `AGPL-*`, `SSPL-*`, `BSL-*` / `BUSL-*`, `Commons-Clause`, `CC-BY-NC*`, `EUPL-*`, `OSL-*`, `Sleepycat`, `UNLICENSED`, unknown/missing (after SBOM/lockfile metadata) | **Fail** for production components; **warn** for `scope: excluded` / dev-only |

3. **SPDX expressions**
   - `OR`: if any branch is permissive, treat as permissive (licensee may choose that branch); otherwise take the best remaining tier (weak → unknown → blocked).
   - `AND`: every branch is checked; the worst tier wins.

4. **Automation** lives in `scripts/license_gate.py`, invoked by `sbom-node.yml` and `sbom-swift.yml` when `enforce_license_policy` is true (default). Findings are written to the GitHub Step Summary. Callers may pass `allowed_weak_copyleft` (comma-separated SPDX ids/prefixes or package names) and `strict_license_gate`.

## Consequences

- Production GPL/AGPL/SSPL/BSL/NC (and similar) dependencies fail CI immediately.
- Weak-copyleft and missing-license entries surface in the PR check summary without breaking existing repos until `strict_license_gate` is enabled or items are allowlisted.
- Dev-only / excluded components never hard-fail the production gate; strong-copyleft in those scopes still appears as warnings.
- Policy changes should update this ADR, the [Engineering Baseline](../ENGINEERING-BASELINE.md#oss-license-compliance), and the gate script in the same PR.
