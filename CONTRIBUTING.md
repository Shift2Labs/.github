# Contributing to Shift 2 Labs

Thanks for contributing. This guide applies across Shift 2 Labs repositories. Product-specific build notes live in each repo’s `README.md`.

## Before you start

1. Read the [Engineering Baseline](docs/ENGINEERING-BASELINE.md) — CI gates, SBOM contract, OSS license compliance, security scanning, branch protection, and release rules.
2. For architectural or policy changes, follow the [ADR guide](docs/adr/README.md).
3. Report security issues per [SECURITY.md](SECURITY.md); do not open public issues for vulnerabilities.

## Pull requests

- Keep PRs focused: one concern per PR when practical.
- Fill out the PR template checklist (summary, testing, security/SBOM impact, ADR needed?).
- Ensure required checks pass: tests, strict lint, typecheck, and Gitleaks.
- Do not force-push to `main` / `prod`. Do not bypass branch protection.
- Prefer SHA-pinned third-party Actions in any workflow you add or edit (see baseline + this repo’s reusable workflows).
- If your change affects dependencies, keep lockfiles committed and call out SBOM impact.
- If your change is an architectural decision, add or update an ADR in the same PR (or link an existing one).

## Reusable workflows

Call shared workflows from `Shift2Labs/.github` rather than copying job YAML. Snippets are in the [README](README.md).

## License

Unless a repository is explicitly open-sourced, contributions are made under that repository’s `LICENSE` (proprietary / all rights reserved by default for commercial products).
