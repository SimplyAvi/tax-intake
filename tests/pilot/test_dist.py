"""Intent: the captain's brief asks to ship dist/pilot with install.sh and INSTALL.md, and (tax-roles plan) to keep one copy of the app source, so
dist is built, not committed. A fresh build must hold exactly the app source and every dependency the app needs locked, and the install script
must stop with a plain message when FileVault is off."""
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_dist  # noqa: E402


def python_sources(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")}


def test_a_fresh_build_holds_the_app_source_once_and_nothing_is_committed_under_dist(tmp_path):
    build_dist.build(tmp_path / "pilot", lock=False)
    built = tmp_path / "pilot" / "taipilot"
    source = ROOT / "taipilot"
    for rel in python_sources(source):
        assert (built / rel).read_bytes() == (source / rel).read_bytes(), rel
    extra = python_sources(built) - python_sources(source)
    assert all(rel.startswith("schemas/") for rel in extra), extra
    for name in ("install.sh", "INSTALL.md", "uv.lock", "pyproject.toml"):
        assert (tmp_path / "pilot" / name).stat().st_size > 0, name
    tracked = subprocess.run(["git", "ls-files", "dist"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert tracked == []


def test_the_shipped_lock_names_every_dependency_the_app_needs(tmp_path):
    build_dist.build(tmp_path / "pilot", lock=False)
    locked = {re.sub(r"[-_.]+", "-", p["name"]).lower() for p in tomllib.loads((tmp_path / "pilot" / "uv.lock").read_text())["package"]}
    wanted = tomllib.loads((tmp_path / "pilot" / "pyproject.toml").read_text())["project"]["dependencies"]
    needed = {re.sub(r"[-_.]+", "-", re.split(r"[<>=!~\[ ;]", d)[0]).lower() for d in wanted}
    assert needed <= locked, needed - locked


def test_the_install_script_is_valid_shell_and_refuses_to_run_without_filevault(tmp_path):
    build_dist.build(tmp_path / "pilot", lock=False)
    script = tmp_path / "pilot" / "install.sh"
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "fdesetup").write_text("#!/bin/sh\necho 'FileVault is Off.'\n")
    (fake / "fdesetup").chmod(0o755)
    env = {"PATH": f"{fake}:/usr/bin:/bin", "HOME": str(tmp_path), "TAI_HOME": str(tmp_path / "data")}
    r = subprocess.run(["bash", str(script), "--skip-model", "--no-launchagent"], capture_output=True, text=True, env=env)
    assert r.returncode == 1 and "FileVault is off" in r.stderr
    assert not (tmp_path / "data" / "app").exists()
