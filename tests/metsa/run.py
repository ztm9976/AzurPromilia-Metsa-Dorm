"""Run one or more Metsa fixture suites in isolated Python processes."""
import argparse
import json
import subprocess
import sys

sys.dont_write_bytecode = True
from _paths import HERE, ROOT, OUTPUT, report_path

SUITES = (
    "AutoStart", "Combined", "Dense", "Early", "Flex", "Garment", "Lifecycle",
    "Mapping", "MenuRoundtrip", "MenuStart", "PageHost", "Pages", "Radial",
    "Render", "Repeat", "Resident", "Slow", "Support", "Transfer",
)


def run_suite(name):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(HERE / (name + ".py"))],
        cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        print(result.stdout[-2000:] + result.stderr, file=sys.stderr)
        return False
    report = OUTPUT / (name + ".json")
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Cannot read report for {name}: {exc}", file=sys.stderr)
        return False
    if not isinstance(data, dict) or not data:
        print(f"Empty report for {name}", file=sys.stderr)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suites", nargs="*", metavar="SUITE",
                        help="Default is all suites. Available: " + ", ".join(SUITES))
    selected = parser.parse_args().suites or SUITES
    invalid = sorted(set(selected).difference(SUITES))
    if invalid:
        parser.error("Unknown suite: " + ", ".join(invalid))
    try:
        from lupa.lua54 import LuaRuntime  # noqa: F401
        if "Mapping" in selected:
            import numpy  # noqa: F401
    except ImportError as exc:
        parser.error(f"{exc}. Install dependencies with python -m pip install lupa numpy")
    results = {}
    for name in dict.fromkeys(selected):
        passed = run_suite(name)
        results[name] = passed
        print("PASS" if passed else "FAIL", name, flush=True)
    passed = sum(results.values())
    summary = {"passed_suites": passed, "total_suites": len(results), "suites": results}
    report_path("summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{passed}/{len(results)} synthetic suites passed. Reports in build/tests/metsa/")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
