"""Build the display-only Metsa contact subset. No live model or client input.

SPDX-License-Identifier: AGPL-3.0-only
Copyright (C) 2026 Lazarites. Modified Python adaptation, 2026.
Original data and algorithm by Lazarites, CabbirdAP/Cabbird v1.6.1
plugins/SpecialDormOutfit, upstream commit 3ec8d6183a151bec275d3daf6bace87d703713b1.
Changes: select only skirt helpers, intern vertices, faces and anchors,
validate and flatten influences for the Lua display rig. See third_party/cabbird.
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "third_party/cabbird/SpecialDormOutfit/assets/misha-garment-motion.json"
DEST = ROOT / "mods/atelier.metsa.retarget/contact_data.lua"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def triple(p):
    require(len(p) == 3 and all(math.isfinite(x) and abs(x) < 4 for x in p), "invalid vector")
    return tuple(p)


def literal(x):
    if isinstance(x, str):
        require(re.fullmatch("[A-Za-z0-9]+", x), "invalid rig name")
        return "'" + x + "'"
    if isinstance(x, (list, tuple)):
        return "{" + ",".join(literal(v) for v in x) + "}"
    if isinstance(x, int):
        return str(x)
    return format(x, ".8g")


def generate(doc):
    require(doc["prefab"] == "pre_1_05_107004" and doc["unit"] == 105008 and
            doc["schemaVersion"] == 1 and not doc["externalMotion"], "wrong motion profile")
    anchors, vertices, faces, helpers = {}, {}, {}, []
    names = set()
    for name in ("Hips", "LeftUpLeg", "LeftLeg", "LeftFoot", "RightUpLeg", "RightLeg", "RightFoot"):
        anchors[name] = len(anchors) + 1

    def weights(row):
        w = row["weights"]
        total = sum(w.values())
        require(1 <= len(w) <= 8 and abs(total - 1) < .001, "invalid palette")
        result = []
        for name, value in sorted(w.items()):
            require(0 <= value <= 1, "invalid influence")
            result.extend((anchors.setdefault(name, len(anchors) + 1), value / total))
        return tuple(result)

    # Keep both leg capsules as read-only collision references for the hem.
    # The baseline's fitted stockings are not collision targets.
    pattern = re.compile(r"(Left|Right)ClothSkirt[ABC]0[12]")
    for h in doc["helpers"]:
        name = h["bone"]
        if not pattern.fullmatch(name):
            continue
        require(name not in names and not h.get("preserveRestGap") and not h.get("contactProxies"),
                "unexpected helper profile")
        require(all(abs(a - 1) < 1e-5 for a in triple(h["scale"])), "unsupported scaling")
        names.add(name)
        kind = 3 if h["free"] else 2
        require(h["kind"] == "skirt" and (kind == 3) == name.endswith("02"), "helper kind mismatch")
        if kind == 3:
            d = h["dynamics"]
            require(all(abs(d[k] - x) < 1e-5 for k, x in
                        dict(stiffness=150, damping=22, maxOffset=.018, waistFollow=.85).items()),
                    "unknown spring configuration")
        triangles = []
        for surface in h["surfaces"]:
            ids = []
            for v in surface["vertices"]:
                vertex = triple(v["position"]) + triple(v["normal"]) + weights(v)
                ids.append(vertices.setdefault(vertex, len(vertices) + 1))
            require(len(ids) == len(set(ids)) == 3, "invalid triangle")
            triangles.append(faces.setdefault(tuple(ids), len(faces) + 1))
        require(1 <= len(triangles) <= 8, "invalid neighborhood")
        gap = .014 if h.get("frontPanel") else .008
        helpers.append((name, kind, gap, triple(h["proxyLocal"]), weights(h), triangles))
    require(len(helpers) == 11 and "RightClothSkirtB02" not in names, "unexpected helper layout")
    require(len(faces) == 41 and len(vertices) == 104 and len(anchors) == 29, "unexpected profile revision")
    out = ["-- SPDX-License-Identifier: AGPL-3.0-only",
           "-- Copyright (C) 2026 Lazarites. Modified indexed data, 2026.",
           "-- Generated with tools/lab_contact.py from Lazarites, CabbirdAP/Cabbird v1.6.1.",
           "-- Metsa only. Indexed surface references for six skirt roots and five hem tips.",
           "return {anchors=" + literal(list(anchors)) + ","]
    for key, items in [("vertices", vertices), ("faces", faces), ("helpers", helpers)]:
        out.append(key + "={")
        out.extend(literal(item) + "," for item in items)
        out.append("},")
    out.append("}")
    result = "\n".join(out) + "\n"
    require(len(result.encode("utf-8")) < 160 * 1024, "contact data over budget")
    return result


if __name__ == "__main__":
    text = generate(json.loads(RULES.read_text("utf-8-sig")))
    DEST.write_bytes(text.encode("utf-8"))
    print(f"{DEST.name} {len(text)} bytes")
