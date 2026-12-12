"""Compile one example YAML against a local release tree.

    python scripts/compile_example.py --tree <release tree> --example examples/esp32.yaml \
        --work <dir> [--esphome esphome]

Points the example's package line at the tree's multi_proxy.yaml, with the
tree's components as a local external component, and writes throwaway
secrets. Exits with esphome's exit code.
"""

from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import sys

PACKAGE_LINE = re.compile(r"^(\s*multi_proxy:\s*)github://\S+$", re.M)
SOURCE_LINE = re.compile(r"^(\s*)- source: github://\S+$", re.M)


def prepare(tree: Path, example: Path, work: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    package = (tree / "multi_proxy.yaml").read_text()
    package, n = SOURCE_LINE.subn(
        lambda m: f"{m.group(1)}- source:\n{m.group(1)}    type: local\n{m.group(1)}    path: {tree / 'components'}",
        package,
    )
    if n != 1:
        raise SystemExit("multi_proxy.yaml: expected one github external_components source")
    (work / "multi_proxy_local.yaml").write_text(package)
    text, n = PACKAGE_LINE.subn(r"\1!include multi_proxy_local.yaml", example.read_text())
    if n != 1:
        raise SystemExit(f"{example}: expected one multi_proxy package line")
    target = work / example.name
    target.write_text(text)
    key = base64.b64encode(os.urandom(32)).decode()
    (work / "secrets.yaml").write_text(f'api_encryption_key: "{key}"\nwifi_ssid: test\nwifi_password: testtest\n')
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tree", required=True, type=Path)
    parser.add_argument("--example", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--esphome", default="esphome")
    args = parser.parse_args()
    target = prepare(args.tree.resolve(), args.example, args.work)
    return subprocess.run([args.esphome, "compile", str(target)]).returncode


if __name__ == "__main__":
    sys.exit(main())
