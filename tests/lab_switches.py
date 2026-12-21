# SPDX-License-Identifier: AGPL-3.0-only
"""The release keeps skirt motion enabled with any previous preset or hotkey."""
from itertools import product
from pathlib import Path
import unittest

from lupa.lua54 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "mods/atelier.metsa.retarget/switches.lua").read_text("utf-8-sig")
BOOTSTRAP = (ROOT / "third_party/azurlua/bootstrap.lua").read_text("utf-8-sig")
CTRL, SHIFT, ALT = 0x11, 0x10, 0x12
F7, F8, F9, F10, F11, F12 = range(0x76, 0x7C)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=8*1024*1024)
        self.s = self.vm.execute(SOURCE)
        self.keys, self.prefs, self.log = set(), {}, []
        self.reads = 0
        self.ctx = self.vm.table(log=self.log.append, key_down=lambda k: k in self.keys, setting=self.setting)
        self.live = self.s.init(self.ctx)
        self.same = self.vm.eval("rawequal")

    def setting(self, key, default):
        self.reads += 1
        return self.prefs.get(key, default)

    def verify(self, patch, rev):
        self.assertIs(self.live.collision, True)
        self.assertIs(self.live.inertia, True)
        self.assertIs(self.live.patch, patch)
        self.assertEqual(self.live.revision, rev)
        self.assertEqual(self.live.switch_id, "")
        self.assertEqual(self.reads, 0)

    def tick(self, *keys, patch=False, rev=0):
        self.keys = set(keys)
        self.assertTrue(self.same(self.live, self.s.poll(self.ctx, 1/60)))
        self.verify(patch, rev)

    def test_all_legacy_profiles_ignored(self):
        for bits in product("01", repeat=3):
            self.prefs = dict(zip(("collision", "patch", "inertia"), bits), switch_id="old")
            self.s.init(self.ctx)
            self.verify(False, 0)
            self.prefs.update(collision="0", patch="1", inertia="0", switch_id="new")
            for _ in range(60):
                self.tick()

    def test_removed_chords_cannot_change_skirt_or_waist(self):
        self.tick()
        for enabled in (False, True):
            if enabled:
                self.tick(CTRL, F10, patch=True, rev=1)
            for key in (F9, F11, F12):
                self.tick(patch=enabled, rev=int(enabled))
                self.tick(CTRL, key, patch=enabled, rev=int(enabled))

    def test_waist_requires_deliberate_press(self):
        for _ in range(60):
            self.tick(CTRL, F10)
        for key in (F7, F8, F9, F11, F12, SHIFT, ALT, 0x5B, 0x5C):
            self.tick()
            self.tick(CTRL, F10, key)
            self.tick(CTRL, F10)
        self.tick()
        self.tick(F10)
        self.tick(F10, CTRL)
        self.tick()
        for _ in range(60):
            self.tick(CTRL, F10, patch=True, rev=1)
        self.tick(patch=True, rev=1)
        self.tick(CTRL, F10, rev=2)
        self.s.init(self.ctx)
        self.verify(False, 0)

    def test_key_api_failure_does_not_change_effects(self):
        self.tick()
        down = self.ctx.key_down
        self.ctx.key_down = self.vm.eval("function() error('temporarily unavailable') end")
        self.tick()
        self.ctx.key_down = down
        self.tick(CTRL, F10)
        self.tick()
        self.tick(CTRL, F10, patch=True, rev=1)
        self.s.init(self.ctx)
        self.verify(False, 0)

    def test_loader_0214(self):
        self.vm.globals().module_source = SOURCE
        self.vm.execute("""
local id='atelier.metsa.retarget'
local entry=[[
 local switches=require('switches')
 return {
  on_start=function(ctx) ctx.game.observe(switches.init(ctx)) end,
  on_tick=function(ctx,dt) ctx.game.observe(switches.poll(ctx,dt)) end
 }
]]
keys={};reports={};reads=0
__AZML_GAME={observe=function(o) assert(not live or rawequal(o,live));live=o end}
__AZML_HOST={
 registry=function() return {{id=id,enabled=true,depends={},entry='main.lua'}} end,
 read=function(who,path)
  assert(who==id)
  return assert(({['main.lua']=entry,['switches.lua']=module_source})[path])
 end,
 config=function(who,key,fallback) reads=reads+1;return '0' end,
 key_down=function(vk) return keys[vk]==true end,
 log=function(who,msg) assert(who==id and #msg>0) end,
 report=function(who,state) assert(who==id);reports[#reports+1]=state end
}
""")
        self.vm.execute(BOOTSTRAP)
        self.vm.execute("""
for _,key in ipairs({0x78,0x7A,0x7B,0x79,0x7B,0x79}) do
 keys={}; __AZML_TICK(.1)
 keys[0x11],keys[key]=true,true
 local before=live.patch
 __AZML_TICK(.25)
 assert(live.collision and live.inertia and (live.patch~=before)==(key==0x79))
end
assert(reads==0 and not live.patch and live.revision==2)
assert(table.concat(reports,',')=='starting,running','unexpected status reports')
""")


if __name__ == "__main__":
    unittest.main(verbosity=2)
