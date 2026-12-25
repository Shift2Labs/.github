#!/usr/bin/env python3
"""Unit tests for scripts/license_gate.py against CycloneDX fixtures."""

from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import license_gate as lg  # noqa: E402

FIXTURES = ROOT / "fixtures" / "license_gate"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ClassifyLicenseIdTests(unittest.TestCase):
    def test_permissive(self) -> None:
        for lid in sorted(lg.PERMISSIVE_EXACT):
            with self.subTest(lid=lid):
                self.assertEqual(lg.classify_license_id(lid), lg.Tier.PERMISSIVE)

    def test_lgpl_is_weak_not_blocked(self) -> None:
        self.assertEqual(lg.classify_license_id("LGPL-3.0-or-later"), lg.Tier.WEAK)
        self.assertEqual(lg.classify_license_id("LGPL-2.1-only"), lg.Tier.WEAK)

    def test_gpl_family_blocked(self) -> None:
        for lid in ("GPL-2.0-only", "GPL-3.0-or-later", "AGPL-3.0-only", "SSPL-1.0"):
            with self.subTest(lid=lid):
                self.assertEqual(lg.classify_license_id(lid), lg.Tier.BLOCKED)

    def test_blueoak_not_confused_with_bsl(self) -> None:
        self.assertEqual(lg.classify_license_id("BlueOak-1.0.0"), lg.Tier.PERMISSIVE)
        self.assertEqual(lg.classify_license_id("BSL-1.1"), lg.Tier.BLOCKED)
        self.assertEqual(lg.classify_license_id("BUSL-1.1"), lg.Tier.BLOCKED)

    def test_cc_by_nc_blocked_cc_by_weak(self) -> None:
        self.assertEqual(lg.classify_license_id("CC-BY-NC-4.0"), lg.Tier.BLOCKED)
        self.assertEqual(lg.classify_license_id("CC-BY-4.0"), lg.Tier.WEAK)

    def test_unlicensed_blocked(self) -> None:
        self.assertEqual(lg.classify_license_id("UNLICENSED"), lg.Tier.BLOCKED)


class SpdxExpressionTests(unittest.TestCase):
    def test_or_prefers_permissive(self) -> None:
        self.assertEqual(
            lg.classify_expression("(MIT OR GPL-2.0-only)"), lg.Tier.PERMISSIVE
        )
        self.assertEqual(
            lg.classify_expression("(MPL-2.0 OR Apache-2.0)"), lg.Tier.PERMISSIVE
        )

    def test_or_weak_when_no_permissive(self) -> None:
        self.assertEqual(
            lg.classify_expression("(LGPL-3.0-or-later OR GPL-2.0-only)"),
            lg.Tier.WEAK,
        )

    def test_and_takes_worst(self) -> None:
        self.assertEqual(
            lg.classify_expression("(MIT AND GPL-2.0-only)"), lg.Tier.BLOCKED
        )
        self.assertEqual(
            lg.classify_expression("(MIT AND MPL-2.0)"), lg.Tier.WEAK
        )


class FixtureEvaluateTests(unittest.TestCase):
    def test_permissive_fixture_passes(self) -> None:
        result = lg.evaluate_sbom(_load("permissive.cdx.json"))
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])
        self.assertEqual(result.warnings, [])

    def test_dual_license_or_passes(self) -> None:
        result = lg.evaluate_sbom(_load("dual-license-or.cdx.json"))
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])
        names = {f.name for f in result.passed}
        self.assertIn("dual-mit-gpl", names)
        self.assertIn("dual-mpl-apache", names)

    def test_weak_copyleft_warns_by_default(self) -> None:
        # Default allowlist covers MPL-2.0 and LGPL-3.0-or-later; CDDL and missing warn.
        result = lg.evaluate_sbom(
            _load("weak-copyleft.cdx.json"),
            allowed_weak_copyleft=["LGPL-3.0-or-later", "MPL-2.0", "EPL-2.0", "CC-BY-4.0"],
            strict=False,
        )
        self.assertTrue(result.ok)
        warn_names = {f.name for f in result.warnings}
        self.assertIn("cddl-lib", warn_names)
        self.assertIn("pause", warn_names)
        passed_names = {f.name for f in result.passed}
        self.assertIn("mpl-lib", passed_names)
        self.assertIn("lgpl-lib", passed_names)

    def test_weak_copyleft_fails_when_strict(self) -> None:
        result = lg.evaluate_sbom(
            _load("weak-copyleft.cdx.json"),
            allowed_weak_copyleft=[],
            strict=True,
        )
        self.assertFalse(result.ok)
        fail_names = {f.name for f in result.failures}
        self.assertIn("mpl-lib", fail_names)
        self.assertIn("lgpl-lib", fail_names)
        self.assertIn("cddl-lib", fail_names)
        self.assertIn("pause", fail_names)

    def test_package_allowlist_covers_missing(self) -> None:
        result = lg.evaluate_sbom(
            _load("weak-copyleft.cdx.json"),
            allowed_weak_copyleft=["pause", "CDDL-1.0", "MPL-2.0", "LGPL-3.0-or-later"],
            strict=True,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])

    def test_blocked_strong_copyleft_fails_production_warns_dev(self) -> None:
        result = lg.evaluate_sbom(_load("blocked-strong-copyleft.cdx.json"))
        self.assertFalse(result.ok)
        fail_names = {f.name for f in result.failures}
        self.assertEqual(
            fail_names, {"gpl-lib", "agpl-lib", "sspl-lib", "busl-lib"}
        )
        warn_names = {f.name for f in result.warnings}
        self.assertIn("dev-gpl-tool", warn_names)
        # Dev GPL must not be a failure
        self.assertNotIn("dev-gpl-tool", fail_names)

    def test_and_expression_fixture_fails(self) -> None:
        result = lg.evaluate_sbom(_load("and-expression.cdx.json"))
        self.assertFalse(result.ok)
        self.assertTrue(any(f.name == "mit-and-gpl" for f in result.failures))


class CliTests(unittest.TestCase):
    def test_cli_permissive_exit_0(self) -> None:
        code = lg.main(["--sbom", str(FIXTURES / "permissive.cdx.json")])
        self.assertEqual(code, 0)

    def test_cli_blocked_exit_1(self) -> None:
        code = lg.main(["--sbom", str(FIXTURES / "blocked-strong-copyleft.cdx.json")])
        self.assertEqual(code, 1)


class ProductionScopeTests(unittest.TestCase):
    def test_npm_development_property(self) -> None:
        comp = {
            "name": "eslint",
            "properties": [{"name": "cdx:npm:package:development", "value": "true"}],
            "licenses": [{"license": {"id": "GPL-2.0-only"}}],
        }
        self.assertFalse(lg.is_production_component(comp))
        doc = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.5",
            "components": [comp],
        }
        result = lg.evaluate_sbom(doc)
        self.assertTrue(result.ok)
        self.assertTrue(any(f.name == "eslint" for f in result.warnings))


if __name__ == "__main__":
    raise SystemExit(unittest.main(verbosity=2))
