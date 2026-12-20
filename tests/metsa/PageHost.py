"""Exercise main.lua with two synthetic render owners. Does not start or query a client."""
import hashlib
import json
from pathlib import Path
from _paths import MOD, report_path

here = Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

main = (MOD / 'main.lua').read_bytes()

suite = r"""
local src,test=...
local L={}
local env=setmetatable({require=function(k) assert(k=='look'); return L end},{__index=_G})
local mod=assert(load(src,'@main','t',env))()
local phase,nonce,message
local cfg,seq,key,world,different={},0,false,true,false
local page,ui,worldShown,masked,parked=nil,nil,false,false,false
local pageCalls,allowedCalls,starts,worldChecks,probes=0,0,0,0,0
local closes,clears,parks,applies,maskCount,unmasks=0,0,0,0,0,0
local pageWait,worldWait,throwTick,throwClose=0,0,false,false
local t,mockError=0,nil
local function check(ok,why)
 if not ok then mockError=mockError or why;error(why,0) end
end
local function expect(q)
 assert(phase==q,('tick %d expected %s, got %s (%s)'):format(t,q,tostring(phase),tostring(message)))
end
local ctx={
 setting=function(k,d) return cfg[k] or d end,
 key_down=function(k) check(k==0x77,'wrong hotkey');return key end,
 world_ready=function() return world end,
 log=function() end,
 report=function(p,n)
  local token=n:match('^%[([a-f0-9]+)%] ')
  check(token and #token==8,'malformed nonce')
  if nonce then check((nonce==token)==(phase==p),'incorrect nonce transition') end
  if p=='active' then check(worldShown and not ui,'active before world handover') end
  if p=='ready' or p=='blocked' then check(not ui and not worldShown and not masked and not parked,'reported clean before release') end
  phase,nonce,message=p,token,n
 end
}
local function command(a,n)
 seq=seq+1
 cfg={session='1532',action=a,revision=('%032x'):format(seq),nonce=n or nonce}
end
function L.record(c,S)
 check(not ui and not worldShown and not next(S),'record with stale renderers')
 S.seen='1532';coroutine.yield();return '记录完成'
end
function L.cover(c,S,link,id)
 check(not ui and not worldShown and not masked,'world cover overlaps another owner')
 if link then check(link.world==12 and id=='actor-A' and parked,'missing resume context') end
 S.cover={};masked=true;maskCount=maskCount+1
 return true
end
function L.uncover(c,S)
 check(S.cover and masked,'no mask to remove')
 masked=false;S.cover=nil;unmasks=unmasks+1
 return true
end
function L.apply(c,S)
 check(S.seen=='1532' and S.cover and masked and not ui,'unsafe world apply')
 applies=applies+1
 coroutine.yield()
 check(masked and not ui,'cancelled world task resumed')
 parked=false;masked=false;S.cover=nil;S.world=12;worldShown=true
 return '已显示'
end
function L.ticket(c,S)
 check(S.world==12 and worldShown,'ticket before display')
 return {session=S.seen,world=S.world,sourceSlots=299,sourceUsed=187}
end
function L.check(c,S,dt)
 check(worldShown and not ui and dt>0,'world motion overlaps preview')
 worldChecks=worldChecks+1;return true
end
function L.canResume(c,link)
 check(not ui and not worldShown,'probe while another display is visible')
 check(link.world==12 and link.session=='1532','foreign resume')
 probes=probes+1
 if different then return 'different' end
 return true,'actor-A',false,true
end
function L.pageTick(c,link,dt,allowed)
 pageCalls=pageCalls+1
 check(type(allowed)=='boolean' and dt>0 and link.session=='1532' and link.world==12,'invalid UI tick')
 check(allowed==(phase=='waiting_world' and not masked),'page permission mismatch')
 if allowed then
  allowedCalls=allowedCalls+1
  check(not worldShown and not masked and parked,'page before world was parked')
 end
 if throwTick then throwTick=false;error('mock interrupted preview') end
 if not page then ui=nil;return false end
 if allowed then
  if page=='other' then ui=nil
  elseif ui~=page then starts=starts+1;ui=page end
 end
 return true
end
function L.closePages(c)
 closes=closes+1
 if throwClose then throwClose=false;error('mock close interrupted') end
 if pageWait>0 then pageWait=pageWait-1;return false end
 ui=nil;return true
end
function L.clear(c,S,keep)
 clears=clears+1
 check(type(keep)=='boolean','missing cleanup intent')
 if worldWait>0 then worldWait=worldWait-1;return false,'延迟还原','pending' end
 if S.cover then L.uncover(c,S) end
 worldShown=false;parked=keep
 if keep then
  parks=parks+1
  return true,{seen=S.seen,world=12,handle=true}
 end
 return true
end
local function tick(n,dt)
 for i=1,n or 1 do
  t=t+1;mod.on_tick(ctx,dt or .1)
  assert(not mockError,mockError)
  assert(not (ui and (worldShown or masked)),'two displays own the same frame')
 end
end
local function advance(target,limit)
 for i=1,limit or 12 do if phase==target then return end;tick() end
 expect(target)
end
local function clean()
 assert(not ui and not parked and not masked and not worldShown and not mockError,mockError or 'resource leak')
end
local function idle()
 expect('ready');clean()
 local a,b,c=applies,starts,pageCalls
 tick(15)
 assert(a==applies and b==starts and c==pageCalls,'restarted after cancellation')
 expect('ready');clean()
end
local function show(label)
 page=label or 'hero'
 local before=starts
 tick()
 expect('waiting_world')
 assert(not ui and parked and starts==before and not worldShown,'UI started during world suspension')
 tick()
 expect('waiting_world')
 assert(ui==page and starts==before+1)
end
local function back()
 page=nil;advance('active');assert(worldShown and not ui and not parked)
end
local function stop()
 assert(mod.on_stop(ctx)==true,'unexpected pending stop')
 clean()
end
mod.on_start(ctx)
expect('ready')
page='hero';tick(4);assert(pageCalls==0,'page visited without a session');page=nil
command('record');advance('captured');command('apply');advance('active')
assert(pageCalls==0 and applies==1 and not ui)
tick(2)
assert(worldChecks==2 and pageCalls==2 and allowedCalls==0)
if test=='pending_world' or test=='pending_world_f8' or test=='pending_world_restore' then
 worldWait=2;page='hero';tick()
 expect('scanning')
 assert(worldShown and not ui and allowedCalls==0)
 local calls=pageCalls
 if test=='pending_world' then
  advance('waiting_world')
  assert(pageCalls==calls and not ui and parked)
  tick();assert(ui==page)
  back();stop()
 else
  if test=='pending_world_f8' then key=true else command('restore') end
  advance('ready')
  assert(pageCalls==calls and starts==0 and parks==0,'cancelled suspension still opened a page')
  idle();stop()
 end
else
 show()
 local firstNonce=nonce
 if test=='return' then
  tick(60,1/60);assert(starts==1 and probes==0 and worldChecks==2)
  back();assert(applies==2);stop()
 elseif test=='switch_rapid' then
  for i=1,8 do
   page='other';tick(1,1/144);assert(not ui)
   page=i%2==0 and 'party' or 'hero';tick(1,1/144);assert(ui==page)
  end
  assert(probes==0 and applies==1 and starts==9 and nonce==firstNonce)
  back();stop()
 elseif test=='repeated_menus' then
  for i=1,6 do back();show(i%2==0 and 'party' or 'hero') end
  back();assert(applies==8 and parks==7);stop()
 elseif test=='during_cover' or test=='during_resume' then
  page=nil;tick();assert(masked and not ui)
  if test=='during_resume' then tick(2);expect('scanning');assert(applies==2) end
  page='party';tick();expect('waiting_world')
  assert(not masked and not ui and unmasks==1 and parked)
  tick();assert(ui==page)
  back();stop()
 elseif test=='f8' or test=='restore' or test=='stale_command' then
  if test=='stale_command' then
   command('restore',nonce=='00000000' and 'ffffffff' or '00000000')
   tick();expect('waiting_world');assert(ui==page)
  end
  if test=='f8' then key=true else command('restore') end
  tick();assert(closes==1);idle()
 elseif test=='stop' then
  stop();assert(closes==1)
 elseif test=='session_changed' or test=='different_world' then
  if test=='session_changed' then cfg.session='888' else page=nil;different=true end
  tick();idle()
 elseif test=='world_unavailable' then
  world=false;tick(8);assert(ui==page and not masked)
  page=nil;tick(8);expect('waiting_world');assert(not ui and probes==0)
  world=true;back();stop()
 elseif test=='tick_error' or test=='tick_error_pending' or test=='tick_and_close_error' then
  throwTick=true;page=nil
  if test=='tick_error_pending' then pageWait=2 end
  if test=='tick_and_close_error' then throwClose=true end
  local before=probes
  tick();assert(closes>0)
  assert(probes==before and not masked,'page error caused world binding in same tick')
  for i=1,15 do if phase=='active' or phase=='ready' or phase=='blocked' then break end;tick() end
  assert(not ui,'page error did not restore menu')
  if test=='tick_error' then expect('active') else expect('blocked');clean() end
  stop()
 else
  if test=='close_throw' then throwClose=true
  elseif test=='timeout' then pageWait=80
  else pageWait=2 end
  if test=='pending_both' then worldWait=1 end
  local a,b=pageCalls,applies
  if test=='stop_pending' then
   assert(mod.on_stop(ctx)==false and ui,'stop acknowledged before UI release')
   assert(mod.on_stop(ctx)==false and closes==1,'reissued cleanup during stop')
  else
   if test=='f8_pending' then key=true else command('restore') end
   tick()
  end
  expect('scanning');assert(ui and closes==1)
  command('restore')
  tick(2);assert(closes==1 and ui,'cleanup did not respect retry interval')
  if test=='timeout' then
   advance('restore_failed',70);assert(ui and mod.on_stop(ctx)==false)
   pageWait=0;command('restore')
  end
  advance('ready',12)
  assert(closes>=2 and pageCalls==a and applies==b,'another preview started during cleanup')
  idle();stop()
 end
end
assert(not mockError,mockError)
return {ticks=t,worldChecks=worldChecks,worldStarts=applies,parks=parks,probes=probes,
 pageTicks=pageCalls,allowedTicks=allowedCalls,pageStarts=starts,closeCalls=closes,
 worldClearCalls=clears,worldCovers=maskCount,maskCancellations=unmasks,clean=true}
"""

cases = """return switch_rapid repeated_menus during_cover during_resume pending_world
f8 restore stale_command stop session_changed different_world world_unavailable
tick_error tick_error_pending tick_and_close_error f8_pending restore_pending pending_both close_throw stop_pending timeout
pending_world_f8 pending_world_restore""".split()
out, errors = {}, {}
for case in cases:
    vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=16*1024*1024)
    try:
        out[case] = dict(vm.execute(suite, main.decode('utf8'), case))
    except Exception as exc:
        errors[case] = str(exc)
        print('FAILED', case, exc)
if errors:
    raise AssertionError(f'Failed {len(errors)} of {len(cases)} synthetic scenarios: {list(errors)}')
report = {'scope': 'Isolated main.lua with simulated world and page owners. No game, loader, or actual models.',
          'passed': len(out), 'sha256': {'main': hashlib.sha256(main).hexdigest()}, 'results': out}
report_path('PageHost.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf8')
print(f'{len(out)} synthetic page host scenarios passed.')
