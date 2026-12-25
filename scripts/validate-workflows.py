#!/usr/bin/env python3
"""Validate workflow YAML syntax and SHA-pin third-party actions."""

from __future__ import annotations

import pathlib
import re
import sys

try:
    import yaml
except ImportError:
    import subprocess

    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "pyyaml"])
    import yaml

ROOT = pathlib.Path(".github/workflows")
USES_RE = re.compile(r"^\s*uses:\s*(?:['\"]?)([^'\"\s#]+)(?:['\"]?)")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def is_local_or_self(uses: str) -> bool:
    if uses.startswith("./") or uses.startswith("docker://"):
        return True
    if uses.startswith("Shift2Labs/.github/.github/workflows/"):
        return True
    return False


def main() -> int:
    errors: list[str] = []
    files = sorted(ROOT.glob("*.yml")) + sorted(ROOT.glob("*.yaml"))
    if not files:
        print("No workflow files found under .github/workflows", file=sys.stderr)
        return 1

    for path in files:
        text = path.read_text(encoding="utf-8")
        try:
            list(yaml.safe_load_all(text))
        except yaml.YAMLError as exc:
            errors.append(f"{path}: YAML error: {exc}")
            continue

        in_heredoc = False
        heredoc_terminator = ""
        for lineno, line in enumerate(text.splitlines(), start=1):
            # Skip shell/python heredoc bodies so embedded examples are not scanned.
            if not in_heredoc:
                hm = re.search(r"<<-?['\"]?(\w+)['\"]?\s*$", line)
                if hm:
                    in_heredoc = True
                    heredoc_terminator = hm.group(1)
                    continue
            else:
                if line.strip() == heredoc_terminator:
                    in_heredoc = False
                    heredoc_terminator = ""
                continue

            stripped = line.lstrip()
            if stripped.startswith("#"):
                continue
            m = USES_RE.search(line)
            if not m:
                continue
            uses = m.group(1)
            if is_local_or_self(uses):
                continue
            if "@" not in uses:
                errors.append(f"{path}:{lineno}: uses without ref: {uses}")
                continue
            action, ref = uses.rsplit("@", 1)
            if "/" not in action:
                errors.append(f"{path}:{lineno}: unexpected uses value: {uses}")
                continue
            if not SHA_RE.match(ref):
                errors.append(
                    f"{path}:{lineno}: third-party action not SHA-pinned to 40-char hex: {uses}"
                )

    if errors:
        print("Validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"OK: validated {len(files)} workflow file(s); all third-party uses: are SHA-pinned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
