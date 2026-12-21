# SPDX-License-Identifier: AGPL-3.0-only
"""Verify six local Cabbird files and decode only the three Metsa rule inputs."""

from hashlib import sha1
from io import BytesIO
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1] / "third_party/cabbird"
COMMIT = "3ec8d6183a151bec275d3daf6bace87d703713b1"
FILES = {
    "LICENSE",
    "plugins/SpecialDormOutfit/NOTICE",
    "third_party/licenses/nlohmann-json-LICENSE.txt",
    "plugins/SpecialDormOutfit/assets/misha-garment-motion.cbor",
    "plugins/SpecialDormOutfit/assets/misha-mesh-partitions.cbor",
    "plugins/SpecialDormOutfit/assets/misha-skin-tone.cbor",
}


def decode(raw):
    """Read the definite-length CBOR types used in the pinned profiles."""
    buf = BytesIO(raw)

    def take(n):
        block = buf.read(n)
        if len(block) != n:
            raise ValueError("truncated CBOR")
        return block

    def read(depth=0):
        if depth >= 48:
            raise ValueError("CBOR nesting limit exceeded")
        header = take(1)[0]
        kind, arg = header >> 5, header & 31
        if kind == 7:
            if arg in (20, 21, 22):
                return (False, True, None)[arg - 20]
            if arg in (25, 26, 27):
                return struct.unpack({25: ">e", 26: ">f", 27: ">d"}[arg], take(1 << (arg - 24)))[0]
            raise ValueError("unsupported simple CBOR value")
        if arg > 27:
            raise ValueError("unsupported CBOR length")
        if arg >= 24:
            arg = int.from_bytes(take(1 << (arg - 24)), "big")
        if kind == 0:
            return arg
        if kind == 1:
            return -1 - arg
        if arg > len(raw):
            raise ValueError("invalid CBOR length")
        if kind == 3:
            return take(arg).decode("utf-8")
        if kind == 4:
            return [read(depth + 1) for _ in range(arg)]
        if kind == 5:
            return {read(depth + 1): read(depth + 1) for _ in range(arg)}
        raise ValueError("unsupported CBOR type")

    result = read()
    if buf.read(1):
        raise ValueError("trailing CBOR data")
    return result


def run():
    info = json.loads((ROOT / "upstream.json").read_bytes())
    if info["tag"] != "v1.6.1" or info["commit"] != COMMIT or set(info["files"]) != FILES:
        raise ValueError("unexpected upstream manifest")
    outputs = {}
    for key in sorted(FILES):
        source = ROOT / key.removeprefix("plugins/")
        if source.resolve(strict=True) != source:
            raise ValueError(f"unexpected source path {key}")
        raw = source.read_bytes()
        blob_id = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if blob_id != info["files"][key]:
            raise ValueError(f"upstream blob mismatch for {key}")
        if source.suffix == ".cbor":
            target = source.with_suffix(".json")
            if target.is_symlink() or target.resolve() != target:
                raise ValueError(f"unexpected generated path {target.name}")
            # lab_mesh.py pins the original Windows JSON digest, including CRLF.
            text = json.dumps(decode(raw), separators=(",", ":"), allow_nan=False)
            outputs[target] = (text + "\r\n").encode("utf-8")

    for target, data in outputs.items():
        target.write_bytes(data)
    print(f"Cabbird {COMMIT}: verified {len(FILES)} local files, generated {len(outputs)} profiles.")


if __name__ == "__main__":
    run()
