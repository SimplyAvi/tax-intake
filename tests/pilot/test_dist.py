"""Intent: the captain's brief asks to ship dist/pilot with install.sh and INSTALL.md. The committed folder must be what tools/build_dist.py builds
from the current source, and the install script must stop with a plain message when FileVault is off."""
import filecmp
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_dist  # noqa: E402


def differences(a: Path, b: Path):
    cmp = filecmp.dircmp(a, b, ignore=["__pycache__", "uv.lock"])
    out = [f"only in {a}: {n}" for n in cmp.left_only] + [f"only in {b}: {n}" for n in cmp.right_only] + [f"differs: {n}" for n in cmp.diff_files]
    for sub in cmp.subdirs.values():
        out += differences(Path(sub.left), Path(sub.right))
    return out


def test_the_committed_dist_folder_matches_a_fresh_build_of_the_source(tmp_path):
    build_dist.build(tmp_path / "pilot", lock=False)
    assert differences(ROOT / "dist" / "pilot", tmp_path / "pilot") == []
    assert (ROOT / "dist" / "pilot" / "uv.lock").stat().st_size > 0


def test_the_install_script_is_valid_shell_and_refuses_to_run_without_filevault(tmp_path):
    script = ROOT / "dist" / "pilot" / "install.sh"
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "fdesetup").write_text("#!/bin/sh\necho 'FileVault is Off.'\n")
    (fake / "fdesetup").chmod(0o755)
    env = {"PATH": f"{fake}:/usr/bin:/bin", "HOME": str(tmp_path), "TAI_HOME": str(tmp_path / "data")}
    r = subprocess.run(["bash", str(script), "--skip-model", "--no-launchagent"], capture_output=True, text=True, env=env)
    assert r.returncode == 1 and "FileVault is off" in r.stderr
    assert not (tmp_path / "data" / "app").exists()
