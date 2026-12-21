"""Metsa release. Simulated loader and lifecycle, no game access. AGPL-3.0-only."""
from pathlib import Path
import sys, json
from lupa.lua54 import LuaRuntime

R=Path(__file__).resolve().parents[1]
F=R/'tests'/'metsa'
sys.path.insert(0,str(F))
mod=R/'mods'/'atelier.metsa.retarget'
lab='atelier.metsa.retarget'
sources={p.stem:p.read_text('utf-8-sig') for p in mod.glob('*.lua')}
assert len(sources)==11 and all(0<len(x.encode())<768*1024 for x in sources.values())
def vm():
    return LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)

def boot(auto):
    lua=vm()
    lua.globals().files=lua.table_from({k+'.lua':v for k,v in sources.items()})
    lua.globals().auto=auto
    lua.globals().module_id=lab
    lua.execute("""
local id=module_id
loading=true; statuses={}; loaded={}; receipts={}
__AZML_HOST={
 registry=function()return {{id=id,enabled=loading,entry='main.lua',depends={}}}end,
 read=function(who,f) assert(who==id);loaded[f]=true;return assert(files[f])end,
 log=function(who,line) assert(who==id) end,
 write_state=function(who,k,line)
  assert(who==id and k=='cloth.json')
  receipts[#receipts+1]=line
 end,
 config=function(who,k,default) assert(who==id);return k=='auto_outfit' and auto and 'metsa_107004_11a' or default end,
 key_down=function(vk)return false end,
 report=function(who,s,m) assert(who==id);statuses[#statuses+1]=s;if s=='failed' then error(m) end end
}
__AZML_GAME={find=function() return nil end}
""")
    lua.execute((R/'third_party/azurlua/bootstrap.lua').read_text('utf-8'))
    lua.execute("""
assert(loaded['world.lua'] and loaded['contact.lua'] and loaded['contact_data.lua'] and loaded['patchmesh.lua'])
assert(loaded['switches.lua'] and not loaded['patchmesh_data.lua'])
for i=1,10 do __AZML_TICK(.1) end
assert(not loaded['patchmesh_data.lua'] and not loaded['gpu_read.lua'])
assert(statuses[#statuses]~='failed' and statuses[#statuses]~='blocked')
loading=false
__AZML_TICK(.6)
assert(statuses[#statuses]=='disabled',table.concat(statuses,','))
""")
    receipt=json.loads(list(lua.globals().receipts.values())[-1])
    assert receipt['version']=='12.2.0'
    assert receipt['requested']=='101' and receipt['applied']=='000' and receipt['scene']=='idle'
    assert receipt['phase']=='waiting_world'


# A single world actor keeps its skirt simulation through every hotkey and
# stale lab INI update. Only Ctrl+F10 may temporarily change the waist mesh.
CYCLE = r"""
 if scenario=='compare_badmesh' then
  activate()
  check(badPose==1 and badMesh==0,'unexpected startup mesh access')
  extraKeys={[0x11]=true,[0x79]=true}
  frames(3)
  extraKeys={}
  frames(12);expect('active')
  cancel();return
 end
 if scenario=='compare_cycle' or scenario=='compare_default' then
  activate()
  local firstView,firstPivot,firstAsset=view,pivot,asset
  local function at(value)
   expect('active')
   check(firstView==view and firstPivot==pivot and firstAsset==asset and
    applyCalls==1 and acquired==1 and disposed==0 and coverCalls==1 and
    hiddenWrites==8 and restores==0,'switched skeleton, asset or source mask')
   local c=liveOwner.contact
   check(c and c.hem.t.owner=='view','lost independent display')
   check(c.cuff.t.get_localPosition==c.rest,'skirt correction reached stocking')
   check(c.hem.t.get_localPosition==c.correction,'skirt correction missing')
   check((liveOwner.patchmesh~=nil and liveOwner.patchmesh.shown)==(value:sub(2,2)=='1'),
    'incorrect patch visibility')
   local raw=receipts[#receipts] or ''
   check(raw:find('"requested":"'..value..'"',1,true) and raw:find('"applied":"'..value..'"',1,true),
    'stale options receipt '..raw)
   samples[#samples+1]=raw
  end
  local function advance(n)
   local prior,clothes,motion=writes,baselineFrames,tickCount
   frames(n)
   check(writes-prior==n*(#liveOwner.links+1) and baselineFrames-clothes==n and tickCount-motion==n,
         'baseline skeleton, cloth or skirt driver paused')
  end
  local function press(v,value)
   extraKeys={[0x11]=true,[v]=true}
   advance(3)
   extraKeys={}
   advance(1)
   at(value)
  end
  advance(24)
  at('101')
  check(tickCount>0 and buildStarts==0 and loadCount==0 and not modules.patchmesh_data and
        not modules.gpu_read,'default should drive skirt alone')
  if scenario=='compare_default' then cancel();return end
  for _,v in ipairs({0x78,0x7A,0x7B}) do press(v,'101') end
  cfg.collision,cfg.patch,cfg.inertia,cfg.switch_id='0','1','0','old_lab_1'
  advance(24);at('101')
  check(buildStarts==0,'old keys or lab profile started the waist mesh')
  press(0x79,'111')
  for _,v in ipairs({0x78,0x7A,0x7B}) do press(v,'111') end
  cfg.collision,cfg.patch,cfg.inertia,cfg.switch_id='0','0','0','old_lab_2'
  advance(24);at('111')
  press(0x79,'101')
  press(0x79,'111')
  check(loadCount==1 and buildStarts==1,'re-enabling rebuilt a reusable patch')
  cancel()
  check(cleanCount==1 and disposed==1 and restores==8,'F8 left a resource active')
  return
 end
"""

def autostart_suite():
    src=F/'AutoStart.py'
    scope={'__file__':str(src)}
    prefix,marker,_=src.read_text('utf-8').partition('results, failures =')
    assert marker
    exec(compile(prefix,str(src),'exec'),scope)
    return scope['suite'],scope['cases'],scope['faults']


AUTOSTART,CASES,FAULTS=autostart_suite()


def scenario_code():
    code=AUTOSTART.replace('if gradual then bg.start=frame end',
        "if gradual or scenario=='unload_active' then bg.start=frame end")
    # Older fixtures have no formation or rider. Model missing, optional
    # interfaces explicitly without weakening the unknown-call guard.
    code=code.replace("function g.invoke(o,m,sig,i,j,k)", """function g.invoke(o,m,sig,i,j,k)
 if m=='get_myPlayerData' then return nil end
 if m=='get_transform' and o.kind=='BiologyAvatar' then return o.get_transform end
 if m=='GetComponentsInChildren' and i.kind=='BiologyAvatar' then return {o.avatar} end
""")
    assert code.count("local L=env.require('look')")==1
    code=code.replace("local L=env.require('look')",r"""
env.azml={id='atelier.metsa.retarget'}
local extraKeys,receipts,samples={},{},{}
local liveOwner,baselineFrames,buildStarts,badPose,badMesh=nil,0,0,0,0
local loadCount,cleanCount,showCount,tickCount=0,0,0,0
local C,P=env.require('contact'),env.require('patchmesh')
local origC,origP,origClear=C.prepare,P.sync,P.clear
local liveContact=scenario=='no_keys' or scenario=='compare_badmesh'
local legacyReads=0
function C.prepare(ctx,s,b,target)
 liveOwner=s
 if liveContact then
  local invoke=ctx.game.invoke
  ctx.game.invoke=function(o,m,...)
   if m=='get_localToWorldMatrix' then badPose=badPose+1;error('fixture lacks GPU pose') end
   return invoke(o,m,...)
  end
  local ok,reason=origC(ctx,s,b,target)
  ctx.game.invoke=invoke
  assert(ok==nil and reason:find('fixture lacks GPU pose',1,true))
  return ok,reason
 end
 assert(s.cloth and s.views and s.innerIds and b.LeftLeg)
 local cuff=b.LeftStockingFront00
 return {stats='mock',helpers={},touched=0,changes={},game=ctx.game,
         cuff=cuff,rest=cuff.t.get_localPosition,hem=b.LeftClothSkirtA02,correction={.07,-.2,0}},'mock'
end
function C.drive(g,s,dt)
 local c=s.contact
 assert(c and s.options.collision and s.options.inertia)
 assert(c.touched==0 and c.hem.t.get_localPosition~=c.correction,'previous correction not restored')
 assert(c.cuff.t.get_localPosition==c.rest,'stocking should retain original position')
 c.changes[1]={node=c.hem,backup=c.hem.t.get_localPosition}
 c.touched=1
 g.invoke(c.hem.t,'set_localPosition',{'UnityEngine.Vector3'},c.correction)
 tickCount=tickCount+1
 return true
end
function P.sync(ctx,s,requested,allowBuild)
 if liveContact then
  local invoke=ctx.game.invoke
  ctx.game.invoke=function(o,m,...)
   if m=='get_name' and o==s.views[1].r then badMesh=badMesh+1;return 'unknown_mesh' end
   return invoke(o,m,...)
  end
  local ok,phase,reason=origP(ctx,s,requested,allowBuild)
  ctx.game.invoke=invoke
  assert(ok==false and not s.patchmesh)
  if requested and allowBuild then assert(phase=='failed' and reason:find('内层渲染器',1,true)) end
  return ok,phase,reason
 end
 if not requested or not allowBuild then
  s.mockPending=nil
  if s.patchmesh then s.patchmesh.shown=false end
  return false,requested and 'paused' or 'off'
 end
 assert(s.step=='跟随' and s.options.patch and s.anchor)
 if not s.patchmesh then
  if not s.mockPending then
   s.mockPending=true;buildStarts=buildStarts+1
   return false,'building'
  end
  s.mockPending=nil
  s.patchmesh={}
  loadCount=loadCount+1
 end
 s.patchmesh.shown=true
 showCount=showCount+1
 return true,'on'
end
function P.clear(ctx,s)
 if liveContact then return origClear(ctx,s) end
 if s.patchmesh then assert(s.anchor);cleanCount=cleanCount+1 end
 s.mockPending,s.patchmesh=nil,nil
 return true
end
local L=env.require('look')
""")
    code=code.replace("ctx.game=guarded", """
ctx.id=env.azml.id
if scenario=='compare_cycle' then
 cfg.collision,cfg.patch,cfg.inertia,cfg.switch_id='0','1','0','old_lab_start'
end
ctx.game=guarded""")
    code=code.replace("ctx.setting=function(k,d)", """ctx.setting=function(k,d)
 if k=='collision' or k=='inertia' or k=='patch' or k=='switch_id' then legacyReads=legacyReads+1 end
 """)
    code=code.replace("guarded.invoke=function(o,m,...)", """guarded.invoke=function(o,m,...)
 if m=='set_localPosition' and o.owner=='view' and o.get_name=='LeftClothSkirtA01' then
  baselineFrames=baselineFrames+1
 end""")
    code=code.replace("ctx.key_down=function(v)", """ctx.key_down=function(v)
 if (v>=0x78 and v<=0x7B) or v==0x11 or v==0x10 or v==0x12 or v==0x5B or v==0x5C then
  check(not booting,'startup key poll')
  return extraKeys[v]==true
 end""")
    code=code.replace("ctx.write_state=function(k,v) saved[k]=v end", """
ctx.write_state=function(k,v)
 if k=='cloth.json' then receipts[#receipts+1]=v else saved[k]=v end
end""")
    marker=" if loaderOff then\n  dormant(180)"
    assert code.count(marker)==1
    code=code.replace(marker,CYCLE+marker)
    code=code.replace("return {ticks=frame,loads=wakeups", """
assert(loadCount==cleanCount,'separate patch leaked')
assert(legacyReads==0,'read an obsolete lab switch')
if loadCount>0 then assert(showCount>0 and tickCount>0) end
if liveContact then
 assert(badPose==1 and badMesh==(scenario=='compare_badmesh' and 1 or 0),
        'unsupported inputs not exercised or retried')
end
return {builds=loadCount,cleans=cleanCount,shows=showCount,simulationTicks=tickCount,
 baselineTicks=baselineFrames,patchAttempts=buildStarts,receipts=receipts,samples=samples,
 ticks=frame,loads=wakeups""")
    return code

def execute_case(code,name):
    lua=vm()
    result=dict(lua.execute(code,lua.table_from(sources),FAULTS.get(name,'fast_reload'),name))
    receipts=[json.loads(line) for line in result.pop('receipts').values()]
    samples=[json.loads(line) for line in result.pop('samples').values()]
    assert receipts
    for row in receipts:
        assert set(row)=={'version','scene','requested','applied','mesh','phase','switch_id'}
        assert row['version']=='12.2.0'
        assert row['scene'] in ('idle','world')
        assert row['switch_id']==''
        assert row['requested'] in ('101','111')
        assert row['applied'] in ('000','101','111')
        if name not in ('compare_cycle','compare_badmesh'):
            assert row['requested']=='101' and row['applied']!='111'
        for field in ('requested','applied'):
            assert len(row[field])==3 and set(row[field])<={'0','1'}
    result['receiptCount']=len(receipts)
    if name in ('compare_cycle','compare_default'):
        values=['101']*5+['111']*5+['101','111']
        expected=values if name=='compare_cycle' else ['101']
        assert [x['requested'] for x in samples]==expected
        assert [x['applied'] for x in samples]==expected
        for item in samples:
            assert item['scene']=='world' and item['phase']=='active'
            assert item['mesh']==('on' if item['requested'][1]=='1' else 'off')
        last=receipts[-1]
        assert last['phase']=='ready' and last['scene']=='idle' and last['applied']=='000'
        if name=='compare_cycle':
            assert last['requested']=='111'
            assert any(r['mesh']=='building' and r['requested']=='111' and
                       r['applied']=='101' for r in receipts)
        else:
            assert result['patchAttempts']==0 and result['simulationTicks']>0
        result['samples']=samples
        result['afterF8']=last
    if name=='compare_badmesh':
        assert any(row['requested']=='111' and row['applied']=='000' and
                   row['mesh']=='failed' and row['phase']=='active' for row in receipts)
    return result


def run():
    boot(True);boot(False)
    code=scenario_code()
    reports={}
    for name in [*CASES,'compare_default','compare_cycle','compare_badmesh']:
        try:
            reports[name]=execute_case(code,name)
        except Exception as e:
            raise RuntimeError(name) from e
    assert all(reports[name]['builds']==reports[name]['patchAttempts']==0 for name in CASES)
    assert reports['reload']['simulationTicks']>0 and reports['no_pid']['simulationTicks']>0
    assert reports['no_keys']['builds']==0 and reports['no_keys']['active']==1
    print(f'PASS 2 loader starts, {len(CASES)} lifecycle scenarios, persistent skirt motion, ignored lab settings, Ctrl+F10 and F8 restore.')
    return reports

if __name__=='__main__':
    report=run()
    out=R/'build/tests/lab_integrate.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
