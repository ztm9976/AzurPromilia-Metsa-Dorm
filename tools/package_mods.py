"""Pack the standalone Lua module. Never read an installed client."""
import configparser
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/mods"
FILES = {
    "atelier.metsa.retarget": ("12.2.0", "look.lua main.lua mapping.lua mod.ini offset.lua world.lua "
                              "contact.lua contact_data.lua gpu_read.lua patchmesh.lua patchmesh_data.lua switches.lua"),
}
NOTICES = ("LICENSE", "NOTICE.md", "third_party/azurlua/LICENSE",
           "third_party/azurlua/DISCLAIMER.md", "third_party/cabbird/SpecialDormOutfit/NOTICE",
           "third_party/cabbird/third_party/licenses/nlohmann-json-LICENSE.txt")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_zip(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, data in entries.items():
            entry = ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            entry.create_system = 0
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as archive:
        if archive.testzip() or archive.namelist() != list(entries):
            raise ValueError(f"Corrupted archive: {path.name}")
        for key, data in entries.items():
            if archive.read(key) != data:
                raise ValueError(f"Checksum mismatch: {key}")
    return path


def build_modules():
    archives = []
    for mod, (version, names) in FILES.items():
        src = ROOT / "mods" / mod
        if sorted(p.name for p in src.iterdir()) != sorted(names.split()):
            raise ValueError(f"Unexpected or missing files in {mod}")
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string((src / "mod.ini").read_text("utf-8-sig"))
        opts = cfg["mod"]
        if (opts["id"], opts["version"], opts["entry"], opts.getboolean("enabled")) != (
                mod, version, "main.lua", False):
            raise ValueError(f"Unexpected metadata for {mod}")
        files = {}
        for name in names.split():
            path = src / name
            if path.is_symlink() or not path.is_file() or path.resolve().parent != src.resolve():
                raise ValueError(f"Unexpected source: {name}")
            files[f"{mod}/{name}"] = path.read_bytes()
        for notice in NOTICES:
            files[f"{mod}/{notice}"] = (ROOT / notice).read_bytes()
        files[f"{mod}/使用指南.md"] = (ROOT / "docs/使用指南.md").read_bytes()
        out = write_zip(OUT / f"{mod}-{version}.zip", files)
        archives.append(out)
        print(digest(out.read_bytes()), out.name)
    return archives


if __name__ == "__main__":
    build_modules()
