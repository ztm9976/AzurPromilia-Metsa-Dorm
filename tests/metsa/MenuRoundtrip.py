"""Synthetic world, role and team page objects. No real scene access."""
from pathlib import Path
from _paths import MOD, report_path
import hashlib
import json
here=Path(__file__).resolve().parent
env={'__file__':str(here/'Render.py')}
fixture=(here/'Render.py').read_text('utf8')
exec(fixture.split('cases="""',1)[0],env)
LuaRuntime,files=env['LuaRuntime'],env['files']
files['main']=(MOD / 'main.lua').read_bytes()
suite, marker, _=env['suite'].partition('local function run(fn)')
assert marker
suite=suite.replace('local source,test=...', 'local source,test,scenario=...')
suite=suite.replace('o.avatar=a','o.avatar=a;a.get_transform=root')
suite=suite.replace('function g.methods(o)', """function g.methods(o)
 if o.kind=='Object' then return {{name='FindObjectsOfType',params={'System.Type'}}} end""")
suite=suite.replace('function g.invoke(o,m,sig,i,j,k)', """local displayed={}
function g.invoke(o,m,sig,i,j,k)
 if m=='FindObjectsOfType' then check(i.kind=='BiologyAvatar','unscoped scene query');return displayed end
 if m=='get_scene' then return nil end""")
# The renderer fixture normally permits just one display owner. Give each
# account of a screen its own simulated objects, handle and constraint.
suite=suite.replace('and assigned>0 and o.renderer==view.renderers[1]', 'and assigned>0 and view and o.renderer==view.renderers[1]')
suite=suite.replace("check(o==asset and disposed==0,'unexpected disposal');disposed=disposed+1;return",
                    "check(o==asset and not o.released,'foreign or repeated disposal');o.released=true;disposed=disposed+1;return")
suite=suite.replace("function g.invoke(o,m,sig,i,j,k)",r"""
local actors,owners,bank={}, {}, nil
local hides,restores,cache=0,0,0
local keepParked,parkedChecks,peak=false,0,0
local function save()
 if not bank then return end
 bank.pivot,bank.view,bank.asset,bank.constraint,bank.item=pivot,view,asset,constraint,sourceItem
 bank.visibleAt,bank.shownAfter,bank.seen,bank.sourceSeen=visibleAt,shownAfter,seen,sourceSeen
end
local function selectOwner(actor)
 local key=actor.GetInstanceID
 if not owners[key] then owners[key]={actor=actor,seen={},sourceSeen={}} end
 local b=owners[key]
 if b==bank then return end
 save()
 bank=b;base=actor
 pivot,view,asset,constraint,sourceItem=b.pivot,b.view,b.asset,b.constraint,b.item
 visibleAt,shownAfter,seen,sourceSeen=b.visibleAt,b.shownAfter,b.seen,b.sourceSeen
end
function g.invoke(o,m,sig,i,j,k)
 if m=='get_scene' and o.syntheticScene then return {get_name=o.syntheticScene} end
 if keepParked then
  local w=owners[model.GetInstanceID]
  check(not (m=='SetActive' and o==w.pivot and i),'woke world during UI switch')
  check(not (m=='Destroy' and (i==w.pivot or i==w.view)),'recreated parked world')
  check(not (m=='Dispose' and o==w.asset),'released world asset while switching')
 end
 if o.owner=='base' and m=='set_forceRenderingOff' then
  check(bank and actors[o]==bank.actor and original[o] and o.kind=='SkinnedMeshRenderer','wrong source owner')
  check(o.get_forceRenderingOff~=i,'duplicate hide/restore')
  if i then
   if base==model then check(not keepParked,'covered world during UI handover') end
   if base~=model then
    check(shown() and verified(),'unverified UI handoff')
    local w=owners[model.GetInstanceID]
    check(not w.pivot.get_activeSelf and not w.asset.released,'world not parked')
   end
   hides=hides+1
  else restores=restores+1 end
  o.get_forceRenderingOff=i
  return
 end""")
suite+=r"""
local host=env.require('main')
local cfg={session=session}
local state,nonce,note
local key,serial=false,0
ctx.world_ready=function()return true end
ctx.key_down=function()return key end
ctx.setting=function(k,d)return cfg[k] or d end
ctx.report=function(p,n)state=p;nonce=n:match('^%[([a-f0-9]+)%]');note=n end
ctx.log=function(msg)if msg:find('复用睡衣实例',1,true)then cache=cache+1 end end
-- Entries are closest parent first. The last entry names the scene.
-- Redacted labels, digits and scene objects are fixture values only.
local paths={
 role={'pre_101','[role-parent]','pre_ui_timeline_asset_base','[scene-parent]','Main'},
 team={'[slot-parent]','point_hero_3','Points','Model','pre_formation_ui_default',
       'pre_formation_ui_default','[scene-parent]','DontDestroyOnLoad'}
}
-- Preserve the base fixture, including its identity checks. Reassign only
-- this synthetic role model to the measured eight renderer slot counts.
local high=scenario:match('^high_')~=nil
scenario=scenario:gsub('^high_','')
local layout={97,129,10,26,26,2,6,50}
local hiresCount,hiresLoaded=0,0
local function highDetail(a)
 check(#a.renderers==8,'not eight source renderers')
 local bones,matrices,lookup={},{},{}
 for _,r in ipairs(a.renderers)do
  for i,t in ipairs(r.get_bones)do
   if not lookup[t] then
    bones[#bones+1]=t
    matrices[#matrices+1]=r.get_sharedMesh.get_bindposes[i]
    lookup[t]=true
   end
  end
 end
 check(#bones==212,'baseline fixture changed')
 -- Only slot counts are known. Additional names, parents, bind transforms
 -- and the permuted references below are synthetic, not a reconstruction.
 for i=#bones+1,244 do
  local t=node('AddedPageJoint'..i,'base',a.get_transform)
  t.get_localPosition=vec(0,0,0)
  t.get_localRotation=quat(0,0,0,1)
  a.joints[#a.joints+1]=t
  a.byName[t.get_name]=t
  bones[i]=t
  matrices[i]={ToString='1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1'}
 end
 local pos=0
 for i,r in ipairs(a.renderers)do
  local bs,ps={},{}
  for j=1,layout[i] do
   local ix=1+(pos*37)%244
   bs[j],ps[j]=bones[ix],matrices[ix]
   pos=pos+1
  end
  r.get_bones,r.get_sharedMesh.get_bindposes=bs,ps
  original[r]=copy(bs)
 end
 a.hires=true
 hiresCount=hiresCount+1
end
local function verifySource(a)
 local total,used,seen=0,0,{}
 check(#a.renderers==8,'source renderer count')
 for i,r in ipairs(a.renderers)do
  local n=#r.get_bones
  check(n==#r.get_sharedMesh.get_bindposes and n==#original[r],'source bind count')
  if a.hires then check(n==layout[i],'role slot mismatch '..i) end
  total=total+n
  for j,t in ipairs(r.get_bones)do
   check(t==original[r][j],'source bone mutated')
   if not seen[t] then used=used+1;seen[t]=true end
  end
 end
 check(total==(a.hires and 346 or 444),'source slot total')
 check(used==(a.hires and 244 or 212),'source unique references')
 return used,total
end
local function actor(name)
 local path=paths[name]
 local parent
 if path then
  for i=#path-1,1,-1 do parent=node(path[i],'page',parent) end
 else parent=node(name,'world') end
 local a=rig('base',parent)
 if high and name=='role' then highDetail(a) end
 verifySource(a)
 if path then
  a.syntheticScene=path[#path]
  a.expectedPage=name=='team' and '编队页' or '角色页'
  local at=a.get_transform.get_parent
  for i=1,#path-1 do
   check(at and at.get_name==path[i],'bad simulated hierarchy')
   at=at.get_parent
  end
  check(not at,'unexpected extra root')
 end
 for _,r in ipairs(a.renderers)do actors[r]=a end
 return a
end
local function selectFor(s)
 local a=s.page and s.page.tr.get_gameObject or model
 if s.page then check(a.expectedPage==s.page.kind,'wrong page classification') end
 selectOwner(a)
end
-- Instrument ownership only, without modifying module state or return values.
for _,name in ipairs({'apply','clear','check','cover','uncover'})do
 local f=assert(L[name])
 L[name]=function(ctx,s,...)
  if model then selectFor(s) end
  if name=='apply' then bank.motion=s end
  return f(ctx,s,...)
 end
end
local function issue(a)
 serial=serial+1;cfg.action=a;cfg.revision=string.format('%032x',serial);cfg.nonce=nonce
end
local function flags(a,off)
 for _,r in ipairs(a.renderers)do check(r.get_forceRenderingOff==off,'wrong renderer state') end
end
local function tick()
 frame=frame+1
 host.on_tick(ctx,1/60)
 save()
 assert(#errors==0,table.concat(errors,','))
 local active=0
 for _,b in pairs(owners)do
  if b.pivot and not b.pivot.gone and b.pivot.get_activeSelf then active=active+1 end
 end
 peak=math.max(peak,active)
 check(active<=1,'two displays active simultaneously')
 if keepParked then
  local w=owners[model.GetInstanceID]
  check(not w.pivot.get_activeSelf and not w.pivot.gone and not w.asset.released,'parked world lost')
  flags(model,false)
  parkedChecks=parkedChecks+1
 end
 check(state~='blocked' and state~='restore_failed',tostring(note))
end
local function untilTrue(predicate,n)
 for k=1,n do tick();if predicate()then return k end end
 error('timeout '..state..' '..tostring(note))
end
host.on_start(ctx)
room=rig('room');issue('record')
untilTrue(function()return state=='captured' end,40)
room=nil;model=actor('AzurWorld');selectOwner(model)
displayed={model.avatar}
issue('apply');untilTrue(function()return state=='active' end,100)
local w=owners[model.GetInstanceID]
local wp,wh=w.pivot,w.asset
check(w.motion.sourceUsed==212 and w.motion.sourceSlots==444,'unexpected world scan')
check(acquired==1 and assigned==1 and wp.get_activeSelf,'world not initialized')
flags(model,true)
local pages={}
local function enter(tag,loading)
 local a=actor(tag)
 pages[#pages+1]=a
 displayed={model.avatar,a.avatar}
 local elapsed=untilTrue(function()
  local b=owners[a.GetInstanceID]
  return b and b.asset and (loading or a.renderers[1].get_forceRenderingOff)
 end,120)
 local b=owners[a.GetInstanceID]
 check(state=='waiting_world' and not wp.get_activeSelf and not wp.gone and not wh.released,'world not parked')
 check(wh~=b.asset and not b.asset.released,'shared or disposed UI resource')
 flags(model,false)
 flags(a,not loading)
 if not loading then
  local used,total=verifySource(a)
  check(b.motion.sourceUsed==used and b.motion.sourceSlots==total,'actual rig scan did not match fixture')
  if a.hires then hiresLoaded=hiresLoaded+1 end
  check(b.pivot~=wp and b.pivot.get_activeSelf and not b.view.gone,'no UI display')
  check(b.constraint.item.get_sourceTransform==a.get_transform,'wrong UI source')
  for i=1,26 do tick();flags(a,true);flags(model,false) end
 end
 return a,b,elapsed
end
local function leave(a,b)
 a.get_activeInHierarchy=false
 displayed={model.avatar}
 tick()
 flags(a,false)
 check(b.asset.released and (not b.pivot or b.pivot.gone) and
       (not b.view or b.view.gone),'UI owner not retired on leave')
 check(not wh.released and not wp.gone,'lost parked world')
end
local loading=scenario=='loading'
local first=(scenario=='team' or scenario=='reverse') and 'team' or 'role'
local a,b,wait=enter(first,loading)
if scenario=='stop' then check(host.on_stop(ctx),'stop refused');save()
else
 if scenario~='f8' and not loading then
  keepParked=true
  leave(a,b)
  local route=({switch={'team'},reverse={'role'},repeat_pages={'team','role','team'}})[scenario]
  if route then
   for _,tag in ipairs(route)do
    a,b=enter(tag,false)
    leave(a,b)
   end
  end
  keepParked=false
  untilTrue(function()return state=='active' end,65)
  check(cache==1 and w.pivot==wp and w.asset==wh and not wh.released and wp.get_activeSelf,'world not reused')
  flags(model,true)
  check(w.constraint.item.get_sourceTransform==model.get_transform,'wrong world source')
  for i=1,30 do tick();flags(model,true) end
 end
 key=true;untilTrue(function()return state=='ready' end,2)
end
check(host.on_stop(ctx),'second stop refused');save()
for _,b in pairs(owners)do
 flags(b.actor,false)
 verifySource(b.actor)
 check(b.asset.released and (not b.pivot or b.pivot.gone) and (not b.view or b.view.gone),'owner survived cleanup')
end
if high then
 check(hiresCount>0 and hiresLoaded==(loading and 0 or hiresCount),'missing high-detail handoff')
end
check(hides==restores and acquired==disposed and acquired==#pages+1,'unbalanced cleanup')
check(assigned==#pages+(loading and 0 or 1),'unexpected rebind')
assert(#errors==0,table.concat(errors,','))
return {highDetailActors=hiresCount,highDetailScans=hiresLoaded,pages=#pages,hidden=hides,restored=restores,acquired=acquired,disposed=disposed,
        worldReuse=cache,firstPageTicks=wait,assigned=assigned,parkedChecks=parkedChecks,peakActive=peak}
"""
results={}
failures=[]
for case in ('role team switch reverse repeat_pages f8 stop loading '
             'high_role high_switch high_reverse high_repeat_pages high_f8 high_stop high_loading').split():
    vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
    code=vm.table_from({k:v.decode('utf8') for k,v in files.items()})
    try:
        results[case]=dict(vm.execute(suite,code,'fast_reload',case))
        print(case, results[case])
    except Exception as exc:
        failures.append((case,str(exc)))
        print(case,str(exc).splitlines()[0])
summary=dict(scope='Offline synthetic models using observed ancestor chains. Redacted ancestors and numeric identifiers are placeholders. No live rendering test.',
             roleFixture={'unique':244,'slots':346,'perRenderer':[97,129,10,26,26,2,6,50]},
             worldFixture={'unique':212,'slots':444},fixtureSha256=hashlib.sha256(fixture.encode()).hexdigest(),
             passed=len(results),total=len(results)+len(failures),
             failed={n:err.splitlines()[0] for n,err in failures},
             results=results,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('MenuRoundtrip.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
if failures:
    raise AssertionError(failures[0])
