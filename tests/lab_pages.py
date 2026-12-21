"""SPDX-License-Identifier: AGPL-3.0-only. Exercise the release controls on both page owners."""
from lab_integrate import F, sources, vm

def run():
    page=F/'Pages.py'
    scope={'__file__':str(page)}
    exec(page.read_text('utf8').split('\nout={}',1)[0],scope)
    lua=scope['suite'].replace("local L=env.require('look')",r"""
env.azml={id='atelier.metsa.retarget'}
local L=env.require('look')
local C,P=env.require('contact'),env.require('patchmesh')
local contactN,patchN,cleaned,owner=0,0,0,nil
function C.prepare(ctx,s,b)
 assert(s.page and s.cloth and s.views and #s.views==10 and b.LeftLeg)
 owner=s
 return {helpers={},touched=0},'mock'
end
function C.drive(g,s,dt)
 assert(s==owner and s.options.collision and s.options.inertia)
 contactN=contactN+1
 return true
end
function P.sync(ctx,s,on,allowed)
 if on then
  assert(s==owner and allowed and s.step=='跟随')
  if not s.patchmesh then s.patchmesh={};patchN=patchN+1 end
 end
 return on,on and 'on' or 'off'
end
function P.clear(ctx,s)
 if s.patchmesh then s.patchmesh=nil;cleaned=cleaned+1 end
 return true
end
""")
    lua=lua.replace("local frame0=frame",r"""
local frame0=frame
local key,report
local legacy={collision='0',inertia='0',patch='1',switch_id='old_lab_start'}
local legacyReads=0
local originalSetting=ctx.setting
ctx.setting=function(k,d)
 if legacy[k] then legacyReads=legacyReads+1;return legacy[k] end
 if originalSetting then return originalSetting(k,d) end
 return d
end
ctx.key_down=function(k)return k==key or k==0x11 end
ctx.write_state=function(n,v) assert(n=='cloth.json');report=v end
L.initCompare(ctx)
L.pollCompare(ctx,.1)
""")
    lua=lua.replace("assert(constraint.item.get_sourceTransform==base.get_transform)",r"""
 assert(constraint.item.get_sourceTransform==base.get_transform)
 local oldview=view
 local function choose(input,want)
  local before=contactN
  for j=1,3 do
   key=j==1 and input or nil
   frame=frame+1
   L.pollCompare(ctx,1/60)
   assert(L.pageTick(ctx,t,1/60,true))
   L.publishCompare(ctx,'waiting_world')
   assert(report:find('"version":"12.2.0"',1,true),report)
   assert(report:find('"scene":"'..(isteam and 'formation' or 'character')..'"',1,true),report)
   assert(report:find('"applied":"'..want..'"',1,true),report)
   assert(report:find('"requested":"'..want..'"',1,true),report)
   assert(report:find('"switch_id":""',1,true),report)
   assert(contactN==before+j and legacyReads==0)
   assert(view==oldview and acquired==1 and disposed==0 and hideCount==8)
  end
 end
 assert(contactN>0 and patchN==0)
 choose(nil,'101')
 for _,v in ipairs({0x78,0x7A,0x7B}) do choose(v,'101') end
 assert(patchN==0)
 choose(0x79,'111')
 legacy.patch,legacy.switch_id='0','old_lab_update'
 for _,v in ipairs({0x78,0x7A,0x7B}) do choose(v,'111') end
 choose(nil,'111')
 choose(0x79,'101')
 assert(patchN==1 and legacyReads==0)
""")
    lua=lua.replace('assert(acquired==disposed)','assert(acquired==disposed and cleaned==1)')
    for mode in ('role','team'):
        host=vm()
        result=dict(host.execute(lua,host.table_from(sources),'fast_reload',mode))
        assert result['acquired']==result['disposed']==1 and result['hidden']==8
        print(mode,result)

if __name__=='__main__':run()
