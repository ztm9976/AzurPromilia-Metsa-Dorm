"""Build the portable Windows release, without discovering or contacting a game."""
import argparse
import shutil
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from package_mods import ROOT, NOTICES, build_modules, digest, write_zip

VERSION = "v12.2.0"
RELEASE_NAME = f"AzurPromilia-Metsa-Dorm-{VERSION}-windows-x64"
SOURCE_NAME = f"AzurPromilia-Metsa-Dorm-{VERSION}-source"


def run(*args, env=None):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=ROOT, check=True, env=env)


def report(path):
    return json.loads((ROOT / path).read_text("utf-8-sig"))


def ps(script):
    # Use the built-in Windows PowerShell compiler environment.
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    # PS 7 can export an incompatible PSModulePath to Python child processes.
    env = dict(os.environ, PSModulePath=str(shell.parent / "Modules"))
    run(str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(ROOT / script), env=env)


def require(value, explanation):
    if not value:
        raise RuntimeError(explanation)


def checksums(files):
    return "".join(f"{digest(blob)}  {name}\n" for name, blob in sorted(files.items()))


def verify_release(path):
    with zipfile.ZipFile(path) as archive:
        manifest = archive.read("SHA256SUMS.txt").decode("utf-8")
        files = {f: archive.read(f) for f in archive.namelist() if f != "SHA256SUMS.txt"}
        require(len(files) + 1 == len(archive.namelist()), "Duplicate entries")
        require(manifest == checksums(files), "Mismatched manifest")
        require(archive.testzip() is None, "Failed ZIP check")


def source_package(dest):
    # Build from the same explicit list even outside a Git checkout.
    prefix = "AzurPromilia-Metsa-Dorm-" + VERSION
    names = (ROOT / "tools/source-files.txt").read_text("utf-8").splitlines()
    require(len(names) == len(set(names)) and "tools/source-files.txt" in names, "Invalid source list")
    files = {}
    for name in names:
        path = ROOT / name
        require(ROOT in path.resolve().parents and path.resolve() == path and path.is_file()
                and path.relative_to(ROOT).as_posix() == name
                and path.suffix.lower() not in (".exe", ".dll", ".log", ".zip", ".pdb", ".bak")
                and name.split("/")[0] not in ("build", "dist", ".git"), "Invalid source: " + name)
        files[prefix + "/" + name] = path.read_bytes()
    return write_zip(dest / (SOURCE_NAME + ".zip"), files)


def build(lua_only):
    require(__debug__ and not os.getenv("PYTHONOPTIMIZE"), "Run without Python optimization")
    require(lua_only or sys.platform == "win32", "Windows x64 required. For Lua use --lua-only")
    run(sys.executable, "-B", "-X", "utf8", "tools/lab_sources.py")
    require((ROOT / "LICENSE").read_bytes() == (ROOT / "third_party/cabbird/LICENSE").read_bytes(),
            "Cabbird license mismatch")
    archives = build_modules()
    require(len(archives) == 1, "The release must contain one mod")
    run(sys.executable, "-B", "-X", "utf8", "tests/metsa/run.py")
    summary = report("build/tests/metsa/summary.json")
    auto = report("build/tests/metsa/AutoStart.json")
    require(summary["total_suites"] == summary["passed_suites"] == 19, "Incomplete Metsa tests")
    require(auto["passed"] >= 57, "Missing cold-start checks")
    for stem, expected in auto["sha256"].items():
        src = ROOT / "mods/atelier.metsa.retarget" / (stem + ".lua")
        require(digest(src.read_bytes()) == expected, "Tests used different Lua source")
    for suite in ("contact", "mesh", "gpu", "switches", "integrate", "world", "pages"):
        run(sys.executable, "-B", "-X", "utf8", f"tests/lab_{suite}.py")
    contact = report("build/tests/lab_contact.json")
    mesh = report("build/tests/lab_mesh.json")
    require(contact["stocking_bridge_calls"] == 0 and contact["baseline_stocking_positions_unchanged"]
            and contact["frames"] >= 592 and mesh["cases"] >= 44, "Clothing regression")
    for suite in (contact, mesh):
        require(suite["status"] == "passed", "Missing clothing checks")
        for stem, expected in suite["source_sha256"].items():
            require(digest((ROOT / "mods/atelier.metsa.retarget" / (stem + ".lua")).read_bytes()) == expected,
                    "Tests used different clothing code")
    if lua_only:
        return
    ps("tests/Preference.ps1")
    tests = {"metsa": summary, "metsa_auto": auto["passed"], "preference_fixture": "passed",
             "skirt_frames": contact["frames"], "extra_stocking_calls": contact["stocking_bridge_calls"],
             "patch_cases": mesh["cases"], "clothing_combinations": 8}
    ps("panel/Build.ps1")
    ps("compare-panel/Build.ps1")
    panel = ROOT / "panel/artifacts"
    verification = report("panel/artifacts/verification.json")
    require(verification.get("scope") == "synthetic-only" and verification.get("passed", 0) >= 255,
            "Incomplete standalone panel checks")
    tests["panel"] = verification["passed"]
    files = {f"mods/{archives[0].name}": archives[0].read_bytes()}
    files["米砂·胧夜弥纱.exe"] = (panel / "米砂·胧夜弥纱.exe").read_bytes()
    files["米砂衣料对照.exe"] = (ROOT / "dist/米砂衣料对照.exe").read_bytes()
    files["LICENSE-AzurLua.txt"] = (ROOT / "panel/LICENSE-AzurLua.txt").read_bytes()
    for name in ("tools/Save-MetsaPreference.ps1", "docs/使用指南.md", "docs/实机验证.md",
                 "CHANGELOG.md", *NOTICES):
        files[name] = (ROOT / name).read_bytes()
    files["使用说明.txt"] = ("米砂·胧夜弥纱 v12.2.0\r\n请先阅读 docs/使用指南.md。只向管理器导入 mods 里的 ZIP。"
                        "\r\n默认开启裙摆碰撞和惯性，腰部补面关闭。换装面板和衣料面板都可选用。"
                        "\r\n源码与许可请参阅 NOTICE.md 和 LICENSE。"
                        "\r\n本包没有游戏、加载器或个人配置。\r\n").encode("utf-8-sig")
    checks = {"version": VERSION, "module": "atelier.metsa.retarget", "scope": "Offline fixtures only",
              "tests": tests, "panel": "passed"}
    files["checks.json"] = json.dumps(checks, ensure_ascii=False, indent=2).encode("utf-8")
    files["SHA256SUMS.txt"] = checksums(files).encode("utf-8")
    dest = ROOT / "dist"
    release = write_zip(dest / (RELEASE_NAME + ".zip"), files)
    verify_release(release)
    standalone = dest / archives[0].name
    shutil.copyfile(archives[0], standalone)
    require(standalone.read_bytes() == archives[0].read_bytes(), "Module copy failed")
    source = source_package(dest)
    manifest = checksums({p.name: p.read_bytes() for p in (release, standalone, source)})
    (dest / "SHA256SUMS.txt").write_text(manifest, encoding="utf-8", newline="\n")
    release.with_suffix(".sha256").write_text(checksums({release.name: release.read_bytes()}),
                                         encoding="utf-8", newline="\n")
    print(manifest, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lua-only", action="store_true", help="Package and test only the Lua module")
    build(parser.parse_args().lua_only)
