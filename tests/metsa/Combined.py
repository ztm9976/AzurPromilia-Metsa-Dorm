"""Run actual main + look together against the local, synthetic Render fixture."""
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
assert marker and 'local source,test=...' in suite and 'function g.invoke(o,m,sig,i,j,k)' in suite
suite = suite.replace('local source,test=...', 'local source,test,scenario=...')
suite = suite.replace("check(not pivot,'unexpected extra root');", """if pivot and pivot.gone then
    check(not view or view.gone,'display survived anchor')
    pivot,view,constraint,sourceItem=nil,nil,nil,nil
   end
   check(not pivot,'unexpected extra root');""")
# Model two independent LOD changes, fewer unique joints and fewer bone slots.
suite = suite.replace('local function rig(owner,parent)', """
local bg={tries=0,low=false,thin=false,overlap=0,streak=0,peak=0,held=0,probes=0}
local function rig(owner,parent)""")
suite = suite.replace('dress and 390 or 212,dress and 486 or 444',
                      'dress and 390 or (bg.low and 151 or 212),dress and 486 or (bg.thin and 312 or 444)')
# Replace only the simulated renderer behavior. Keep the validation of binding
# ownership, object hierarchy, constraints and all other writes from Render.py.
suite = suite.replace('function g.invoke(o,m,sig,i,j,k)', r"""
local stream,hiddenWrites,restores,attempts,coverFrame,acceptedAt=0,0,0,0,nil,nil
local verifiedAt,insideCover,lastHiddenAt,hideFailed=nil,false,nil,false
local denyView,denyAsset,zeroIdentity=false,false,false
local function allFlags(actor,wanted,label)
 check(actor and #actor.renderers==8,'not eight original renderers')
 for _,p in ipairs(actor.renderers) do
  check(p.get_forceRenderingOff==wanted,label..' source '..p.GetInstanceID..' tick '..frame)
 end
end
local function background()
 return bg.start and frame>=bg.start+90
end
local function baseVisible()
 return background() and bg.sourceAt and frame>=bg.sourceAt
end
local function previewEnabled()
 if not view or view.gone or not pivot or pivot.gone or not pivot.get_activeSelf or not view.get_activeSelf then return false end
 for _,r in ipairs(view.renderers) do
  if r.get_enabled and not r.get_forceRenderingOff then return true end
 end
 return false
end
function g.invoke(o,m,sig,i,j,k)
 if o.owner=='base' and m=='get_isVisible' and baseVisible() and not o.get_forceRenderingOff then
  sourceSeen[frame]=true
  return true
 end
 if o.owner=='base' and m=='get_isVisible' then return false end
 if o.owner=='view' and m=='get_isVisible' then
  if denyView or (background() and scenario=='slow_partial' and o.group==3) then return false end
 end
 if m=='get_IsDone' and denyAsset then return false end
 if o.owner=='base' and m=='set_forceRenderingOff' then
  check(o.kind=='SkinnedMeshRenderer' and original[o] and type(i)=='boolean','foreign renderer')
  if i then
   if background() then
    check(not insideCover and not o.get_forceRenderingOff,'repeated early hide after fallback')
    check(not denyView and baseVisible() and shown() and verified(),'unverified background handoff')
    bg.handoff=frame
   else
    check(insideCover and not o.get_forceRenderingOff,'unexpected source hide')
   end
   local valid=false
   for _,r in ipairs(base.renderers) do if r==o then valid=true end end
   check(valid and base==model,'covered the wrong actor')
   if (scenario=='partial' or (scenario=='resume_partial' and attempts==2))
       and hideCount==2 and not hideFailed then
    hideFailed=true
    error('synthetic third-renderer failure',0)
   end
   firstHide=firstHide or frame
   lastHiddenAt=frame
   hiddenWrites,hideCount=hiddenWrites+1,hideCount+1
  elseif o.get_forceRenderingOff then
   restores=restores+1
  end
  o.get_forceRenderingOff=i
  return
 end
 if stream==1 and m=='get_bones' and o.owner=='base' and (scenario=='prestream' or o.get_forceRenderingOff) then
  stream=2
  local originalMesh=o.get_sharedMesh
  local repl=obj('Mesh','base')
  for key,val in pairs(originalMesh) do if key~='GetInstanceID' then repl[key]=val end end
  o.get_sharedMesh=repl
 end""")
suite += r"""
local host=env.require('main')
local cfg={session=session}
local state,nonce,note
local ready,key,count=true,false,0
local manualFrames,elapsedFrames,loops,sum=0,0,0,0
local successfulCovers,automatic,firstEligible=0,false,nil
ctx.world_ready=function()return ready end
ctx.key_down=function()return key end
ctx.setting=function(k,d)
 if k=='action' and cfg.action=='apply' and state=='captured' then acceptedAt=frame end
 return cfg[k] or d
end
ctx.report=function(p,n)state=p;nonce=n:match('^%[([a-f0-9]+)%]');note=n end
local probe,cover,apply=L.canResume,assert(L.cover,'missing early cover'),L.apply
L.canResume=function(...)
 local ok,id,reduced=probe(...)
 if zeroIdentity and ok==true then id='' end
 if state=='waiting_world' and ok==true and type(id)=='string' and id~='' then
  if not firstEligible then firstEligible=frame end
  verifiedAt=frame
 end
 return ok,id,reduced
end
L.cover=function(...)
 check(ready and model==base,'cover without eligible actor')
 if automatic then
  check(verifiedAt==frame,'auto cover outside first verified tick')
 else
  check(acceptedAt==frame,'manual cover after acceptance tick')
 end
 attempts=attempts+1
 hideCount,firstHide=0,nil
 local before=hiddenWrites
 insideCover=true
 local answer=table.pack(pcall(cover,...))
 insideCover=false
 if not answer[1] then error(answer[2],0) end
 if answer[2] then
  check(hiddenWrites-before==8 and firstHide==frame and lastHiddenAt==frame,'incomplete early hide')
  allFlags(base,true,'inside cover')
  coverFrame=frame
  successfulCovers=successfulCovers+1
 end
 return table.unpack(answer,2,answer.n)
end
L.apply=function(...)
 check(coverFrame and frame>coverFrame,'application before cover')
 check(not automatic or frame>=coverFrame+2,'missing two consecutive confirmations')
 allFlags(base,not background(),'enter apply')
 bg.applying=select(2,...)
 return apply(...)
end
local function issue(a)
 count=count+1
 cfg.action=a;cfg.revision=string.format('%032x',count);cfg.nonce=nonce
end
local function nextTick(dt)
 frame=frame+1
 host.on_tick(ctx,dt or 1/60)
 assert(#errors==0,table.concat(errors,','))
 if state=='active' or (state=='scanning' and acceptedAt~=nil and not background()) then
  allFlags(base,true,'loading or active')
 end
 if background() and state~='active' then
  allFlags(base,false,'uncovered on timeout')
  check(restores==hiddenWrites,'source leak in background')
  if state=='scanning' or state=='waiting_world' then
   check(acquired==1 and disposed==0,'asset released before background ended')
   if not baseVisible() then
    check(not previewEnabled(),'preview enabled before source visible')
    bg.held=bg.held+1
   end
   local probing=previewEnabled()
   if probing then
    bg.probes=bg.probes+1
    if not bg.probing then
     bg.tries=bg.tries+1
     check(bg.tries<=8,'excessive reveal attempts')
    end
   end
   bg.probing=probing
   local overlap=baseVisible() and probing and shown() and not denyView
   bg.streak=overlap and bg.streak+1 or 0
   if overlap then bg.overlap=bg.overlap+1 end
   bg.peak=math.max(bg.peak,bg.streak)
   check(bg.peak<=2,'visible overlap persisted beyond two frames')
  end
 end
 if state=='active' then
  check(shown() and shownAfter and frame>=shownAfter+1,'activated before visible')
  check(acquired==1 and disposed==0,'asset lifetime while active')
 end
end
local function untilState(p,n)
 for k=1,n do
  nextTick()
  if state==p then return k end
  if state=='blocked' and p~='blocked' then break end
 end
 error(p..' expected, got '..state..' '..tostring(note)..' on tick '..frame)
end
local function restored()
 for r in pairs(original) do
  if r.owner=='base' then check(r.get_forceRenderingOff==false,'left old source hidden') end
 end
 check(restores==hiddenWrites,'unbalanced source writes')
end
local function finish()
 restored()
 check(not pivot or pivot.gone,'live anchor after stop')
 check(not view or view.gone,'live preview after stop')
 check(acquired<=1 and disposed==acquired,'handle leak or duplicate acquisition')
 check(host.on_stop(ctx) and disposed==acquired,'non-idempotent stop')
 restored()
 assert(#errors==0,table.concat(errors,','))
 return {acquired=acquired,disposed=disposed,loops=loops,average=loops>0 and sum/loops or 0,
  attempts=attempts,covers=successfulCovers,hidden=hiddenWrites,restored=restores,
  assigned=assigned,manualFrames=manualFrames,timeoutFrames=elapsedFrames,
  fallbackFrames=bg.start and frame-bg.start or 0,hiddenProbeFrames=bg.held,probeFrames=bg.probes,
  probeCycles=bg.tries,visibleOverlap=bg.overlap,maxConsecutiveOverlap=bg.peak,lateHandoff=bg.handoff and bg.handoff-bg.start or 0}
end
local function keyCancel()
 key=true;untilState('ready',1)
 return finish()
end
local function timeout()
 local at=assert(coverFrame)
 while frame<at+89 do
  nextTick()
  check(state=='scanning' or state=='waiting_world','ended before 1.5 s')
  allFlags(base,true,'deadline pending')
 end
 nextTick()
 elapsedFrames=frame-at
 check(state=='blocked' and elapsedFrames==90,'1.5 s deadline not enforced')
 return finish()
end
host.on_start(ctx)
room=rig('room')
issue('record');untilState('captured',30)
room=nil;base=rig('base');model=base
issue('apply')
if scenario=='partial' then
 untilState('blocked',20)
 check(hideFailed and hiddenWrites==2 and acquired==0 and not pivot,'partial hide not exercised')
 return finish()
end
untilState('scanning',20)
check(coverFrame==frame and acceptedAt==frame and firstHide==frame and acquired==0 and not pivot,
 'manual cover not immediate')
fast=true;threshold=2
if scenario=='manual_key' then return keyCancel() end
if scenario=='manual_stop' then check(host.on_stop(ctx),'stop while covered');return finish() end
if scenario=='manual_restore' then issue('restore');untilState('ready',1);return finish() end
if scenario=='manual_scan' then nextTick();check(not pivot,'display before scan');return keyCancel() end
if scenario=='manual_timeout' then denyView=true;return timeout() end
if scenario=='asset_timeout' then denyAsset=true;return timeout() end
if scenario=='manual_session' then cfg.session='1024';untilState('ready',1);return finish() end
if scenario=='manual_pending' or scenario=='manual_unseen' then
 for i=1,75 do
  nextTick()
  if (scenario=='manual_pending' and acquired==1 and not pivot) or
     (scenario=='manual_unseen' and visibleAt and frame<visibleAt) then
   check(not shownAfter,'preview appeared before cancellation')
   return keyCancel()
  end
 end
 error('pre-visibility cancellation point never reached')
end
if scenario=='missing_mesh' then
 local report=timeout()
 check(not shownAfter and acquired==1 and view and view.gone,'lost mesh did not expire while loading')
 return report
end
if scenario=='bad_asset' or scenario=='bad_rig' then
 untilState('blocked',89)
 check(not shownAfter and acquired==1,'wrong failure stage')
 return finish()
end
untilState('active',89)
manualFrames=frame-acceptedAt
check(manualFrames<90 and assigned==1 and acquired==1 and disposed==0 and hideCount==8,
 'manual load or resource failure')
check(restores==0 and not next(sourceSeen),'source restored before activation')
if scenario=='manual_active' then return keyCancel() end
automatic=true
loops=scenario=='cycles' and 6 or 1
for j=1,loops do
 local oldpivot=pivot
 ready=false
 untilState('waiting_world',4)
 restored()
 check(not shown() and not pivot.get_activeSelf and disposed==0,'not safely parked')
 if scenario=='stop' then check(host.on_stop(ctx),'stop parked');break
 elseif scenario=='key' then key=true;untilState('ready',2);break
 elseif scenario=='command' then issue('restore');untilState('ready',5);break
 elseif scenario=='session' then cfg.session='256';untilState('ready',5);break
 elseif scenario=='world' then ready=true;world=9;untilState('ready',5);break
 elseif scenario=='stream' or scenario=='prestream' then base=rig('base');model=base;stream=1
 elseif scenario=='new_actor' then base=rig('base');model=base
 elseif scenario=='destroyed' then pivot.gone=true;view.gone=true
 end
 local slow=scenario=='resume_timeout' or scenario:match('^slow_')
 if slow and scenario~='resume_timeout' and scenario~='slow_reuse' then
  bg.low=true
  bg.thin=scenario=='slow_thin'
  base=rig('base');model=base
  local refs,slots,unique={},0,0
  for _,r in ipairs(base.renderers) do
   slots=slots+#r.get_bones
   for _,t in ipairs(r.get_bones) do
    if not refs[t] then refs[t]=true;unique=unique+1 end
   end
  end
  check(unique==151 and slots==(bg.thin and 312 or 444),'low detail fixture not applied')
 end
 if scenario=='paused' or scenario=='empty_identity' then
  if scenario=='paused' then model={get_name='other'} else zeroIdentity=true end
  ready=true
  for i=1,60 do nextTick();check(state=='waiting_world' and not shown(),'premature resume');restored() end
  model=base;zeroIdentity=false
 end
 hideCount,firstHide,visibleAt,shownAfter,seen,sourceSeen=0,nil,nil,nil,{},{}
 coverFrame,firstEligible=nil,nil
 ready=true
 local start=frame
 local before=restores
 nextTick()
 if scenario=='resume_partial' then
  check(hideFailed and state=='blocked' and hiddenWrites==10,'resume partial hide not reached')
  return finish()
 end
 if scenario=='prestream' and not coverFrame then
  check(stream==2 and state=='waiting_world' and not firstEligible,'stale fingerprint accepted')
  restored()
  nextTick()
 end
 check(state=='waiting_world' and firstEligible==frame and coverFrame==frame and not pivot.get_activeSelf,
       'first confirmed auto tick must cover before scheduling')
 allFlags(base,true,'first resume tick')
 if scenario=='resume_key' then return keyCancel() end
 if scenario=='resume_stop' then check(host.on_stop(ctx),'stop on first resume tick');return finish() end
 if slow then
  bg.start=frame
  bg.sourceAt=frame+98
  denyView=true
  nextTick()
  if bg.thin then check(state=='waiting_world','reduced source did not wait')
  else check(state=='scanning','failed to schedule slow probe') end
  while frame<bg.start+89 do
   nextTick()
   check(state=='scanning' or state=='waiting_world','failed before early deadline')
   allFlags(base,true,'source unhidden early')
  end
  if not bg.thin then
   check(bg.applying.step=='验证跟随' and visibleAt and not shownAfter,'not at visibility stage')
   check(assigned==(bg.low and 2 or 1),'incorrect binding count before handback')
  end
  nextTick()
  elapsedFrames=frame-bg.start
  check(elapsedFrames==90 and (state=='scanning' or state=='waiting_world'),'1.5 s background deadline')
  check(not previewEnabled() and restores==16 and hiddenWrites==16,'incomplete early handback')
  restored()
  local candidate=pivot
  if scenario=='slow_key' then return keyCancel() end
  if scenario=='slow_stop' then check(host.on_stop(ctx),'stop during background');return finish() end
  if scenario=='slow_command' then issue('restore');untilState('ready',2);return finish() end
  if scenario=='slow_world' or scenario=='slow_session' then
   if scenario=='slow_world' then world=world+1 else cfg.session='1024' end
   for f=1,5 do
    nextTick()
    if state=='blocked' or state=='ready' then return finish() end
   end
   error('background survived a world or session transition')
  end
  if scenario=='resume_timeout' or scenario=='slow_timeout' or scenario=='slow_dark' or scenario=='slow_partial' then
   if scenario=='slow_dark' then bg.sourceAt=math.huge;denyView=false end
   if scenario=='slow_partial' then denyView=false end
   while frame-bg.start<365 and state~='blocked' do
    nextTick()
    check(state~='active','activated without confirmed visibility')
   end
   check(state=='blocked' and attempts==2 and hiddenWrites==16 and (not shownAfter or scenario=='slow_partial'),
         'invisible display did not stop safely within budget')
   check(assigned==(bg.low and 2 or 1),'visibility timeout rebound the rig')
   check(bg.tries==(scenario=='slow_dark' and 0 or 8),'probe retry bound')
   if scenario=='slow_partial' then check(bg.peak<=1,'partial overlay stayed enabled') end
   return finish()
  end
  if scenario=='slow_mesh' then
   local r=base.renderers[1]
   local old=r.get_sharedMesh
   local replacement=obj('Mesh','base')
   for k,v in pairs(old) do if k~='GetInstanceID' then replacement[k]=v end end
   r.get_sharedMesh=replacement
  end
  if scenario=='slow_thin' then
   -- Initial reduced source was not yet scanned. Replace with the normal LOD.
   bg.low=false;bg.thin=false
   base=rig('base');model=base
  end
  if scenario=='slow_cancel_probe' then
   for i=1,75 do
    nextTick()
    if bg.probes>0 then return keyCancel() end
    check(state=='scanning','background probe exited before F8')
   end
   error('no visibility probe during cancellation case')
  end
  -- Hold the visible original for long enough to make premature handoff observable.
  for i=1,16 do
   nextTick()
   check(state=='scanning' or state=='waiting_world','background was abandoned')
   restored()
  end
  denyView=false
  if scenario=='slow_flash' then
   for i=1,45 do
    nextTick()
    if shownAfter then break end
   end
   check(shownAfter and state~='active','single flash accepted')
   denyView=true
   for i=1,5 do nextTick();restored() end
   denyView=false
  end
  untilState('active',110)
  check(bg.handoff==frame and restores==16 and hiddenWrites==24 and attempts==2,'unsafe late handoff')
  -- A single flash and the final handoff are separate probes, at most
  -- two end-of-tick overlaps each, separated by a hidden interval.
  check(bg.peak<=2 and bg.overlap<=(scenario=='slow_flash' and 4 or 2),
        'excessive accumulated overlap')
  if scenario=='slow_mesh' then
   check(candidate~=pivot and candidate.gone and assigned==3,'stale geometry was reused')
  elseif scenario=='slow_thin' then
   check(candidate~=pivot and candidate.gone and assigned==2,'failed to replace light source')
  else
   check(pivot==candidate and not candidate.gone,'prepared preview was discarded')
  end
  check(assigned==(scenario=='slow_mesh' and 3 or (bg.low and 2 or scenario=='slow_thin' and 2 or 1)),
        'unexpected rebuild after background completion')
  sum=frame-start
  for i=1,25 do nextTick();check(state=='active','lost after handoff') end
  return keyCancel()
 end
 if scenario=='resume_lost' then
  ready=false;nextTick();restored()
  check(state=='waiting_world' and disposed==0,'lost ready should park')
  return keyCancel()
 end
 if scenario=='swapped' then
  local old=base
  base=rig('base');model=base
  nextTick()
  allFlags(old,false,'old candidate')
  allFlags(base,true,'new candidate')
  check(state=='waiting_world' and coverFrame==frame,'identity change did not reset confirmation')
  before=restores
 end
 nextTick()
 check(state=='scanning' and frame==coverFrame+1,'second confirmed tick did not schedule')
 if scenario=='resume_scan' then return keyCancel() end
 untilState('active',68)
 local delay=frame-start
 check(delay<=70 and hideCount==8 and acquired==1 and disposed==0 and shown(),'resume failure')
 if scenario=='stream' or scenario=='prestream' then
  check(stream==2,'stream timing')
 else
  check(restores==before,'visible source gap during resume')
 end
 if scenario=='new_actor' or scenario=='destroyed' or scenario=='stream' or scenario=='prestream' or scenario=='swapped' then
  check(pivot~=oldpivot and oldpivot.gone and assigned==2,'old binding retained')
 else
  check(pivot==oldpivot and assigned==1,'unnecessary display rebuild')
 end
 sum=sum+delay
 if j<loops then for f=1,610 do nextTick();check(state=='active','lost active') end end
end
if state=='active' then return keyCancel() end
return finish()
"""

cases = """stream cycles key command session world stop new_actor destroyed paused
manual_active manual_key manual_stop manual_scan manual_restore manual_pending manual_unseen
manual_session partial manual_timeout asset_timeout bad_asset bad_rig missing_mesh
resume_key resume_stop resume_scan resume_timeout resume_partial resume_lost swapped empty_identity no_clock
slow_late slow_key slow_stop slow_command slow_session slow_world slow_mesh slow_thin
slow_timeout slow_dark slow_reuse slow_cancel_probe slow_flash slow_partial prestream""".split()
fixture_tests = {'bad_asset':'wrong_asset', 'bad_rig':'poses', 'missing_mesh':'mesh',
                 'no_clock':'fast_no_clock'}
out = {}
failures = []
for name in cases:
    vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
    code = vm.table_from({k:v.decode('utf8') for k,v in files.items()})
    try:
        out[name] = dict(vm.execute(suite, code, fixture_tests.get(name,'stop'), name))
    except Exception as e:
        failures.append((name,str(e)))
        print(name, str(e).splitlines()[0], flush=True)
if failures:
    raise AssertionError(f'{len(failures)} failures; first {failures[0]}')
summary = dict(scope='Offline Lua mock, 60Hz, actual main and look, 5 frame preview delay. Background cases hold the original invisible until tick 98 of resume and emulate a 151-joint source or resident preview.',
               passed=len(out), results=out, sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()},
               fixtureSha256=hashlib.sha256(fixture.encode()).hexdigest())
report_path('Combined.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'end-to-end mock checks',out['cycles'])
