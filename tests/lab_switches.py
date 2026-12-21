# SPDX-License-Identifier: AGPL-3.0-only
"""Synthetic input and configuration checks. Run with python -B tests/lab_switches.py."""
from itertools import combinations
from pathlib import Path
import unittest

from lupa.lua54 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "mods/atelier.metsa.retarget/switches.lua").read_text("utf-8-sig")
BOOTSTRAP = (ROOT / "third_party/azurlua/bootstrap.lua").read_text("utf-8-sig")
CTRL, SHIFT, ALT = 0x11, 0x10, 0x12
F7, F8, F9, F10, F11, F12 = range(0x76, 0x7C)
FIELDS = ("collision", "patch", "inertia")


def runtime():
    return LuaRuntime(register_eval=False, register_builtins=False, max_memory=8 * 1024 * 1024)


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.vm = runtime()
        self.switches = self.vm.execute(SOURCE)
        self.keys, self.saved, self.logs = set(), dict.fromkeys(FIELDS, "0"), []
        self.reads = 0
        self.ctx = self.vm.table(id="atelier.metsa.retarget", log=self.logs.append,
                                 key_down=lambda vk: vk in self.keys, setting=self.setting)
        self.current = self.switches.init(self.ctx)
        self.equal = self.vm.eval("rawequal")

    def setting(self, key, fallback):
        self.reads += 1
        return self.saved.get(key, fallback)

    def tick(self, *keys, dt=None):
        self.keys = set(keys)
        result = self.switches.poll(self.ctx, dt)
        self.assertTrue(self.equal(result, self.current))

    def press(self, key):
        self.tick()
        self.tick(CTRL, key)

    def expect(self, bits, revision, token=""):
        for field, bit in zip(FIELDS, bits, strict=True):
            self.assertIs(self.current[field], bit == "1", field)
        self.assertEqual(self.current.revision, revision)
        self.assertEqual(self.current.switch_id, token)

    def test_default_and_explicit_zero(self):
        self.saved.clear()
        self.switches.init(self.ctx)
        self.expect("101", 0)
        self.assertIn("裙摆碰撞开，腰部补面关，裙摆惯性开", self.logs[-1])
        self.saved.update(collision="0", inertia="0")
        self.tick()
        self.expect("000", 1)

    def test_baseline_and_independent_changes(self):
        self.expect("000", 0)
        for i, (key, bits) in enumerate(((F9, "100"), (F10, "110"), (F11, "111"),
                                         (F10, "101"), (F12, "000")), 1):
            self.press(key)
            self.expect(bits, i)
        self.press(F12)
        self.expect("000", 5)
        self.assertEqual(self.saved, dict.fromkeys(FIELDS, "0"))
        self.assertEqual(len(self.logs), 6)
        self.assertTrue(all("米砂对比" in line for line in self.logs))

    def test_startup_hold_and_rearm(self):
        for _ in range(90):
            self.tick(CTRL, F9, dt=1/60)
        self.expect("000", 0)
        self.tick(CTRL)
        for _ in range(90):
            self.tick(CTRL, F9, dt=1/60)
        self.tick(F9)
        self.tick(CTRL, F9)
        self.tick(CTRL, F10)
        self.expect("100", 1)
        self.tick(CTRL)
        self.tick(CTRL, F9)
        self.expect("000", 2)

    def test_only_exact_chords(self):
        self.press(F11)
        for key in (F9, F10, F11, F12):
            self.tick()
            self.tick(key)
            self.tick(CTRL, key)
            for other in (F7, F8, SHIFT, ALT, 0x5B, 0x5C):
                self.tick()
                self.tick(CTRL, key, other)
                self.tick(CTRL, key)
            self.expect("001", 1)
        for a, b in combinations((F9, F10, F11, F12), 2):
            self.tick()
            self.tick(CTRL, a, b)
            self.tick(CTRL, b)
            self.expect("001", 1)

    def test_individual_ini_edits_and_reinitialization(self):
        self.saved.update(collision="1", patch="true", inertia="01")
        self.assertTrue(self.equal(self.switches.init(self.ctx), self.current))
        self.expect("100", 0)
        self.press(F9)
        self.press(F11)
        self.expect("001", 2)
        self.saved["patch"] = "1"
        self.tick()
        self.expect("011", 3)
        self.saved["collision"] = "0"
        self.tick()
        self.expect("011", 3)
        self.saved["collision"] = "1"
        self.tick()
        self.expect("111", 4)
        self.press(F12)
        self.tick()
        self.expect("000", 5)
        self.switches.init(self.ctx)
        self.expect("110", 0)

    def test_fresh_panel_token_overrides_temporary_values(self):
        self.saved.update(collision="1", patch="1", switch_id="000000000001")
        self.tick()
        self.expect("110", 1, "000000000001")
        self.press(F11)
        self.tick()
        self.expect("111", 2, "000000000001")
        self.saved["switch_id"] = "面板重读"
        self.tick(CTRL, F9)
        self.expect("110", 3, "面板重读")
        self.tick(CTRL, F9)
        self.expect("110", 3, "面板重读")
        self.saved["switch_id"] = "next"
        self.tick()
        self.expect("110", 4, "next")
        self.press(F9)
        self.saved.pop("switch_id")
        self.tick()
        self.expect("010", 6)
        self.assertTrue(all("面板重读" not in msg for msg in self.logs))

    def test_save_during_read_is_retried_without_partial_state(self):
        self.saved.update(collision="1", switch_id="old")
        self.tick()
        self.expect("100", 1, "old")

        def racing_read(key, default):
            if key == "patch":
                self.saved.update(collision="0", patch="1", inertia="1", switch_id="new")
            return self.setting(key, default)

        self.ctx.setting = racing_read
        self.tick(dt=0.25)
        self.expect("100", 1, "old")
        self.tick(dt=0.001)
        self.expect("011", 2, "new")

    def test_setting_poll_interval_and_per_frame_keys(self):
        initial = self.reads
        self.saved["inertia"] = "1"
        for _ in range(11):
            self.tick(dt=1/60)
        self.assertEqual(self.reads, initial)
        self.expect("000", 0)
        self.tick(dt=1/60)
        self.expect("001", 1)
        self.tick(CTRL, F10, dt=1/60)
        self.expect("011", 2)

    def test_transient_api_failure_preserves_state(self):
        unavailable = self.vm.eval("function() error('temporarily unavailable') end")
        self.press(F9)
        self.ctx.setting = unavailable
        self.tick()
        self.expect("100", 1)
        self.ctx.setting = self.setting
        self.ctx.key_down = unavailable
        self.saved["patch"] = "1"
        self.tick()
        self.expect("110", 2)
        self.ctx.key_down = lambda vk: vk in self.keys
        self.ctx.log = unavailable
        self.tick(CTRL, F12)
        self.expect("110", 2)
        self.press(F12)
        self.expect("000", 3)

    def test_loader_0214(self):
        # Run the real sandbox and key/config forwarding with a tiny test entry.
        lua = runtime()
        lua.globals().module_source = SOURCE
        lua.execute("""
local id='atelier.metsa.retarget'
local entry=[[
 local switches=require('switches')
 return {
  on_start=function(ctx) ctx.game.observe(switches.init(ctx)) end,
  on_tick=function(ctx,dt) ctx.game.observe(switches.poll(ctx,dt)) end
 }
]]
keys={};opts={patch='1',inertia='0',collision='0'};reports={}
__AZML_GAME={observe=function(o) assert(not live or rawequal(o,live));live=o end}
__AZML_HOST={
 registry=function() return {{id=id,enabled=true,depends={},entry='main.lua'}} end,
 read=function(who,path)
  assert(who==id)
  return assert(({['main.lua']=entry,['switches.lua']=module_source})[path])
 end,
 config=function(who,key,fallback) assert(who==id);return opts[key] or fallback end,
 key_down=function(vk) return keys[vk]==true end,
 log=function(who,msg) assert(who==id and #msg>0) end,
 report=function(who,state) assert(who==id);reports[#reports+1]=state end
}
""")
        lua.execute(BOOTSTRAP)
        lua.execute("""
assert(live.patch and not live.inertia and not live.collision)
__AZML_TICK(0.01)
keys[0x11],keys[0x7A]=true,true
__AZML_TICK(0.01)
assert(live.patch and live.inertia and live.revision==1)
opts.switch_id='panel'
__AZML_TICK(0.21)
assert(live.patch and not live.inertia and live.switch_id=='panel')
assert(table.concat(reports,',')=='starting,running','unexpected status reports')
""")


if __name__ == "__main__":
    unittest.main(verbosity=2)
