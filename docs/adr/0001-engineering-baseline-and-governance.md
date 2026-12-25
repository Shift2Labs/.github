# 0001. Engineering baseline and governance repository

- **Status:** Accepted
- **Date:** 2026-12-25
- **Deciders:** Shift 2 Labs engineering

## Context

Shift 2 Labs operates multiple product repositories (`anzel`, `Systom.IO`, `Systom.Text`, `Systom.Shot`, `SystomSyntax`, `shift2labs.github.io`) with overlapping needs: CI quality gates, secret scanning, dependency hygiene, SBOM generation, and release provenance. Duplicating policy and workflow YAML in every repo drifts quickly and makes org-wide changes expensive.

Apple Developer ID signing and notarization for macOS apps require a legal entity and paid Apple Developer Program membership. Shift 2 Labs LLC filing is still pending, so requiring signed releases today would block shipping.

## Decision

1. Establish [`Shift2Labs/.github`](https://github.com/Shift2Labs/.github) as the canonical repository for:
   - the [Engineering Baseline](../ENGINEERING-BASELINE.md)
   - ADR standards under `docs/adr/`
   - org-wide community health files (`SECURITY.md`, `CONTRIBUTING.md`, PR template)
   - reusable GitHub Actions workflows under `.github/workflows/`

2. Adopt a **CycloneDX 1.5 JSON** SBOM contract for all product repos:
   - CI artifact `sbom-cyclonedx` containing `<repo>-sbom.cdx.json`
   - Release asset `<repo>-<tag>-sbom.cdx.json`
   - Retention: 90 days on `main`, 14 days on PRs, permanent on `v*` releases
   - Node repos via `@cyclonedx/cyclonedx-npm`; Swift repos via a self-contained generator that always emits a valid document (including zero third-party deps)

3. Publish reusable workflows (`sbom-node`, `sbom-swift`, `swift-app-ci`, `swift-app-package`, plus self-`validate`) with SHA-pinned third-party actions and least-privilege `permissions`.

4. **Intentionally defer** Apple Developer ID macOS code signing and notarization until Shift 2 Labs LLC is filed and signing secrets are provisioned. Packaging workflows expose `require_signing` / `RELEASE_REQUIRE_SIGNING=1` as a fail-closed switch that defaults to off today.

## Consequences

- Product repos can call shared workflows instead of maintaining near-duplicate CI/release YAML.
- SBOM, checksum, and provenance expectations are uniform and auditable.
- Unsigned/ad-hoc macOS builds remain acceptable until LLC + Apple secrets are live; enabling `require_signing: true` will break releases that lack those secrets (by design).
- Org community health files in this repo are inherited by other Shift2Labs repositories that do not define their own.
- Future policy changes should land here first (with a new or updated ADR when the decision is significant), then propagate to callers.
