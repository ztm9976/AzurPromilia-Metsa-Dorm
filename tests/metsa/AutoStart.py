"""Synthetic automatic startup using the production modules and the Combined scene fixture."""
from pathlib import Path
from _paths import report_path
import hashlib
import json

here = Path(__file__).resolve().parent
combined = (here / 'Combined.py').read_text('utf8')
prefix, marker, _ = combined.partition('suite += r"""')
assert marker and 'LuaRuntime, files' in prefix
env = {'__file__': str(here / 'Combined.py')}
exec(prefix, env)  # Fixture construction only, never the existing case runner.
LuaRuntime, files, suite = env['LuaRuntime'], env['files'], env['suite']
assert set(files) == {'main', 'look', 'mapping', 'offset'}
# The original Combined fixture initially models a fully occluded source.
# Use the same renderer checks, but start with a visible source once ready.
assert suite.count('local function baseVisible()') == 1
suite = suite.replace('local function baseVisible()', 'local sourceShown=true\nlocal function baseVisible()')
suite = suite.replace('return background() and bg.sourceAt and frame>=bg.sourceAt', 'return sourceShown')
suite += r"""
local host,live,booting,ready,key=nil,false,false,false,false
local f7,f7Case=false,scenario:match('^f7_(.+)$')
local roomFinds,roomSeen=0,{}
local state,nonce,note
local keyName='metsa_107004_11a'
local cfg={auto_outfit=keyName,session='712345',nonce='1234abcd',revision=string.rep('f',32),
 action='apply',confirmed_session='712345'}
local cmdCount,coverCalls,applyCalls,recordCalls,wakeups,activeCount,checks,readyCalls=0,0,0,0,0,0,0,0
local saved,log,activity={},{},{}
local assetsBefore,releasesBefore=0,0
local loaderOff=scenario:match('^off_')
local manual=scenario=='manual'
local isFailure=scenario:match('^fail_')
local eligible=true
local gradual=scenario:match('^slow_(.+)')
local probe,requested,assetReady,applyAt,restoredAt,blockedAt=nil,nil,nil,nil,nil,nil
if loaderOff or manual then cfg.auto_outfit=nil end
if scenario=='off_blank' then cfg.auto_outfit='' end
if scenario=='off_spaces' then cfg.auto_outfit=keyName..' ' end
if scenario=='off_case' then cfg.auto_outfit=keyName:upper() end
if scenario=='off_other' then cfg.auto_outfit='metsa_107004_11b' end
if scenario=='off_action' then cfg.action='resume_auto' end
if scenario=='off_saved_pid' then cfg.session=session;cfg.confirmed_session=session;cfg.action='record' end
if scenario=='no_pid' or scenario=='no_keys' then cfg.session=nil;cfg.confirmed_session=nil end
if scenario=='bad_pid' then cfg.session='-1' end
if scenario=='no_keys' then cfg.nonce=nil;cfg.revision=nil;cfg.action=nil end
if scenario=='old_restore' then cfg.action='restore' end
if scenario=='old_auto' then cfg.action='resume_auto' end
if manual then cfg.session=session;cfg.confirmed_session=nil end
-- No manager commands, PID, saved confirmation or settings in a fresh install.
if f7Case then cfg=f7Case=='saved_resume' and {auto_outfit=keyName} or {} end

local guarded={}
for name,fn in pairs(g) do
 if type(fn)=='function' then
  guarded[name]=function(...)
   checks=checks+1
   check(not booting,'game call at module startup '..name)
   return fn(...)
  end
 end
end
local read=guarded.invoke
guarded.invoke=function(o,m,...)
 if f7Case and m=='Find' then
  check(ready and not booting,'room probe outside a ready scene')
  roomFinds=roomFinds+1
 elseif f7Case and o.owner=='room' and m=='get_isVisible' then
  roomSeen[o]=true
 end
 if probe and o.owner=='base' then
  if probe=='material' and m=='get_sharedMaterial' and o==base.renderers[8] then return nil end
  if m=='get_bones' and probe~='material' then
   if probe=='empty' and o==base.renderers[8] then return {} end
   if probe=='null' and o==base.renderers[8] then return nil end
   if probe=='slots199' or probe=='slots200' then
    local n=(probe=='slots199' and o==base.renderers[8]) and 24 or 25
    local sample={};for i=1,n do sample[i]=o.get_bones[i] or o.get_bones[1] end
    return sample
   end
  end
 end
 if gradual and m=='LoadAssetAsync' then
  local h=read(o,m,...)
  check(not requested,'duplicate slow acquisition')
  requested=frame
  h.at=frame+(gradual=='timeout' and 1500 or gradual=='late' and 555 or 132)
  return h
 end
 if gradual and m=='get_IsDone' and o==asset then
  local ok=read(o,m,...)
  if ok and not assetReady then assetReady=frame end
  return ok
 end
 return read(o,m,...)
end
ctx.game=guarded
ctx.world_ready=function()
 readyCalls=readyCalls+1
 check(not booting,'readiness check during startup')
 return ready
end
ctx.key_down=function(v)
 check((v==0x76 or v==0x77) and not booting,'unexpected key poll')
 if v==0x76 then return f7 end
 return key
end
ctx.setting=function(k,d) if cfg[k]==nil then return d end;return cfg[k] end
ctx.log=function(n) log[#log+1]=tostring(n) end
ctx.write_state=function(k,v) saved[k]=v end
ctx.report=function(p,n)
 local token=n:match('^%[([a-f0-9]+)%] .+')
 check(token and #token==8,'malformed runtime ticket')
 if nonce then check((token==nonce)==(state==p),'ticket changed without a phase change') end
 if state~=p then activity[#activity+1]=p end
 if p=='blocked' and not blockedAt then blockedAt=frame end
 if p=='active' and state~='active' then activeCount=activeCount+1 end
 state,nonce,note=p,token,n
end
local function start()
 check(not live,'started twice')
 booting=true
 modules.main,modules.look=nil,nil
 L=env.require('look')
 local cover,apply,record=L.cover,L.apply,L.record
 L.cover=function(...)
  check(not booting and ready and base and model==base and eligible,'early hide on unready or foreign actor')
  if probe=='slots200' then probe=nil end
  coverCalls=coverCalls+1
  hideCount,firstHide=0,nil
  local h=hiddenWrites
  insideCover=true
  local answer=table.pack(pcall(cover,...))
  insideCover=false
  if not answer[1] then error(answer[2],0) end
  if answer[2] then
   check(hiddenWrites-h==8 and firstHide==frame and lastHiddenAt==frame,'partial cover')
   allFlags(base,true,'inside cover');coverFrame=frame
   if gradual then bg.start=frame end
  end
  return table.unpack(answer,2,answer.n)
 end
 L.apply=function(...)
  check(not booting and ready and model==base and eligible,'apply on foreign actor')
  applyAt=frame
  applyCalls=applyCalls+1
  return apply(...)
 end
 L.record=function(...)
  recordCalls=recordCalls+1
  return record(...)
 end
 local old=checks
 state,nonce,note=nil,nil,nil
 host=env.require('main')
 check(host.on_start(ctx)~=false,'startup denied')
 check(checks==old and not view and not pivot and acquired==0 and not insideCover,'startup touched game objects')
 live=true;booting=false;wakeups=wakeups+1
 check(#errors==0,table.concat(errors,','))
end
local function issue(a,pid,token,revision)
 cmdCount=cmdCount+1
 cfg.action=a;cfg.session=pid or session;cfg.nonce=token or nonce
 cfg.revision=revision or string.format('%032x',cmdCount)
end
local function tick()
 frame=frame+1
 check(live,'tick after unload')
 host.on_tick(ctx,1/60)
 if gradual and coverFrame and frame<coverFrame+90 and state=='scanning' then
  allFlags(base,true,'early mask')
 end
 if gradual and coverFrame and frame>=coverFrame+90 and state~='active' then
  allFlags(base,false,'background')
  if not restoredAt then restoredAt=frame end
  local paired=activeCount==0 and 8 or 16
  check(hiddenWrites==paired and restores==paired,'unbalanced or repeated mask outside active phase')
  if not assetReady then check(not previewEnabled(),'display before resource available') end
 end
 assert(#errors==0,table.concat(errors,','))
 if state=='active' then
  check(base and model==base and ready and shown() and shownAfter and frame>=shownAfter+1,'invalid activation')
  allFlags(base,true,'active')
  check(acquired==1 and disposed==0,'wrong active asset lifetime')
 end
end
local function frames(n)for _=1,n do tick()end end
local function expect(p)
 assert(state==p,scenario..' expected '..p..', got '..tostring(state)..' '..tostring(note)..' on frame '..frame)
end
local function wait(p,n)
 for _=1,n do
  tick()
  if state==p then return end
  if state=='blocked' and p~='blocked' then break end
 end
 expect(p)
end
local function clean()
 for r in pairs(original) do
  if r.owner=='base' then check(r.get_forceRenderingOff==false,'left source hidden') end
 end
 check(restores==hiddenWrites,'unbalanced writes')
 check(not pivot or pivot.gone,'orphan pivot')
 check(not view or view.gone,'orphan outfit')
 check(acquired==disposed and acquired<=1,'asset leak or duplicate acquisition')
end
local function dormant(n)
 local a,h,b,d=applyCalls,hiddenWrites,coverCalls,acquired
 frames(n)
 check(a==applyCalls and h==hiddenWrites and b==coverCalls and d==acquired,'unexpected automatic restart')
 clean()
end
local function stop()
 check(live and host.on_stop(ctx)~=false,'failed to unload')
 clean()
 check(host.on_stop(ctx)~=false,'not idempotent on repeated stop')
 clean()
 live=false
end
local function activate()
 wait('active',300)
 check(activeCount==wakeups and acquired==1 and applyCalls==wakeups,'incorrect apply count')
 frames(8);expect('active')
end
local function cancel()
 key=true;wait('ready',3);key=false
 dormant(240);expect('ready')
end
local function waiting()
 frames(60);expect('waiting_world')
 check(applyCalls==0 and coverCalls==0 and acquired==0 and hiddenWrites==0,'premature automatic activity')
end
local function roomShortcut(other)
 model=other
 if f7Case=='unready' then
  room=rig('room');f7=true;frames(30);f7=false;frames(15)
  check(roomFinds==0 and not next(roomSeen),'checked the dorm while unavailable')
  ready=true;model=base;dormant(90);expect('ready');return
 end
 ready=true
 if f7Case=='saved_resume' then
  waiting()
  key=true;wait('ready',3);key=false;dormant(30)
  f7=true;frames(20);f7=false;expect('waiting_world')
  check(roomFinds==0 and not room,'saved preference unexpectedly required the dorm')
  model=base;activate();cancel();return
 end
 dormant(30);expect('ready')
 if f7Case~='missing' and f7Case~='held_retry' then room=rig('room') end
 if f7Case=='hidden' then
  for _,r in ipairs(room.renderers)do r.get_isVisible=false end
 elseif f7Case=='incomplete' then room.renderers[10].get_sharedMesh=nil
 elseif f7Case=='simultaneous' then
  f7,key=true,true;frames(24);f7,key=false,false
  room=nil;model=base;dormant(90);expect('ready')
  check(roomFinds==0,'F8 did not take priority');return
 end
 f7=true;frames(30)
 check(roomFinds>0 and acquired==0,'shortcut did not inspect the dorm safely')
 if f7Case=='missing' or f7Case=='hidden' or f7Case=='incomplete' or f7Case=='held_retry' then
  expect('blocked')
  local n=roomFinds
  room=rig('room');frames(60);expect('blocked')
  check(roomFinds==n and applyCalls==0 and coverCalls==0 and hiddenWrites==0 and not asset,
        'held F7 retried or loaded an outfit after rejection')
  f7=false;frames(18)
  if f7Case~='held_retry' then room=nil;model=base;dormant(90);expect('blocked');return end
  f7=true;frames(30)
 end
 expect('waiting_world')
 for _,r in ipairs(room.renderers) do check(roomSeen[r],'missing a room renderer visibility check') end
 local n=roomFinds
 waiting();check(roomFinds==n,'held F7 rescanned a confirmed dorm')
 f7=false;room=nil
 if f7Case=='restart' then
  stop();model=base;start();dormant(180);expect('ready')
  check(wakeups==2 and roomFinds==n and activeCount==0,'dorm confirmation survived a new session')
  return
 end
 ready=false;waiting();ready=true;model=base;activate()
 if f7Case=='unload' then stop();return end
 cancel()
end
local function run()
 start()
 local before=checks
 frames(45)
 check(checks==before,'read game while world unavailable')
 if not loaderOff and not manual and not f7Case then expect('waiting_world') end
 base=rig('base')
 local other=rig('base')
 other.get_name='pre_1_05_999999'
 other.get_transform.get_name=other.get_name
 if f7Case then roomShortcut(other);return end
 if scenario=='unload_before_world' then stop();return end
 if scenario=='f8_before_world' or scenario=='restore_before_world' then
  if scenario=='f8_before_world' then key=true else issue('restore') end
  frames(15);key=false;model=base;ready=true
  dormant(240);expect('ready');return
 end
 ready=true;model=base
 if loaderOff then
  dormant(180);expect('ready')
  check(recordCalls==0 and not saved['confirmed.json'],'stale manual options used as confirmation')
  issue('resume_auto');dormant(180);expect('ready');return
 end
 if manual then
  dormant(30);expect('ready')
  room=rig('room');issue('record');wait('captured',50)
  check(recordCalls==1,'manual record not executed')
  room=nil;issue('apply');activate();cancel();return
 end
 if scenario=='world_then_other' or scenario=='unload_waiting' or scenario=='f8_waiting'
    or scenario=='restore_waiting' or scenario=='resume_auto' or scenario=='invalid_requests' then
  model=nil;waiting()
  model=other;waiting()
  allFlags(other,false,'other character')
  if scenario=='unload_waiting' then stop();return end
  if scenario=='f8_waiting' or scenario=='restore_waiting' or scenario=='resume_auto' or scenario=='invalid_requests' then
   if scenario=='restore_waiting' then issue('restore') else key=true end
   wait('ready',15);key=false
   model=base;dormant(180);expect('ready')
   if scenario=='invalid_requests' then
    local stale=cfg.revision
    issue('resume_auto',session,nil,stale);dormant(24);expect('ready')
    issue('resume_auto',session,'badnonce');dormant(24);expect('ready')
    for _,s in ipairs({'0','-1','1.2','03',''}) do issue('resume_auto',s);dormant(24);expect('ready') end
    issue('resume_auto',session,nil,string.rep('g',32));dormant(24);expect('ready')
    cfg.auto_outfit=nil;issue('resume_auto');dormant(40);expect('ready');return
   end
   if scenario~='resume_auto' then return end
   issue('resume_auto')
  end
  model=base
 end
 if scenario=='layer13' then
  base.get_layer=13
  for _,r in ipairs(base.renderers)do r.get_gameObject.get_layer=13 end
 end
 if scenario=='slots199' or scenario=='empty' or scenario=='null' or scenario=='material' then
  eligible=false;probe=scenario
  waiting();allFlags(base,false,'readiness gate')
  eligible=true;probe=scenario=='slots199' and 'slots200' or nil
 end
 if gradual then
  wait('scanning',90)
  while frame<coverFrame+89 do tick();expect('scanning') end
  check(requested and acquired==1 and not assetReady and disposed==0 and restores==0,'resource did not pend under mask')
  tick();expect('scanning')
  check(restoredAt==coverFrame+90 and not assetReady and acquired==1 and disposed==0,'did not release original at 1.5 s')
  frames(12);expect('scanning')
  if gradual=='f8' then cancel();return end
  if gradual=='restore' then issue('restore');wait('ready',8);dormant(180);expect('ready');return end
  if gradual=='unload' then stop();return end
  if gradual=='timeout' then
   wait('blocked',680)
   check(not assetReady and blockedAt-applyAt>=719 and blockedAt-applyAt<=720,'slow deadline not 12 seconds')
   check(hiddenWrites==8 and coverCalls==1 and disposed==1,'failed to release slow asset')
   dormant(210);expect('blocked');return
  end
  wait('active',660)
  check(assetReady and assetReady-requested==(gradual=='late' and 555 or 132),'resource availability differs')
  check(coverCalls==1 and applyCalls==1 and hiddenWrites==16 and restores==8 and frame>assetReady,'invalid delayed handoff')
  cancel();return
 end
 if scenario=='late_avatar' then
  base.get_activeInHierarchy=false;waiting();base.get_activeInHierarchy=true
 end
 if scenario=='missing_mesh' then
  local r=base.renderers[1];local mesh=r.get_sharedMesh
  r.get_sharedMesh=nil;waiting();r.get_sharedMesh=mesh
 end
 if scenario=='late_visible' then
  sourceShown=false;waiting();sourceShown=true
 end
 if scenario=='world_reset' then
  model=other;waiting()
  ready=false;model=base;waiting();ready=true
 end
 if scenario=='unload_scan' or scenario=='f8_scan' or scenario=='restore_scan' then
  wait('scanning',90)
  if scenario=='unload_scan' then stop();return end
  if scenario=='f8_scan' then key=true else issue('restore') end
  wait('ready',5);key=false;dormant(240);expect('ready');return
 end
 if isFailure then
  wait('blocked',420);clean()
  check(activeCount==0 and applyCalls==1,'resource failure did not terminate once')
  dormant(300);expect('blocked')
  if scenario=='fail_retry' then
   test='stop';issue('resume_auto')
   for _=1,20 do tick();if state~='blocked' then break end end
   expect('waiting_world');wait('active',240);expect('active')
   check(activeCount==1 and applyCalls==2,'manual re-arm did not recover')
   cancel()
  end
  return
 end
 activate()
 check(not saved['confirmed.json'],'automatic display incorrectly persisted dorm confirmation')
 allFlags(other,false,'foreign untouched')
 if scenario=='unload_active' then stop();return end
 if scenario=='restore_active' then
  issue('restore');wait('ready',12);dormant(240);expect('ready');return
 end
 cancel()
 if scenario=='reload' then
  stop()
  -- Recreate the isolated scene allocation counters only after checking the
  -- previous loader actually released all of its objects and its handle.
  check(acquired==1 and disposed==1,'missing release before reload')
  pivot,view,constraint,sourceItem,asset=nil,nil,nil,nil,nil
  assetsBefore,releasesBefore=acquired,disposed
  acquired,disposed,assigned=0,0,0
  visibleAt,shownAfter,seen,sourceSeen=nil,nil,{},{}
  start();activate();cancel()
 end
end
run()
if live then stop() end
if f7Case then
 check(not next(saved) and cmdCount==0,'shortcut persisted confirmation or generated commands')
 if f7Case=='saved_resume' then
  check(cfg.auto_outfit==keyName and next(cfg,'auto_outfit')==nil,'saved preference changed')
 else check(not next(cfg),'session shortcut persisted an option') end
end
check(manual or (recordCalls==0 and not saved['confirmed.json']),'generated dorm confirmation from startup')
assert(#errors==0,table.concat(errors,','))
return {ticks=frame,loads=wakeups,active=activeCount,record=recordCalls,apply=applyCalls,cover=coverCalls,
 hidden=hiddenWrites,restored=restores,assets=assetsBefore+acquired,released=releasesBefore+disposed,readyCalls=readyCalls,
 maskFrames=restoredAt and restoredAt-coverFrame or nil,assetWaitFrames=assetReady and assetReady-requested or nil,
 timeoutFrames=gradual=='timeout' and blockedAt-applyAt or nil,roomSearches=f7Case and roomFinds or nil,
 states=table.concat(activity,' / ')}
"""
cases = """empty null slots199 material layer13 slow_ready slow_late slow_f8 slow_restore slow_unload slow_timeout
world_then_other no_pid bad_pid no_keys old_restore old_auto late_avatar missing_mesh
late_visible world_reset off_blank off_case off_spaces off_other off_action off_saved_pid off_missing
manual unload_before_world unload_waiting unload_scan unload_active f8_before_world restore_before_world
f8_waiting restore_waiting f8_scan restore_scan restore_active reload resume_auto invalid_requests
fail_wrong_asset fail_remote fail_rig fail_retry
f7_missing f7_hidden f7_incomplete f7_held_retry f7_follow f7_unload f7_restart
f7_saved_resume f7_unready f7_simultaneous""".split()
faults = {'fail_wrong_asset': 'wrong_asset', 'fail_remote': 'remote', 'fail_rig': 'poses',
          'fail_retry': 'remote'}
results, failures = {}, []
for name in cases:
    vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
    code = vm.table_from({k:v.decode('utf8') for k,v in files.items()})
    try:
        results[name] = dict(vm.execute(suite, code, faults.get(name, 'fast_reload'), name))
    except Exception as exc:
        failures.append((name, str(exc)))
        print('FAILED', name, str(exc).splitlines()[0], flush=True)
if failures:
    raise AssertionError(f'{len(failures)} failures; first {failures[0]}')
report = dict(scope='Synthetic 60 Hz loader lifecycle with production main, look, mapping and offset. '
                    'All actors, renderers, settings, asset handles and key presses are fixtures.',
              passed=len(results), results=results,
              sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()},
              fixtures={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
                        for name in ('Render.py','Combined.py')})
report_path('AutoStart.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(results), 'automatic startup checks passed.')
