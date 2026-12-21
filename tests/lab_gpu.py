# SPDX-License-Identifier: AGPL-3.0-only
"""Exercise gpu_read.lua against synthetic buffers. Run with python -B tests/lab_gpu.py."""

import base64
from pathlib import Path
import struct
import unittest

from lupa.lua54 import LuaRuntime


MOD = Path(__file__).resolve().parents[1] / "mods/atelier.metsa.retarget"
COUNT = 14787
LUA = LuaRuntime(unpack_returned_tuples=True)
GPU = LUA.execute((MOD / "gpu_read.lua").read_text(encoding="utf-8"))
PATCH = LUA.execute((MOD / "patchmesh_data.lua").read_text(encoding="utf-8"))
IDS = list(PATCH.refs.values())

# The only suspension point is the module's own checkpoint. Inspect the host's
# open buffers while the real Lua coroutine is suspended, including on close.
START = LUA.eval("""
function(read, ctx, ids)
    local co = coroutine.create(function()
        return read(ctx, {}, "display", ids, function() coroutine.yield() end)
    end)
    return function(cancel)
        if cancel then return coroutine.close(co) end
        local ok, points, err = coroutine.resume(co)
        if not ok then error(points) end
        return coroutine.status(co), points, err
    end
end
""")

# Per-attribute tuples are stream, byte offset, Unity format, dimension.
SPLIT = ({0: 16, 1: 16, 3: 8}, [(0, 4, 0, 3), (1, 0, 1, 3), (1, 8, 1, 4), (3, 4, 2, 4)])
PACKED = ({0: 44}, [(0, 0, 0, 3), (0, 12, 0, 3), (0, 24, 0, 4), (0, 40, 2, 4)])
NORMALIZED = ({0: 28}, [(0, 0, 1, 3), (0, 8, 3, 3), (0, 12, 5, 4), (0, 20, 4, 4)])


def samples(i, fmt, dim):
    # Independent reference, including half subnormals, negative values,
    # normalized integer endpoints and a non-opaque alpha.
    values = (
        (i / 177.0, -i / 16384, -0.75, 1.0),
        (i / 15123, -2**-24, 2**-14, -1.0),
        (i % 256, 255, 0, (i + 17) % 256),
        (-128, i % 127, 127, 0),
        (0, i, 65535, 32768),
        (-32768, 32767, -i, i),
    )[fmt][:dim]
    codec = struct.Struct("<" + "feBbHh"[fmt] * dim)
    raw = codec.pack(*values)
    if fmt <= 1:
        return raw, codec.unpack(raw)
    divisor = (255, 127, 65535, 32767)[fmt - 2]
    return raw, [max(-1, v / divisor) for v in values]


class Host:
    def __init__(self, layout=SPLIT, fault=None):
        self.strides, self.attrs = (x.copy() for x in layout)
        self.fault = fault
        self.acquired, self.disposed, self.reads, self.regions = [], [], [], []
        self.buffers = {s: bytearray(b"\xff") * (COUNT * stride) for s, stride in self.strides.items()}
        self.expected = {i: [] for i in IDS}
        for i in IDS:
            for stream, offset, fmt, dim in self.attrs:
                pos = i * self.strides[stream] + offset
                raw, expected = samples(i, fmt, dim)
                self.buffers[stream][pos:pos + len(raw)] = raw
                self.expected[i].extend(expected)

    def start(self, ids=IDS):
        game = LUA.table(invoke=self.invoke, find=lambda ns, name: ns + "." + name,
                         reflection_type=lambda name: name)
        return START(GPU.anchors, LUA.table(game=game), LUA.table_from(ids))

    def invoke(self, obj, method, signature, *args):
        if method == "Dispose":
            self.disposed.append(obj)
        if method == self.fault:
            raise RuntimeError("fixture failure in " + method)
        if obj == "display":
            if method == "get_vertexCount":
                return COUNT - int(self.fault == "wrong_mesh")
            index, = args
            if method == "HasVertexAttribute":
                return self.fault != "missing"
            if method.startswith("GetVertexAttribute"):
                field = ("Stream", "Offset", "Format", "Dimension").index(
                    method.removeprefix("GetVertexAttribute"))
                return self.attrs[index][field]
            if method == "GetVertexBufferStride":
                return self.strides.get(index, 16)
            if method == "GetVertexBuffer":
                if self.fault == "absent":
                    return None
                self.acquired.append(index)
                return index
        elif method == "CreateInstance" and obj == "System.Array":
            dtype, size = args
            if dtype != "System.Byte":
                raise ValueError(dtype)
            return {"size": size}
        elif method == "get_count":
            return COUNT - int(self.fault == "wrong_size")
        elif method == "get_stride":
            return self.strides[obj]
        elif method == "GetData":
            if self.fault == "second_read" and len(self.reads) == 1:
                raise RuntimeError("interrupted second stream")
            target, = args
            if list(signature.values()) != ["System.Array"] or len(self.buffers[obj]) != target["size"]:
                raise ValueError("unexpected GetData call")
            self.reads.append(obj)
            target["stream"] = obj
            return
        elif method == "Dispose":
            return
        elif method == "ToBase64String" and obj == "System.Convert":
            data, offset, size = args
            stream = data["stream"]
            stride = self.strides[stream]
            if offset % stride or size % stride or not 0 < size <= 96 * stride:
                raise ValueError("unaligned or oversized range")
            if self.acquired != self.disposed or not (0 <= offset < offset + size <= data["size"]):
                raise ValueError("live buffer or invalid range")
            self.regions.append((stream, offset, size))
            encoded = base64.b64encode(self.buffers[stream][offset:offset + size]).decode("ascii")
            if callable(self.fault):
                return self.fault(encoded)
            return encoded[:-4] if self.fault == "short" else encoded
        raise ValueError(f"unexpected call {obj}.{method}")


class GpuReaderTests(unittest.TestCase):
    def read(self, host, ids=IDS, cancel_after=None):
        resume = host.start(ids)
        checks = 0
        while True:
            state, points, error = resume(False)
            self.assertEqual(host.acquired, host.disposed)
            if state == "dead":
                return points, error
            checks += 1
            self.assertEqual(checks, len(host.acquired))
            if checks == cancel_after:
                self.assertTrue(resume(True))
                self.assertEqual(host.acquired, host.disposed)
                return None, "cancelled"

    def test_patch_anchors(self):
        self.assertEqual(len(IDS), 187)
        self.assertEqual(IDS, sorted({r[1] for r in PATCH.rows.values()}))
        self.assertEqual((IDS[0], IDS[-1]), (6, 14588))

    def test_decoded_channels(self):
        for layout in (SPLIT, PACKED, NORMALIZED):
            with self.subTest(layout=layout):
                host = Host(layout)
                points, error = self.read(host)
                self.assertIsNone(error)
                self.assertCountEqual(host.acquired, host.strides.keys())
                self.assertEqual(host.reads, host.acquired)
                self.assertEqual(sorted(points.keys()), IDS)
                for i in IDS:
                    self.assertEqual(len(points[i]), 14)
                    for j, expected in enumerate(host.expected[i], 1):
                        self.assertAlmostEqual(points[i][j], expected, delta=1e-12, msg=f"{i}:{j}")

    def test_cancel_at_each_stream(self):
        for n in range(1, len(SPLIT[0]) + 1):
            host = Host()
            self.assertEqual(self.read(host, cancel_after=n), (None, "cancelled"))
            self.assertEqual(len(host.reads), n)
            self.assertNotIn(host.reads[-1], [stream for stream, _, _ in host.regions])

    def rejected(self, host, acquired, ids=IDS):
        points, error = self.read(host, ids)
        self.assertIsNone(points)
        self.assertTrue(error)
        self.assertEqual(len(host.acquired), acquired)

    def test_failures_before_acquisition(self):
        for fault in ("wrong_mesh", "missing", "CreateInstance", "GetVertexBuffer", "absent"):
            with self.subTest(fault=fault):
                self.rejected(Host(fault=fault), 0)
        for ids in (IDS[:-1], IDS[::-1], [-1] + IDS[1:], [IDS[1]] + IDS[1:],
                    [1.5] + IDS[1:], IDS[:-1] + [COUNT]):
            self.rejected(Host(), 0, ids)

    def test_invalid_layout(self):
        for descriptor in ((0, 4, 6, 3), (0, 4, -1, 3), (0, 4, 0, 2), (0, 5, 0, 3),
                           (0, -1, 0, 3), (-1, 4, 0, 3), (8, 4, 0, 3)):
            with self.subTest(descriptor=descriptor):
                host = Host()
                host.attrs[0] = descriptor
                self.rejected(host, 0)
        host = Host()
        host.strides[0] = 257
        self.rejected(host, 0)

    def test_overlap_within_stream(self):
        for offset in (0, 4):
            host = Host()
            host.attrs[2] = (1, offset, 1, 4)
            self.rejected(host, 0)

    def test_invalid_base64(self):
        for prefix in ("!AAA", "A!AA", "AA!A", "AAA!", "AA=A", "AAA="):
            with self.subTest(prefix=prefix):
                self.rejected(Host(PACKED, fault=lambda s: prefix + s[4:]), 1)
        # A later block requires padding. Remove just that marker and keep
        # its encoded length unchanged to exercise the final quartet.
        self.rejected(Host(PACKED, fault=lambda s: s[:-1] + "A" if s.endswith("=") else s), 1)

    def test_failures_after_acquisition(self):
        for fault in ("get_count", "get_stride", "wrong_size", "GetData", "Dispose", "ToBase64String", "short"):
            with self.subTest(fault=fault):
                self.rejected(Host(fault=fault), 1)
        self.rejected(Host(fault="second_read"), 2)

    def test_invalid_sample(self):
        for layout, fmt in ((PACKED, "<f"), (NORMALIZED, "<e")):
            for value in (float("nan"), float("inf"), -100.0):
                with self.subTest(fmt=fmt, value=value):
                    host = Host(layout)
                    struct.pack_into(fmt, host.buffers[0], IDS[-1] * host.strides[0], value)
                    self.rejected(host, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
