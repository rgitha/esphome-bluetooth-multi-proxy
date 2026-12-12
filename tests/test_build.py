"""Tests for merging section copies into the release tree (scripts/build_branch.py)."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_branch  # noqa: E402


def _copy(root: Path, tag: str, extra: bool = False) -> Path:
    for name in build_branch.PATCHED:
        d = root / "components" / name
        d.mkdir(parents=True)
        (d / "__init__.py").write_text(f"TAG = {tag!r}\n")
        (d / f"{name}.cpp").write_text(f"// {tag}\n")
        if extra:
            (d / "only_new.h").write_text(f"// only {tag}\n")
    return root / "components"


def test_merge_writes_one_guarded_block_per_section(tmp_path):
    sections = [
        {"start": "2026.12.0", "source": "2026.12.0", "patch_set": "2026.12"},
        {"start": "2026.12.2", "source": "2026.12.2", "patch_set": "2026.12.2"},
        {"start": "2027.1.0", "source": "2027.1.0b1", "patch_set": "2026.12.2"},
    ]
    copies = {
        "2026.12.0": _copy(tmp_path / "a", "a"),
        "2026.12.2": _copy(tmp_path / "b", "b"),
        "2027.1.0": _copy(tmp_path / "c", "c", extra=True),
    }
    out = tmp_path / "out"
    out.mkdir()
    build_branch.merge(sections, copies, out, {"2026.12.1": "2026.12.0"}, "2026.12", "2027.1")
    cpp = (out / "bluetooth_proxy" / "bluetooth_proxy.cpp").read_text()
    assert cpp.startswith(build_branch.CPP_HEADER)
    assert "VERSION_CODE(2026, 12, 0) && ESPHOME_VERSION_CODE < VERSION_CODE(2026, 12, 2)" in cpp
    assert "VERSION_CODE(2026, 12, 2) && ESPHOME_VERSION_CODE < VERSION_CODE(2026, 13, 0)" in cpp
    assert "VERSION_CODE(2027, 1, 0) && ESPHOME_VERSION_CODE < VERSION_CODE(2027, 2, 0)" in cpp
    assert cpp.count("#endif  // section") == 3
    only_new = (out / "bluetooth_proxy" / "only_new.h").read_text()
    assert only_new.count("#endif  // section") == 1 and "2027, 1, 0" in only_new
    names = sorted(p.name for p in (out / "bluetooth_proxy").glob("_s*.py"))
    assert names == ["_s2026_12_0.py", "_s2026_12_2.py", "_s2027_01_0.py"]
    dispatcher = (out / "bluetooth_proxy" / "__init__.py").read_text()
    compile(dispatcher, "__init__.py", "exec")  # valid Python
    assert "((2026, 12, 2), '_s2026_12_2')" in dispatcher and "'2026.12.1': '2026.12.0'" in dispatcher
