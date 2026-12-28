# Shift 2 Labs `.github`

Canonical **engineering governance**, **documentation**, and **reusable GitHub Actions workflows** for the [Shift2Labs](https://github.com/Shift2Labs) organization.

This repository is the org-level [`.github` repository](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file): community health files here are inherited by other Shift2Labs repos that do not define their own.

## Index

| Path | Purpose |
|------|---------|
| [`docs/ENGINEERING-BASELINE.md`](docs/ENGINEERING-BASELINE.md) | Engineering standard for all Shift 2 Labs repos (CI, SBOM, OSS license compliance, security, CodeQL, vulnerability remediation, branches, agentic PR review, data lifecycle, releases) |
| [`docs/adr/`](docs/adr/) | Architecture Decision Records — [guide](docs/adr/README.md), [template](docs/adr/template.md), [ADR 0001](docs/adr/0001-engineering-baseline-and-governance.md), [ADR 0002](docs/adr/0002-oss-license-compliance-policy.md), [ADR 0003](docs/adr/0003-agentic-pr-review-policy.md), [ADR 0004](docs/adr/0004-vulnerability-remediation-sla.md), [ADR 0005](docs/adr/0005-data-deletion-export-retention.md) |
| [`scripts/license_gate.py`](scripts/license_gate.py) | CycloneDX 1.5 OSS license gate (used by reusable SBOM workflows) |
| [`.github/copilot-instructions.md`](.github/copilot-instructions.md) | GitHub Copilot Code Review focus (correctness, security, license hygiene). App repos may mirror or reference this file. |
| [`SECURITY.md`](SECURITY.md) | Vulnerability disclosure (Private Vulnerability Reporting) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Contributor & PR standards |
| [`.github/pull_request_template.md`](.github/pull_request_template.md) | Org-wide PR checklist |
| [`.github/dependabot.yml`](.github/dependabot.yml) | Weekly `github-actions` updates for this repo |
| [`.github/workflows/`](.github/workflows/) | Reusable workflows (below) |

## Reusable workflows

All third-party actions in this repo are **SHA-pinned**. Callers should use `@main` (or a release tag when published).

### `sbom-node.yml` — CycloneDX 1.5 SBOM from `package-lock.json`

```yaml
jobs:
  sbom:
    uses: Shift2Labs/.github/.github/workflows/sbom-node.yml@main
    with:
      working_directory: .
      node_version: "20"
      # license_id: "MIT"           # optional
      # upload_release_asset: false # set true on v* tags to attach release asset
      # enforce_license_policy: true
      # allowed_weak_copyleft: "LGPL-3.0-or-later,MPL-2.0,EPL-2.0,CC-BY-4.0"
      # strict_license_gate: false  # warn on weak/missing; set true to fail
    permissions:
      contents: read
      # contents: write  # required when upload_release_asset is true
```

### `sbom-swift.yml` — CycloneDX 1.5 SBOM for Swift apps/libraries

```yaml
jobs:
  sbom:
    uses: Shift2Labs/.github/.github/workflows/sbom-swift.yml@main
    with:
      app_name: Systom.IO
      license_id: LicenseRef-Proprietary
      # package_resolved_path: path/to/Package.resolved
      # enforce_license_policy: true
      # allowed_weak_copyleft: "LGPL-3.0-or-later,MPL-2.0,EPL-2.0,CC-BY-4.0"
      # strict_license_gate: false
    permissions:
      contents: read
```

### `swift-app-ci.yml` — macOS Swift app CI (check, lint, Gitleaks, SBOM)

```yaml
name: CI
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

jobs:
  ci:
    uses: Shift2Labs/.github/.github/workflows/swift-app-ci.yml@main
    with:
      app_name: Systom.IO
      # runs_on: macos-15
      # check_script: ./scripts/check.sh
      # license_id: LicenseRef-Proprietary
    permissions:
      contents: read
      pull-requests: read
```

### `swift-app-package.yml` — DMG package, SBOM, checksums, provenance, release

```yaml
name: Package
on:
  push:
    tags: ["v*"]
  workflow_dispatch:

jobs:
  package:
    uses: Shift2Labs/.github/.github/workflows/swift-app-package.yml@main
    with:
      app_name: Systom.IO
      # require_signing: false  # set true after LLC + Apple secrets are live
      # package_script: ./scripts/package-dmg.sh
      # check_script: ./scripts/check.sh
    secrets:
      APPLE_CERTIFICATE_BASE64: ${{ secrets.APPLE_CERTIFICATE_BASE64 }}
      APPLE_CERTIFICATE_PASSWORD: ${{ secrets.APPLE_CERTIFICATE_PASSWORD }}
      APPLE_SIGNING_IDENTITY: ${{ secrets.APPLE_SIGNING_IDENTITY }}
      APPLE_NOTARY_KEY_BASE64: ${{ secrets.APPLE_NOTARY_KEY_BASE64 }}
      APPLE_NOTARY_KEY_ID: ${{ secrets.APPLE_NOTARY_KEY_ID }}
      APPLE_NOTARY_ISSUER_ID: ${{ secrets.APPLE_NOTARY_ISSUER_ID }}
    permissions:
      contents: write
      id-token: write
      attestations: write
```

> **Signing deferred:** Apple Developer ID signing/notarization waits on Shift 2 Labs LLC filing. Keep `require_signing: false` (default) until secrets exist; then set `require_signing: true` or `RELEASE_REQUIRE_SIGNING=1` for fail-closed releases. See the [Engineering Baseline](docs/ENGINEERING-BASELINE.md#releases-provenance--signing).

### `codeql.yml` — reusable CodeQL code scanning

Callers should run on push to `main`, pull requests, and a weekly schedule. Prefer a language matrix; use `macos-latest` + `autobuild`/`manual` for Swift. See the [Code Scanning](docs/ENGINEERING-BASELINE.md#code-scanning-codeql) baseline and [ADR 0004](docs/adr/0004-vulnerability-remediation-sla.md).

```yaml
jobs:
  analyze:
    strategy:
      fail-fast: false
      matrix:
        include:
          - language: javascript-typescript
            build-mode: none
            runs_on: ubuntu-latest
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

### `validate.yml` — this repo’s self-check

Runs on PRs and pushes to `main`: YAML/`actionlint` validation, SHA-pin enforcement for third-party `uses:`, and Gitleaks. Product repos do not call this workflow.

## Covered repositories

`anzel`, `Systom.IO`, `Systom.Text`, `Systom.Shot`, `SystomSyntax`, `shift2labs.github.io` — see [Engineering Baseline](docs/ENGINEERING-BASELINE.md).
