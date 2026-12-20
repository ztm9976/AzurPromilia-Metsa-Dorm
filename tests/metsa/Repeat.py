"""Replay repeated same-actor transitions against the real Lua state machine.

Only the synthetic geometry fixture is reused. The actor, avatar, eight renderers
and their Transform identities remain constant while mesh and LOD change.
"""
from pathlib import Path
from _paths import MOD, report_path
import hashlib
import json

here = Path(__file__).resolve().parent
env = {'__file__': str(here / 'Render.py')}
fixture = (here / 'Render.py').read_text('utf8')
exec(fixture.split('cases="""', 1)[0], env)
LuaRuntime, files = env['LuaRuntime'], env['files']
files['main'] = (MOD / 'main.lua').read_bytes()
suite, marker, _ = env['suite'].partition('local function run(fn)')
assert marker and 'dress and 486 or 444' in suite
suite = suite.replace('local source,test=...', 'local source,test,scenario=...')
suite = suite.replace('dress and 486 or 444','dress and 486 or 299')
suite = suite.replace("check(not pivot,'unexpected extra root');", """if pivot and pivot.gone then
    check(not view or view.gone,'display survived anchor')
    pivot,view,constraint,sourceItem=nil,nil,nil,nil
   end
   check(not pivot,'unexpected extra root');""")
suite = suite.replace('function g.invoke(o,m,sig,i,j,k)',r"""
local pending,insideCover=false,false
local hidden,restored,covered=0,0,0
local dim,sourceLit,targetLit=false,true,true
local overlap,maxOverlap=0,0
local function flags(off)
 for _,r in ipairs(base.renderers)do
  check(r.get_forceRenderingOff==off,'partial restoration or cover')
 end
end
function g.invoke(o,m,sig,i,j,k)
 if o.owner=='base' and m=='get_isVisible' and not sourceLit then return false end
 if o.owner=='view' and m=='get_isVisible' then
  if not targetLit then return false end
  -- Exactly four visible renderers, including clothes. Exercise v<5 and
  -- avoid the separate missing-clothing and missing-mesh recovery paths.
  if dim and o~=view.renderers[1] and o~=view.renderers[2]
         and o~=view.renderers[6] and o~=view.renderers[8] then return false end
 end
 if o.owner=='base' and m=='set_forceRenderingOff' then
  check(o.kind=='SkinnedMeshRenderer' and original[o] and type(i)=='boolean','foreign renderer')
  check(o.get_forceRenderingOff~=i,'duplicate hide/restore')
  if i then
   check(not pending or not insideCover,'early hide during delayed recovery')
   if not insideCover then
    check(targetLit and sourceLit and shown() and verified(),'unverified late handover')
   end
   hidden=hidden+1
  else restored=restored+1 end
  o.get_forceRenderingOff=i
  return
 end""")
suite+=r"""
local host=env.require('main')
local cfg={session=session}
local ready,key,count=true,false,0
local state,nonce,note
local loading,actor,avatar,rt,sourceParts
local starts,lateStarts,changes,failedVerifications,losses,cacheHits=0,0,0,0,0,0
local lowSeen,lightSeen,visibleSeen,darkSeen=0,0,0,0
local waited,scheduled,reentry=0,0,0
local ageStart,lastStable,scheduledAt
local dt=1/60
ctx.world_ready=function()return ready end
ctx.key_down=function()return key end
ctx.setting=function(k,d)return cfg[k] or d end
ctx.report=function(p,n)state=p;nonce=n:match('^%[([a-f0-9]+)%]');note=n end
ctx.log=function(msg)
 if msg:find('验证期间原皮部件发生变化',1,true) then failedVerifications=failedVerifications+1 end
 if msg:find('复用睡衣实例',1,true) then cacheHits=cacheHits+1 end
end
local apply,cover,probe,watch=L.apply,L.cover,L.canResume,L.check
L.cover=function(...)
 check(not pending,'early cover during deferred probe')
 covered=covered+1;insideCover=true
 local ok=cover(...)
 insideCover=false
 return ok
end
L.canResume=function(...)
 local ok,id,light,visible=probe(...)
 if ok==true and id and id~='' then
  if light then lightSeen=lightSeen+1 end
  if visible then visibleSeen=visibleSeen+1 else darkSeen=darkSeen+1 end
  if pending then
   check(type(visible)=='boolean','missing source visibility result')
   check(visible==sourceLit,'unexpected original visibility')
  end
 end
 return ok,id,light,visible
end
L.apply=function(ctx,s)
 starts=starts+1
 loading=s
 if pending then
  lateStarts=lateStarts+1
  check(lateStarts==1 and s.slow and not s.cover,'repeated or covered delayed attempt')
  check(lastStable and frame-lastStable>=48 and sourceLit,'started before source stability')
  flags(false)
 end
 visibleAt,shownAfter,seen,sourceSeen=nil,nil,{},{}
 return apply(ctx,s)
end
L.check=function(ctx,s,delta)
 local ok,reason,paused=watch(ctx,s,delta)
 if dim and not ok then
  check(paused and s.ticks==72 and s.missing==6 and not s.proven,'wrong visibility loss trigger')
  losses=losses+1
 end
 return ok,reason,paused
end
local function issue(action)
 count=count+1
 cfg.action=action;cfg.revision=string.format('%032x',count);cfg.nonce=nonce
end
local function tick()
 frame=frame+1
 host.on_tick(ctx,dt)
 assert(#errors==0,table.concat(errors,','))
 if actor then
  check(model==actor and base==actor and base.avatar==avatar and base.get_transform==rt,'actor changed')
  for i,r in ipairs(sourceParts)do check(base.renderers[i]==r,'renderer replaced')end
 end
 if state=='active' then
  flags(true)
  check(acquired==1 and disposed==0 and shown(),'active without display')
 elseif pending then
  flags(false)
  check(restored==hidden,'incomplete restore during deferred wait')
  if state=='waiting_world' or state=='scanning' then
   check(acquired==1 and disposed==0,'asset not retained through wait')
  end
  if state=='scanning' and not scheduledAt then
   check(lastStable and sourceLit and frame-lastStable>=48,'scheduled before stability')
   scheduled=frame-ageStart
   scheduledAt=frame
  end
 end
 local both=false
 if actor and sourceLit and targetLit and not actor.renderers[1].get_forceRenderingOff and shown() then
  for _,r in ipairs(view.renderers)do if not r.get_forceRenderingOff then both=true end end
 end
 overlap=both and overlap+1 or 0
 maxOverlap=math.max(maxOverlap,overlap)
 check(overlap<=2,'visible overlap persisted beyond two frames')
end
local function reach(want,limit)
 for j=1,limit do
  tick()
  if state==want then return j end
  if state=='blocked' and want~='blocked' then break end
 end
 error(want..' expected, got '..state..' '..tostring(note)..' tick '..frame)
end
local function finish()
 flags(false)
 check(not pivot or pivot.gone,'live anchor after stop')
 check(not view or view.gone,'live preview after stop')
 check(disposed==1 and acquired==1 and hidden==restored,'resources not balanced')
 check(host.on_stop(ctx) and disposed==1,'duplicate handle release')
 assert(#errors==0,table.concat(errors,','))
 return {terminal=state,assignments=assigned,acquired=acquired,disposed=disposed,
  covers=covered,hidden=hidden,restored=restored,visibilityLosses=losses,starts=starts,
  rebindings=changes,verificationErrors=failedVerifications,cacheHits=cacheHits,
  lowRigChecks=lowSeen,lightProbes=lightSeen,lateStarts=lateStarts,visibleProbes=visibleSeen,
  darkProbes=darkSeen,waitFrames=waited,scheduleFrame=scheduled,recoveryFrame=reentry,
  longestOverlap=maxOverlap,actorChanges=0}
end
local function cancel()
 key=true;reach('ready',1);return finish()
end
host.on_start(ctx)
room=rig('room')
issue('record');reach('captured',30)
room=nil;base=rig('base');model=base
actor,avatar,rt,sourceParts=base,base.avatar,base.get_transform,copy(base.renderers)
-- Rebuild the mesh arrays using only this actor's existing transforms.
local bones,poses,lookup={},{},{}
for _,r in ipairs(base.renderers)do
 for j,tr in ipairs(r.get_bones)do
  if not lookup[tr] then
   bones[#bones+1]=tr;poses[#poses+1]=r.get_sharedMesh.get_bindposes[j];lookup[tr]=true
  end
 end
end
check(#bones==212,'wrong initial rig')
local currentSlots=299
local function swap(low)
 local total,used=low and 246 or 299,low and 151 or 212
 local n,kinds=0,{}
 for i,r in ipairs(actor.renderers)do
  local mesh=obj('Mesh','base',{get_bindposes={}})
  local array={}
  local size=math.floor(total/8)+(i==1 and total%8 or 0)
  for j=1,size do
   local ix=n%used+1
   array[j]=bones[ix];mesh.get_bindposes[j]=poses[ix]
   kinds[bones[ix]]=true;n=n+1
  end
  r.get_sharedMesh,r.get_bones=mesh,array
 end
 local k=0;for _ in pairs(kinds)do k=k+1 end
 check(n==total and k==used,'LOD mismatch')
 changes=changes+1;currentSlots=total
 if pending then lastStable=(not low and sourceLit) and frame or nil end
end
issue('apply');reach('active',80)
check(assigned==1 and loading.sourceSlots==299 and loading.sourceUsed==212,'initial rig')
local root=pivot
-- First teleport: retain this actor, mesh set, outfit object and handle.
ready=false;reach('waiting_world',1);flags(false)
ready=true;reach('active',20)
check(cacheHits==1 and assigned==1 and pivot==root and not loading.proven,'first reuse failed')
if scenario=='three' then
 for j=1,70 do tick() end
 check(loading.proven,'first reuse not proven')
 ready=false;reach('waiting_world',1);flags(false);ready=true
else
 dim=true;reach('waiting_world',72);dim=false
 check(losses==1 and not loading.proven,'visibility loss not reproduced')
 flags(false)
end
local faults=scenario=='three' and 3 or 2
local function atReveal(limit)
 local previous=starts
 for i=1,limit do
  tick()
  if starts>previous and state=='scanning' and loading.step=='验证跟随' and not shownAfter then return end
  check(state~='blocked' and state~='active','probe ended before mesh change: '..tostring(note))
 end
 error('did not reach visibility validation')
end
for j=1,faults do
 atReveal(210)
 if j==1 then check(pivot==root and assigned==1,'unexpected rebuild before streaming')
 else
  check(loading.sourceUsed==151 and loading.sourceSlots==246,'lighter model was not scanned')
  lowSeen=lowSeen+1
 end
 swap(true)
 reach('waiting_world',5)
 check(failedVerifications==j,'missing explicit validation failure')
 flags(false)
 check(restored==hidden and acquired==1 and disposed==0,'source not restored after rebuild')
end
pending=true;ageStart=frame
local function keepWaiting(n)
 for i=1,n do
  tick()
  check(state=='waiting_world' and not (pivot and not pivot.gone and pivot.get_activeSelf),
        'unexpected transition during delayed wait: '..tostring(note))
 end
 waited=frame-ageStart
end
keepWaiting(16)
swap(true);keepWaiting(18)
check(lightSeen>0 and lowSeen>=1 and changes>=3,'missing reduced mesh history')
if scenario=='key' then return cancel() end
if scenario=='stop' then check(host.on_stop(ctx),'stop refused');return finish() end
if scenario=='command' then issue('restore');reach('ready',3);return finish() end
if scenario=='world' then world=world+1;reach('ready',4);return finish() end
if scenario=='session' then cfg.session='888';reach('ready',4);return finish() end
if scenario=='leave' then ready=false;reach('ready',4);return finish() end
if scenario=='timeout' then
 reach('blocked',700)
 waited=frame-ageStart
 check(waited>=719 and waited<=722 and lateStarts==0,'unbounded or premature timeout')
 return finish()
end
-- First ready snapshot must be discarded when its identity or visibility changes.
swap(false);keepWaiting(27)
swap(false);keepWaiting(27)
sourceLit=false;lastStable=nil;keepWaiting(21)
sourceLit=true;lastStable=frame
keepWaiting(47)
reach('scanning',6)
if scenario=='cancel_scheduled' then return cancel() end
if scenario=='cancel_probe' then atReveal(45);return cancel() end
if scenario=='late_rebuild' then
 atReveal(45);swap(false);reach('blocked',6)
 check(lateStarts==1,'extra attempt after final mesh change')
 return finish()
end
if scenario=='never_visible' then
 targetLit=false
 reach('blocked',365)
 check(lateStarts==1,'unbounded failed visibility retry')
 return finish()
end
reach('active',65)
reentry=frame-ageStart
check(lateStarts==1 and loading.sourceUsed==212 and loading.sourceSlots==299 and assigned==faults+1,
      'recovery did not bind the stable rig')
check(verified() and not loading.cover,'recovery was not verified')
pending=false
for i=1,70 do tick();check(state=='active','lost after recovery') end
check(loading.proven,'recovered rig never became stable')
if scenario=='multiple' then
 for j=1,3 do
  local before=pivot
  ready=false;reach('waiting_world',1);flags(false)
  ready=true;reach('active',18)
  check(pivot==before and assigned==faults+1,'unnecessary post-recovery rebind')
  for i=1,70 do tick() end
 end
end
return cancel()
"""

cases = ('rapid three multiple key stop command world session leave timeout '
         'cancel_scheduled cancel_probe late_rebuild never_visible').split()
results, errors = {}, []
for name in cases:
    vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
    code = vm.table_from({k: v.decode('utf8') for k,v in files.items()})
    try:
        results[name] = dict(vm.execute(suite, code, 'fast_reload', name))
    except Exception as exc:
        errors.append((name,str(exc)))
        print(name, str(exc).splitlines()[0], flush=True)
if errors:
    raise AssertionError(f'{len(errors)} failures. First: {errors[0]}')
out = dict(scope='Offline Lua mock only. Same actor, avatar, transform and eight renderers. 60 Hz. Synthetic 212/151 joints and 299/246 slots.',
           passed=len(results), results=results, sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()},
           fixtureSha256=hashlib.sha256(fixture.encode()).hexdigest())
report_path('Repeat.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(results), 'repeated-teleport cases passed', results['rapid'])
