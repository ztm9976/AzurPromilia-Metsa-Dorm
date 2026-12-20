"""Repository-relative inputs and generated reports for the Metsa fixtures."""
import locale
from pathlib import Path

# Lua 5.4 patterns use C byte classes. In a CP1252 Python host, %p and
# %c may classify individual UTF-8 bytes as punctuation/control characters.
# Each offline suite runs in a separate Python process. Leave the game alone.
locale.setlocale(locale.LC_CTYPE, "C")

if not __debug__:
    raise RuntimeError("Run these tests with Python assertions enabled.")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MOD = ROOT / "mods" / "atelier.metsa.retarget"
BOOTSTRAP = ROOT / "third_party" / "azurlua" / "bootstrap.lua"
OUTPUT = ROOT / "build" / "tests" / "metsa"


def report_path(filename):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    return OUTPUT / filename
