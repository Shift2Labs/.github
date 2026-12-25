#!/usr/bin/env python3
"""Enforce Shift 2 Labs OSS license policy against CycloneDX 1.5 SBOM JSON.

Exit codes:
  0 — pass (warnings may still be printed / written to the step summary)
  1 — policy violation (hard-fail findings present)
  2 — usage / I/O error
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Policy tables (keep in sync with docs/adr/0002-oss-license-compliance-policy.md)
# ---------------------------------------------------------------------------

PERMISSIVE_EXACT: frozenset[str] = frozenset(
    {
        "MIT",
        "MIT-0",
        "ISC",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "Apache-2.0",
        "0BSD",
        "Unlicense",
        "CC0-1.0",
        "Zlib",
        "BlueOak-1.0.0",
        "Python-2.0",
        "WTFPL",
        "Artistic-2.0",
    }
)

# Hard-blocked patterns. Checked before weak so LGPL is not treated as GPL.
BLOCKED_PREFIXES: tuple[str, ...] = (
    "AGPL-",
    "SSPL-",
    "BUSL-",
    "BSL-",  # Business Source License — not BlueOak
    "EUPL-",
    "OSL-",
    "CC-BY-NC",
    "Commons-Clause",
)

BLOCKED_EXACT: frozenset[str] = frozenset(
    {
        "UNLICENSED",
        "Sleepycat",
        "GPL",
        "AGPL",
        "SSPL",
        "BUSL",
        "EUPL",
        "OSL",
    }
)

# GPL family without matching LGPL (leading "L").
_GPL_RE = re.compile(r"^GPL([+-]|$)", re.IGNORECASE)

_TOKEN_RE = re.compile(
    r"\s+|(\()|(\))|(\bOR\b)|(\bAND\b)|(\bWITH\b)|([^\s()]+)",
    re.IGNORECASE,
)


class Tier(IntEnum):
    """Ordered from best (least restrictive) to worst."""

    PERMISSIVE = 0
    WEAK = 1
    UNKNOWN = 2
    BLOCKED = 3


@dataclass(frozen=True)
class Finding:
    name: str
    version: str
    purl: str
    license_expr: str
    tier: Tier
    production: bool
    reason: str

    @property
    def package_key(self) -> str:
        return self.name.strip()


@dataclass
class GateResult:
    failures: list[Finding] = field(default_factory=list)
    warnings: list[Finding] = field(default_factory=list)
    passed: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def normalize_license_id(raw: str) -> str:
    return raw.strip()


def classify_license_id(license_id: str) -> Tier:
    """Classify a single SPDX license id (no expressions)."""
    lid = normalize_license_id(license_id)
    if not lid or lid.upper() in {"NOASSERTION", "NONE", "UNKNOWN"}:
        return Tier.UNKNOWN

    # Exact permissive first (covers BlueOak before BSL- prefix).
    if lid in PERMISSIVE_EXACT:
        return Tier.PERMISSIVE

    if lid in BLOCKED_EXACT:
        return Tier.BLOCKED

    for prefix in BLOCKED_PREFIXES:
        if lid.startswith(prefix):
            return Tier.BLOCKED

    # GPL-* but not LGPL-*
    if _GPL_RE.match(lid):
        return Tier.BLOCKED

    # Weak / attribution
    if lid.startswith("LGPL-") or lid.startswith("MPL-") or lid.startswith("EPL-"):
        return Tier.WEAK
    if lid.startswith("CDDL-"):
        return Tier.WEAK
    if lid == "CC-BY-4.0" or lid.startswith("CC-BY-4.0"):
        return Tier.WEAK

    # LicenseRef-Proprietary on first-party root is fine; other LicenseRef → unknown
    if lid.startswith("LicenseRef-Proprietary") or lid == "LicenseRef-Proprietary":
        return Tier.PERMISSIVE
    if lid.startswith("LicenseRef-"):
        return Tier.UNKNOWN

    return Tier.UNKNOWN


def _tokenize(expr: str) -> list[str]:
    tokens: list[str] = []
    for m in _TOKEN_RE.finditer(expr):
        if m.group(0).isspace():
            continue
        for g in m.groups():
            if g is not None:
                tokens.append(g)
                break
    return tokens


def _parse_or(tokens: list[str], i: int) -> tuple[list[Any], int]:
    left, i = _parse_and(tokens, i)
    nodes: list[Any] = [left]
    while i < len(tokens) and tokens[i].upper() == "OR":
        i += 1
        right, i = _parse_and(tokens, i)
        nodes.append(right)
    if len(nodes) == 1:
        return nodes[0], i
    return ("OR", nodes), i


def _parse_and(tokens: list[str], i: int) -> tuple[Any, int]:
    left, i = _parse_primary(tokens, i)
    nodes: list[Any] = [left]
    while i < len(tokens) and tokens[i].upper() == "AND":
        i += 1
        right, i = _parse_primary(tokens, i)
        nodes.append(right)
    if len(nodes) == 1:
        return nodes[0], i
    return ("AND", nodes), i


def _parse_primary(tokens: list[str], i: int) -> tuple[Any, int]:
    if i >= len(tokens):
        return "", i
    tok = tokens[i]
    if tok == "(":
        node, i = _parse_or(tokens, i + 1)
        if i < len(tokens) and tokens[i] == ")":
            i += 1
        return node, i
    # Skip WITH exception for classification of the base id
    if tok.upper() == "WITH":
        return "", i + 1
    # Bare id; consume optional WITH Exception
    lid = tok
    i += 1
    if i < len(tokens) and tokens[i].upper() == "WITH":
        i += 1
        if i < len(tokens):
            i += 1  # exception id
    return lid, i


def parse_spdx_expression(expr: str) -> Any:
    """Parse a simple SPDX expression into nested ('OR'|'AND', [...]) / id trees."""
    cleaned = expr.strip()
    if not cleaned:
        return ""
    tokens = _tokenize(cleaned)
    if not tokens:
        return ""
    node, i = _parse_or(tokens, 0)
    return node


def classify_expression(expr: str) -> Tier:
    """Classify a full SPDX expression (supports OR / AND / parentheses / WITH)."""
    node = parse_spdx_expression(expr)
    return _classify_node(node)


def _classify_node(node: Any) -> Tier:
    if node is None or node == "":
        return Tier.UNKNOWN
    if isinstance(node, str):
        return classify_license_id(node)
    if not isinstance(node, tuple) or len(node) != 2:
        return Tier.UNKNOWN
    op, children = node
    tiers = [_classify_node(c) for c in children]
    if not tiers:
        return Tier.UNKNOWN
    if op == "OR":
        # Licensee may pick the most favorable branch.
        return min(tiers)
    if op == "AND":
        # Must satisfy every branch — worst wins.
        return max(tiers)
    return Tier.UNKNOWN


def extract_license_expressions(component: dict[str, Any]) -> list[str]:
    """Return SPDX / name strings declared on a CycloneDX component."""
    exprs: list[str] = []
    licenses = component.get("licenses") or []
    if not isinstance(licenses, list):
        return exprs
    for entry in licenses:
        if not isinstance(entry, dict):
            continue
        if "expression" in entry and entry["expression"]:
            exprs.append(str(entry["expression"]))
            continue
        lic = entry.get("license") or {}
        if not isinstance(lic, dict):
            continue
        if lic.get("id"):
            exprs.append(str(lic["id"]))
        elif lic.get("name"):
            exprs.append(str(lic["name"]))
    return exprs


def is_production_component(component: dict[str, Any]) -> bool:
    """False for scope=excluded / npm development packages (non-production)."""
    scope = (component.get("scope") or "required").lower()
    if scope == "excluded":
        return False

    for prop in component.get("properties") or []:
        if not isinstance(prop, dict):
            continue
        name = str(prop.get("name") or "").lower()
        value = str(prop.get("value") or "").lower()
        if "development" in name and value in {"true", "1", "yes"}:
            return False
        if name.endswith(":development") and value in {"true", "1", "yes"}:
            return False
        if name == "cdx:npm:package:development" and value in {"true", "1", "yes"}:
            return False
    return True


def _allowlist_matches(
    license_expr: str,
    package_name: str,
    allowlist: Iterable[str],
) -> bool:
    items = [a.strip() for a in allowlist if a and a.strip()]
    if not items:
        return False
    pkg = package_name.strip()
    pkg_l = pkg.lower()
    # Package-name allowlist (exact, case-insensitive)
    for item in items:
        if item.lower() == pkg_l:
            return True

    # SPDX id / prefix allowlist against each leaf in the expression
    leaves = _collect_leaves(parse_spdx_expression(license_expr))
    for leaf in leaves:
        for item in items:
            if leaf == item or leaf.startswith(item.rstrip("*")):
                return True
            # Also allow "LGPL" style prefix without hyphen if listed that way
            if item.endswith("-") and leaf.startswith(item):
                return True
    return False


def _collect_leaves(node: Any) -> list[str]:
    if node is None or node == "":
        return []
    if isinstance(node, str):
        return [node]
    if isinstance(node, tuple) and len(node) == 2:
        out: list[str] = []
        for c in node[1]:
            out.extend(_collect_leaves(c))
        return out
    return []


def evaluate_sbom(
    doc: dict[str, Any],
    *,
    allowed_weak_copyleft: list[str] | None = None,
    strict: bool = False,
) -> GateResult:
    """Evaluate all components (and metadata.component) in a CycloneDX document."""
    allow = allowed_weak_copyleft or []
    result = GateResult()

    components: list[dict[str, Any]] = []
    meta_comp = (doc.get("metadata") or {}).get("component")
    if isinstance(meta_comp, dict):
        components.append(meta_comp)
    for c in doc.get("components") or []:
        if isinstance(c, dict):
            components.append(c)

    for comp in components:
        name = str(comp.get("name") or "(unnamed)")
        version = str(comp.get("version") or "")
        purl = str(comp.get("purl") or comp.get("bom-ref") or "")
        production = is_production_component(comp)
        exprs = extract_license_expressions(comp)

        if not exprs:
            finding = Finding(
                name=name,
                version=version,
                purl=purl,
                license_expr="",
                tier=Tier.UNKNOWN,
                production=production,
                reason="missing or unknown license metadata",
            )
            _record(result, finding, strict=strict, allow=allow)
            continue

        # Multiple license entries: treat as AND (must satisfy each declaration)
        overall = Tier.PERMISSIVE
        combined = " AND ".join(f"({e})" if " " in e else e for e in exprs)
        for expr in exprs:
            tier = classify_expression(expr)
            if tier > overall:
                overall = tier

        reason = {
            Tier.PERMISSIVE: "permissive / approved",
            Tier.WEAK: "weak-copyleft / attribution (review-required)",
            Tier.UNKNOWN: "unknown or non-allowlisted license",
            Tier.BLOCKED: "hard-blocked license",
        }[overall]

        finding = Finding(
            name=name,
            version=version,
            purl=purl,
            license_expr=combined if len(exprs) > 1 else exprs[0],
            tier=overall,
            production=production,
            reason=reason,
        )
        _record(result, finding, strict=strict, allow=allow)

    return result


def _record(
    result: GateResult,
    finding: Finding,
    *,
    strict: bool,
    allow: list[str],
) -> None:
    if finding.tier == Tier.PERMISSIVE:
        result.passed.append(finding)
        return

    # Allowlist covers weak-copyleft SPDX ids/prefixes and package names
    # (e.g. sharp / web-push / pause) including missing-license unknowns.
    if finding.tier in {Tier.WEAK, Tier.UNKNOWN} and _allowlist_matches(
        finding.license_expr or "NOASSERTION", finding.name, allow
    ):
        result.passed.append(
            Finding(
                name=finding.name,
                version=finding.version,
                purl=finding.purl,
                license_expr=finding.license_expr,
                tier=finding.tier,
                production=finding.production,
                reason="allowlisted via allowed_weak_copyleft",
            )
        )
        return

    if finding.tier == Tier.BLOCKED:
        if finding.production:
            result.failures.append(finding)
        else:
            # Dev-only / excluded: warn, do not fail production builds.
            result.warnings.append(
                Finding(
                    name=finding.name,
                    version=finding.version,
                    purl=finding.purl,
                    license_expr=finding.license_expr,
                    tier=finding.tier,
                    production=finding.production,
                    reason=finding.reason + " (dev-only / excluded — warning only)",
                )
            )
        return

    # WEAK or UNKNOWN
    if strict and finding.production:
        result.failures.append(finding)
    else:
        result.warnings.append(finding)


def format_summary(result: GateResult) -> str:
    lines: list[str] = ["## OSS License Compliance Gate", ""]
    if result.ok:
        lines.append("**Result:** PASS")
    else:
        lines.append("**Result:** FAIL")
    lines.append("")
    lines.append(
        f"- Passed: {len(result.passed)} · Warnings: {len(result.warnings)} · "
        f"Failures: {len(result.failures)}"
    )
    lines.append("")

    def _table(title: str, rows: list[Finding]) -> None:
        if not rows:
            return
        lines.append(f"### {title}")
        lines.append("")
        lines.append("| Package | Version | License | Scope | Reason |")
        lines.append("|---------|---------|---------|-------|--------|")
        for f in rows:
            scope = "production" if f.production else "dev/excluded"
            lic = f.license_expr or "(missing)"
            lines.append(
                f"| `{f.name}` | {f.version or '—'} | `{lic}` | {scope} | {f.reason} |"
            )
        lines.append("")

    _table("Failures (blocking)", result.failures)
    _table("Warnings (review)", result.warnings)
    return "\n".join(lines) + "\n"


def write_step_summary(text: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary:
        return
    with open(summary, "a", encoding="utf-8") as fh:
        fh.write(text)


def load_sbom(path: pathlib.Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("SBOM root must be a JSON object")
    return data


def parse_allowlist(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--sbom",
        required=True,
        type=pathlib.Path,
        help="Path to CycloneDX 1.5 JSON SBOM",
    )
    p.add_argument(
        "--allowed-weak-copyleft",
        default="LGPL-3.0-or-later,MPL-2.0,EPL-2.0,CC-BY-4.0",
        help="Comma-separated SPDX ids/prefixes or package names approved by CTO",
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Promote weak-copyleft and missing-license production findings to failures",
    )
    p.add_argument(
        "--json-out",
        type=pathlib.Path,
        default=None,
        help="Optional path to write machine-readable findings JSON",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        doc = load_sbom(args.sbom)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: failed to load SBOM {args.sbom}: {exc}", file=sys.stderr)
        return 2

    result = evaluate_sbom(
        doc,
        allowed_weak_copyleft=parse_allowlist(args.allowed_weak_copyleft),
        strict=bool(args.strict),
    )
    summary = format_summary(result)
    sys.stdout.write(summary)
    write_step_summary(summary)

    if args.json_out:
        payload = {
            "ok": result.ok,
            "failures": [f.__dict__ for f in result.failures],
            "warnings": [f.__dict__ for f in result.warnings],
            "passed": [f.__dict__ for f in result.passed],
        }
        # IntEnum → int for JSON
        for bucket in ("failures", "warnings", "passed"):
            for item in payload[bucket]:
                item["tier"] = int(item["tier"])
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
