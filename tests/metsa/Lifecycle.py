"""Synthetic lifecycle tests using the bundled Lua host bootstrap. No game required."""
from pathlib import Path
from _paths import BOOTSTRAP, MOD, report_path
import hashlib, json
here=Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

boot = BOOTSTRAP.read_bytes().replace(b'\r\n', b'\n')
assert hashlib.sha256(boot).hexdigest()=='4520e28a710daca12e89996acd17a62912f8c3c0a610860a618c9f8b11fbf633'
main=(MOD / 'main.lua').read_bytes()
suite=r"""
local source,bootstrap,scenario=...
local id='atelier.metsa.retarget'
local p,token,msg,prior,config,enabled,world,key,seq=nil,nil,nil,nil,{},false,true,false,0
local rec,applied,cleared,checks,visible,cache,owned=0,0,0,0,false,false,nil
local world_error,key_calls=false,0
local reads,worldCalls,reports,ticks,delta=0,0,0,0,0
local canReturn,allowReturn,probes,suspensions=true,false,0,0
local resumeCase=scenario:match('^resume_')
local asyncCase=scenario:match('^resume_pending_')
local warmCase=scenario:match('^resume_warm_(.+)$')
local handle,kept,reused,released,keepTrace={},0,0,0,''
local recoveryCase=scenario:match('^resume_cover_lod_recovery_(.+)$')
local originalVisible,cleanupWait=true,0
local lodCase=scenario:match('^resume_cover_lod_(.+)$')
local light,assemble,lodRuns,background,pauses=false,false,0,0,0
local coverCase=scenario:match('^resume_cover_(.+)$')
if coverCase and coverCase~='cold' then warmCase='cover' end
local covers,handed,rolled,coverOwner,coverData,coverTick,clearTick,protocolError=0,0,0
local uncovered=0
local function protocol(ok,why)
 if not ok then protocolError=why;error(why,0) end
end
local transfer=scenario:match('^resume_tp_')
local traces={}
local identity,fast,releaseCleanup='model-A',0,false
local perf={}
local function expect(s) assert(p==s,'expected '..s..', got '..tostring(p)..' '..tostring(msg)) end
local function issue(a,n,s,r)
 seq=seq+1
 config={action=a,revision=r or string.format('%032x',seq),nonce=n or token,session=s or '1532'}
end
local game={}
function game.find(ns,k) worldCalls=worldCalls+1;assert(k=='AzurWorld');return {} end
function game.invoke(_,name)
 worldCalls=worldCalls+1
 if world_error then error('world not available') end
 if name=='get_WorldCreated' then return world end
 if name=='get_mainControlEntityId' then return 123 end
 return true
end
local look={}
function look.record(ctx,S)
 assert(ctx.id==id and not cache and next(S)==nil)
 rec=rec+1;owned=S;S.entry=83;cache=true;S.seen='1532'
 coroutine.yield()
 if scenario=='timeout_record' then while true do coroutine.yield() end end
 if scenario=='record_error' then error('记录中断',0) end
 if scenario=='record_nil' then return end
 if scenario=='late_record_restore' then issue('restore') end
 return '记录完成'
end
if coverCase then
 if lodCase or coverCase:match('^uncover_') then
  function look.uncover(ctx,S)
   protocol(ctx.id==id and S==coverOwner and S.cover==coverData and S.handle==handle,'incorrect uncover ownership')
   if lodCase and lodCase:match('^verify_') and S.step=='验证跟随' and lodCase~='verify_optional' then
    protocol(pauses==1,'failed to pause all pieces before restoring original')
   end
   uncovered=uncovered+1
   if coverCase=='uncover_fail' or lodCase=='uncover_fail' or lodCase=='verify_uncover_fail' then return false end
   if coverCase=='uncover_throw' then error('归还失败',0) end
   rolled=rolled+1;clearTick=ticks;S.cover=nil;coverOwner,coverData=nil,nil
   return true
  end
 end
 function look.cover(ctx,S,t,idNow)
  protocol(ctx.id==id and S.seen=='1532' and not coverOwner and not S.cover and not visible,'invalid or duplicate cover')
  if applied==0 then
   protocol(not t and not idNow and S==owned and S.entry==83 and not S.fast,'wrong manual cover context')
  else
   protocol(t and t.world==12 and t.session=='1532' and idNow==identity and type(identity)=='string' and identity~=''
      and canReturn==true and allowReturn,'wrong automatic cover context')
   if warmCase then protocol(S==owned and S.handle==handle,'lost cached cover owner') end
  end
  covers=covers+1;coverTick=ticks;coverOwner=S;coverData={actor=idNow};S.cover=coverData
  if (coverCase=='manual_fail' and applied==0) or (coverCase=='partial' and applied==1) then
   return false,'部分隐藏失败'
  end
  if (coverCase=='manual_throw' and applied==0) or (coverCase=='throw' and applied==1) then
   error('部分隐藏异常',0)
  end
  return true
 end
end
function look.apply(ctx,S)
 if coverCase then
  protocol(coverOwner==S and S.cover==coverData and not visible,'apply without original cover')
  protocol(ticks-coverTick==(applied==0 and 1 or 2),'incorrect first application frame')
  if (coverCase=='manual_timeout' and applied==0) or (coverCase=='apply_timeout' and applied==1)
    or (coverCase=='frames' and applied==1) then
   while true do coroutine.yield() end
  end
  if coverCase=='apply_throw' and applied==1 then error('移交失败',0) end
  handed=handed+1;S.cover=nil;coverOwner,coverData=nil,nil
 end
 if applied==0 and coverCase then
  assert(S.fast==true and not S.identity and S.fastFrames==1,'manual cover must use fast path')
 elseif applied==0 then assert(not S.fast and not S.identity and not S.fastFrames,'first apply must be manual') end
 if resumeCase and applied>0 then
  assert(S.fast==true and S.identity==identity and S.fastFrames==1,'wrong resume identity or flags')
  if warmCase then
   assert(cache and not visible and S==owned and S.handle==handle,'incorrect cached owner')
   assert(S.seen=='1532' and S.entry==nil)
   reused=reused+1
  else
   assert(owned==nil and not cache and S.seen=='1532' and S.entry==nil)
  end
  assert(allowReturn and canReturn==true)
  owned=S;S.entry=83;cache=true
 end
 assert(ctx.id==id and cache and owned==S and S.entry==83)
 applied=applied+1;S.entry=84;visible=true
 coroutine.yield()
 if scenario=='timeout_apply' then while true do coroutine.yield() end end
 if scenario=='apply_error' or scenario=='apply_and_clear_error' then error('应用中断',0) end
 if warmCase=='retry' and applied==2 then
  S.step='验证跟随';S.retryable=true
  error('temporary rebuild',0)
 end
 if transfer and applied>1 then
  S.step='验证跟随'
  if scenario=='resume_tp_different_commit' then
   S.world=77
  elseif scenario=='resume_tp_unauthorized' then
   S.step='核实已购睡衣的本地引用'
   error(S.step..' · 资源不可用。',0)
  elseif scenario=='resume_tp_invalid_mesh' then
   error(S.step..' · 部件 1 的显示资源不完整。',0)
  elseif scenario=='resume_tp_lost' and applied==2 then
   error(S.step..' · 独立外观未稳定显示，可见峰值 2/10，已保留原皮。',0)
  elseif (scenario=='resume_tp_actor' or scenario=='resume_tp_foreign') and applied==2 then
   S.step='读取动作源';S.retryable=scenario=='resume_tp_actor'
   error(S.step..' · 操控角色或场景发生变化，已停止。',0)
  elseif scenario=='resume_tp_stop_on_failure' then
   issue('restore');S.retryable=true;error('temporary rebuild',0)
  elseif scenario=='resume_tp_cap' or (scenario=='resume_tp_twice' and applied<=3)
    or (applied==2 and (scenario=='resume_tp_rebuilt' or scenario:match('^resume_tp_wait_'))) then
   S.retryable=true;S.rebuild=true;error('temporary rebuild',0)
  end
 end
 if scenario=='resume_interrupted' and applied>1 then error('automatic preview interrupted',0) end
 if scenario=='apply_nil' then return nil end
 if scenario=='late_apply_restore' then issue('restore') end
 return '正在显示'
end
function look.ticket(ctx,S)
 if resumeCase then
  assert(ctx.id==id and S.seen=='1532' and cache)
  if recoveryCase then
   return {session=S.seen,world=S.world or 12,sourceSlots=recoveryCase=='no_baseline' and 0 or 299,sourceUsed=187}
  end
  return {session=S.seen,world=S.world or 12}
 end
end
function look.canResume(ctx,t)
 assert(resumeCase and t.world==12 and t.session=='1532')
 probes=probes+1
 if ctx.setting('session','')~=t.session then return 'different' end
 if recoveryCase then return canReturn,identity,light,originalVisible end
 if lodCase then return canReturn,identity,light end
 return canReturn,identity
end
function look.check(ctx,S,dt)
 assert(dt==delta and dt>0)
 if resumeCase and not allowReturn then
  checks=checks+1
  return false,'暂离角色',true
 end
 if scenario=='resume_tp_flash' and applied>=2 then return false,'隐藏',true end
 if scenario=='cadence' then checks=checks+1;return true,'正在同步动作' end
 assert(ctx.id==id and S==owned and S.entry==84 and visible)
 checks=checks+1
 if scenario=='switch' or scenario=='pending_switch' then return false,'当前角色改变' end
 if scenario=='check_error' then error('检查中断',0) end
 if scenario=='check_nil' then return nil end
 return true
end
function look.clear(ctx,S,keep)
 assert(ctx.id==id and (owned==nil or owned==S))
 assert(type(keep)=='boolean' and (not keep or resumeCase),'keep must be explicit, resume only')
 cleared=cleared+1
 if coverCase and coverOwner then
  protocol(S==coverOwner and S.cover==coverData,'cleanup lost the hidden original')
  if coverCase=='pending' and cleared==2 then return false,'原皮恢复中','pending' end
  rolled=rolled+1;clearTick=ticks;S.cover=nil;coverOwner,coverData=nil,nil
 end
 if warmCase then
  assert(owned==S and cache and (S.handle==handle or (not S.handle and kept==0)))
  keepTrace=keepTrace..(keep and 'K' or 'D')
  if warmCase:match('^pending_') and cleared<3 then return false,'暂挂中','pending' end
  if keep then
   if S.suspended then suspensions=suspensions+1 end
   assert(S.suspended or S.retryable or S.handle==handle)
   if warmCase=='new' then S={} end
   for k in pairs(S)do S[k]=nil end
   S.handle=handle;owned=S;visible=false
   kept=kept+1
   return true,S
  end
  if warmCase=='release_pending' and cleared<4 then return false,'等待释放','pending' end
  if warmCase=='hard' and cleared==2 then return false,'暂存清理失败' end
  assert(released==0,'double cache release')
  released=released+1;visible,cache,owned=false,false,nil
  return true,nil
 end
 if S.rebuild and scenario:match('^resume_tp_wait_') then
  assert(owned==S)
  if scenario=='resume_tp_wait_hard' then return false,'unconfirmed cleanup' end
  if cleared<=3 then return false,'pending cleanup','pending' end
 end
 if S.suspended then
  assert(resumeCase and owned==S)
  if not S.counted then S.counted=true;suspensions=suspensions+1 end
  if asyncCase and not releaseCleanup and (cleared<3 or scenario=='resume_pending_timeout' or scenario=='resume_pending_slow' or scenario=='resume_pending_backoff') then
   return false,'暂挂中','pending'
  end
 end
 if scenario:match('^pending_') and owned then
  assert(S==owned and S.entry==84,'lost cleanup state')
  if scenario=='pending_hard' and cleared==2 then return false,'显示部件仍在切换，请重试。' end
  if scenario=='pending_throw' and cleared==2 then error('retry failure') end
  local probes=({pending_timeout=21,pending_limit=20,pending_slow=22,pending_stop=2,pending_repeat=4})[scenario] or 1
  if cleared<=probes then return false,'显示部件仍在切换，请重试。','pending' end
 end
 if cleared==1 and (scenario=='clear_false' or scenario=='stop_pending' or scenario=='apply_and_clear_error') then
  return false,'稍后重试'
 end
 if cleared==1 and scenario=='clear_throw' then error('异常',0) end
 visible,cache,owned=false,false,nil
 return true
end
if lodCase then
 -- Park ten validated pieces while simulating the host's lower-detail avatar.
 local clear,apply=look.clear,look.apply
 if lodCase~='verify_optional' then
  function look.pauseProbe(ctx,S)
   protocol(ctx.id==id and S==owned and S==coverOwner and S.handle==handle and
      #S.views==10 and S.step=='验证跟随' and not visible and uncovered==0,'invalid probe pause')
   pauses=pauses+1
   if lodCase=='verify_pause_throw' then error('pause failed',0) end
   return lodCase~='verify_pause_fail'
  end
 end
 function look.clear(ctx,S,keep)
  if recoveryCase and recoveryCase:match('^pending_') and lodRuns==3 and keep and cleanupWait<2 then
   cleanupWait=cleanupWait+1
   return false,'等待原皮恢复','pending'
  end
  local ok,keptState,state=clear(ctx,S,keep)
  if ok and keep and keptState then
   keptState.step='常驻待机';keptState.views={}
   for i=1,10 do keptState.views[i]={} end
  end
  return ok,keptState,state
 end
 function look.apply(ctx,S)
  if applied==0 then return apply(ctx,S) end
  protocol(ctx.id==id and S==owned and S.handle==handle and S.seen=='1532' and cache and not visible,'lost parked state')
  protocol(S.fast and S.fastFrames==1 and S.identity==identity and allowReturn and canReturn==true,'bad automatic schedule')
  lodRuns=lodRuns+1
  if recoveryCase then
   protocol(lodRuns<=4,'unbounded delayed attempt')
   S.world=12
   if lodRuns==4 then
    protocol(not coverOwner and not S.cover and S.slow==true and originalVisible==true and light==false and
      S.baselineSlots==299 and S.baselineUsed==187,'recovery must start from a visible full rig in background')
    if recoveryCase=='slow_timeout' then while true do coroutine.yield() end end
   end
   local c=lodRuns==3 and recoveryCase or ''
   if lodRuns<=3 and not (lodRuns==1 and recoveryCase=='flash') or recoveryCase=='second_failure' then
    S.step='验证跟随';S.retryable=true
    local why='验证期间原皮部件发生变化，重新匹配。'
    if c=='source' then S.step='读取动作源';why='检查中外观资源发生变化。'
    elseif c=='hide' then S.step='临时隐藏原皮';why='原皮网格发生变化。'
    elseif c=='wrong_step' then S.step='核对原皮'
    elseif c=='wrong_reason' then why=why..'!'
    elseif c=='wrong_world' then S.world=99
    elseif c=='wrong_user' then S.seen='729'
    elseif c=='blocked' then S.retryable=false
    elseif c=='implicit' then S.retryable=nil
    elseif c=='stale' then config.session='729'
    elseif c=='no_identity' then S.identity=nil end
    error(S.step..' · '..why,0)
   end
  end
  if lodCase:match('^verify_') then
   protocol(S==coverOwner and S.cover==coverData,'missing mask at verification')
   S.step=lodCase=='verify_rig' and '核对独立骨架' or '验证跟随'
   if lodCase=='verify_source' then S.step='读取动作源' end
   if lodCase=='verify_short' then S.views[10]=nil end
   if lodCase=='verify_wrongstage' then S.step='核实已购睡衣的本地引用' end
   while not assemble do coroutine.yield() end
  elseif lodCase=='chain' and lodRuns==2 then
   protocol(not S.cover and S.slow and S.handle==handle and #S.views==10,'low-detail followup not staged safely')
   S.step='验证跟随'
   while not assemble do coroutine.yield() end
  end
  if lodCase=='cap' or (lodCase=='retry' and lodRuns==1) then
   S.retryable=true;S.step='验证跟随';error('temporary rebuild',0)
  end
  if S.cover then
   protocol(S==coverOwner and S.cover==coverData,'wrong foreground transfer')
   handed=handed+1;S.cover=nil;coverOwner,coverData=nil,nil
  else
   protocol(S.slow==true and not coverOwner and not visible and (uncovered>0 or (recoveryCase and rolled>0)),'unsafe background handoff')
   background=background+1
  end
  reused=reused+1;applied=applied+1;visible=true;S.entry=84;S.step='跟随'
  coroutine.yield()
  return '正在显示'
 end
end
local host={
 registry=function() return {{id=id,entry='main.lua',enabled=enabled,depends={}}} end,
 read=function(m,f) assert(m==id);if f=='main.lua' then return source end;assert(f=='look.lua');return 'return azml.game.look' end,
 config=function(m,k,d) assert(m==id);reads=reads+1;return config[k] or d end,
 key_down=function(v)assert(v==0x77);key_calls=key_calls+1;return key end,
 log=function(m,n)
  if m==id and n:match('^快速续穿准备 ') then fast=fast+1 end
  if m==id and n:match('^续穿 ') then traces[#traces+1]=n end
 end,
 report=function(m,q,n)
  assert(m==id)
  if q=='active' then reports=reports+1 end
  if q~='disabled' and q~='starting' and q~='stop_failed' then
   assert(q~='failed',n)
   local t=assert(n:match('^%[([a-f0-9]+)%] .+'),n)
   assert(#t==8)
   if token then assert((t==token)==(q==prior),'nonce did not follow state transition') end
   prior,token=q,t
  end
  p,msg=q,n
 end
}
game.look=look
local env=setmetatable({__AZML_HOST=host,__AZML_GAME=game},{__index=_G})
assert(load(bootstrap,'bootstrap','t',env))()
local function frames(n,dt)
 delta=dt or .1
 for _=1,n do ticks=ticks+1;env.__AZML_TICK(delta) end
end
local function cmd(a)issue(a);frames(2)end
local function clean()assert(not visible and not cache and owned==nil and not coverOwner)end
local function quiet()
 clean();local arec,ap=rec,applied;frames(12);clean();assert(arec==rec and ap==applied)
end
local function capture()
 cmd('record');expect('scanning');frames(2);expect('captured');assert(cache and rec==1)
end
local function applying()
 capture();cmd('apply');expect('scanning');frames(1);assert(visible)
end
local function active()
 applying();frames(1);expect('active');assert(visible and applied==1)
end
local function early()
 local dt=1/144
 local function undone(state,n)
  expect(state)
  assert(rolled==1 and not coverOwner and not visible and applied==n and handed==n and covers==n+1)
  if state=='waiting_world' then
   key=true;frames(1,dt);expect('ready');key=false
  end
  quiet()
 end
 local function timeoutAtLimit(elapsed)
  frames(1,1.499-elapsed);assert(coverOwner and rolled==0 and not visible)
  frames(1,.001);undone('blocked',handed)
 end
 capture();issue('apply');frames(1,.1)
 expect('captured');assert(covers==0 and applied==0)
 frames(1,.1);assert(covers==1 and coverTick==ticks and applied==0 and not visible)
 if coverCase=='manual_fail' or coverCase=='manual_throw' then undone('blocked',0);return end
 expect('scanning');assert(coverOwner==owned and handed==0)
 if coverCase=='manual_cancel' then key=true;frames(1,dt);undone('ready',0);return end
 if coverCase=='manual_timeout' then frames(1,dt);timeoutAtLimit(dt);return end
 frames(1,dt);assert(applied==1 and handed==1 and not coverOwner and visible)
 frames(1,dt);expect('active')
 canReturn=false;frames(1,dt);expect('waiting_world')
 assert(not visible and cleared==1 and probes==0)
 frames(4,dt);assert(probes==4 and covers==1 and not coverOwner)
 allowReturn,canReturn=true,true
 identity='';frames(1,dt);assert(probes==5 and covers==1)
 identity='model-A';frames(1,dt)
 assert(covers==2 and probes==6 and coverTick==ticks and applied==1 and not visible)
 if coverCase=='partial' or coverCase=='throw' then undone('blocked',1);return end
 expect('waiting_world');assert(coverOwner and not visible)
 if coverCase:match('^uncover_') then
  local original=coverOwner
  if coverCase=='uncover_lost' then canReturn=false else identity='model-B' end
  frames(1,dt);assert(uncovered==1 and clearTick==ticks)
  if coverCase=='uncover_throw' then undone('blocked',1);return end
  if coverCase=='uncover_fail' then assert(cleared==2);undone('waiting_world',1);return end
  expect('waiting_world');assert(cleared==1 and rolled==1 and owned==original)
  if coverCase=='uncover_lost' then
   assert(not coverOwner);canReturn=true;frames(1,dt);expect('waiting_world')
  end
  assert(covers==3 and coverOwner==original and coverData.actor==identity and coverTick==ticks)
  frames(1,dt);expect('scanning');assert(applied==1 and not visible)
  frames(1,dt);assert(applied==2 and visible and handed==2 and not coverOwner)
  frames(1,dt);expect('active')
  key=true;frames(1,dt);expect('ready');quiet();assert(rolled==1 and released==1);return
 end
 if coverCase=='f8' then key=true;frames(1,dt);undone('ready',1);return
 elseif coverCase=='restore' then issue('restore');frames(1,dt);undone('ready',1);return
 elseif coverCase=='stop' then enabled=false;frames(1,.6);undone('disabled',1);return
 elseif coverCase=='session' then config.session='2345';frames(1,dt);undone('ready',1);return
 elseif coverCase=='different' then canReturn='different';frames(1,dt);undone('ready',1);return
 elseif coverCase=='world' then world=false;frames(1,dt);undone('waiting_world',1);return
 elseif coverCase=='lost' then canReturn=false;frames(1,dt);undone('waiting_world',1);return
 elseif coverCase=='missing' then identity=nil;frames(1,dt);undone('waiting_world',1);return
 elseif coverCase=='swap' then identity='model-B';frames(1,dt);undone('waiting_world',1);return
 elseif coverCase=='pending' then
  key=true;frames(1,dt);expect('scanning')
  assert(cleared==2 and coverOwner and not visible and rolled==0)
  frames(1,.299);assert(coverOwner and probes==6)
  frames(1,.001);undone('ready',1);return
 elseif coverCase=='lag' then frames(1,1.501);undone('blocked',1);return end
 frames(1,dt);expect('scanning')
 assert(probes==7 and covers==2 and not visible and coverOwner and applied==1)
 if coverCase=='preflight_swap' then identity='model-B';frames(1,dt);undone('waiting_world',1);return end
 if coverCase=='preflight_f8' then key=true;frames(1,dt);undone('ready',1);return end
 frames(1,dt)
 if coverCase=='apply_throw' then undone('blocked',1);return end
 if coverCase=='apply_timeout' then timeoutAtLimit(dt*2);return end
 if coverCase=='frames' then
  frames(718,.001);assert(coverOwner and rolled==0 and coverData.frames==720)
  frames(1,.001);undone('blocked',1);return
 end
 assert(applied==2 and handed==2 and probes==8 and visible and not coverOwner)
 frames(1,dt);expect('active');assert(fast==1)
 key=true;frames(1,dt);expect('ready');quiet();assert(rolled==0 and covers==2)
end
local function lod()
 local dt=.01
 local function stop(state)
  expect(state);quiet()
  assert(rec==1 and released==1 and applied==1 and not visible and background==0)
 end
 local function success(bg)
  expect('scanning');frames(2,dt);expect('active')
  assert(applied==2 and visible and fast==1 and background==bg)
  key=true;frames(1,dt);expect('ready');quiet();assert(released==1)
 end
 active()
 canReturn=false;frames(1,dt);expect('waiting_world')
 assert(covers==1 and not coverOwner and not visible and owned.handle==handle and #owned.views==10)
 allowReturn,canReturn=true,true
 if lodCase=='chain' then
  -- First warmed resume succeeds, then the world substitutes a smaller rig.
  light=false;frames(4,dt);expect('active')
  assert(visible and covers==2 and handed==2 and fast==1 and reused==1)
  frames(130,dt);allowReturn,canReturn=false,false;frames(1,dt);expect('waiting_world')
  assert(not visible and suspensions==2 and kept==2)
  allowReturn,canReturn=true,true;identity='model-151';light=true;frames(1,dt)
  frames(149,dt);assert(coverOwner and covers==3)
  frames(1,dt);assert(not coverOwner and not visible and uncovered==1)
  frames(90,dt);expect('scanning')
  frames(490,dt);expect('scanning')
  assert(lodRuns==2 and not visible and not coverOwner and covers==3 and owned.step=='验证跟随')
  assemble=true;frames(2,dt);expect('active')
  assert(visible and background==1 and rec==1 and applied==3 and fast==2)
  key=true;frames(1,dt);quiet();assert(released==1);return
 end
 local hz=tonumber(lodCase:match('^hz(%d+)'))
 if hz then
  local hide=math.ceil(1.5*hz)
  local settle=math.ceil(2.4*hz)
  light=true;dt=1/hz
  frames(1,dt);expect('waiting_world');assert(covers==2)
  frames(hide-1,dt);assert(coverOwner and not visible)
  frames(1,dt);assert(not coverOwner and owned.slow and uncovered==1)
  frames(settle-hide-1,dt);expect('waiting_world');assert(lodRuns==0)
  frames(1,dt);success(1);assert(covers==2)
  perf.syntheticHideSeconds=hide/hz;perf.syntheticStableSeconds=settle/hz;return
 end
 local verify=lodCase:match('^verify_')
 light=not verify
 frames(1,dt);expect('waiting_world')
 assert(covers==2 and coverOwner==owned and coverTick==ticks and probes==1)
 if verify then
  frames(1,dt);expect('scanning')
  frames(1,dt);assert(lodRuns==1 and owned.step)
  frames(147,dt);expect('scanning')
  assert(coverOwner and pauses==0 and uncovered==0)
  frames(1,dt)
  if lodCase=='verify_short' or lodCase=='verify_wrongstage' then
   assert(pauses==0 and uncovered==0);stop('blocked');return
  elseif lodCase=='verify_pause_throw' or lodCase=='verify_pause_fail' then
   assert(pauses==1 and uncovered==0);stop('blocked');return
  elseif lodCase=='verify_uncover_fail' then
   assert(pauses==1 and uncovered==1);stop('blocked');return
  end
  expect('scanning')
  local noPause=lodCase=='verify_rig' or lodCase=='verify_optional' or lodCase=='verify_source'
  assert(not visible and not coverOwner and owned.slow and clearTick==ticks and uncovered==1 and pauses==(noPause and 0 or 1))
  if lodCase=='verify_f8' then key=true;frames(1,dt);stop('ready');return end
  if lodCase=='verify_session' then config.session='2345';frames(1,dt);stop('ready');return end
  if lodCase=='verify_timeout' then
   frames(451,dt);expect('scanning');assert(covers==2 and pauses==1 and not visible)
   frames(1,dt);stop('blocked');assert(msg:find('超时',1,true));return
  end
  frames(300,dt);expect('scanning');assert(covers==2 and not visible and not coverOwner)
  assemble=true;success(1);return
 end
 if lodCase=='large_first' then
  frames(15,dt);expect('waiting_world')
  light=false;frames(1,dt);expect('waiting_world')
  frames(1,dt);assert(covers==2 and uncovered==0);success(0);return
 end
 if lodCase=='swap_first' then
  frames(100,dt);identity='model-B';frames(1,dt)
  assert(uncovered==1 and covers==3 and coverOwner and coverTick==ticks and not visible)
 end
 local before=uncovered
 frames(149,dt);expect('waiting_world')
 assert(coverOwner and uncovered==before and not visible and lodRuns==0)
 frames(1,dt)
 if lodCase=='uncover_fail' then assert(uncovered==1);stop('blocked');return end
 expect('waiting_world');assert(not coverOwner and uncovered==before+1 and clearTick==ticks and owned.slow and lodRuns==0)
 local count=covers
 if lodCase=='f8' then key=true;frames(1,dt);stop('ready');return
 elseif lodCase=='restore' then issue('restore');frames(1,dt);stop('ready');return
 elseif lodCase=='world' then canReturn='different';frames(1,dt);stop('ready');return
 elseif lodCase=='session' then config.session='2345';frames(1,dt);stop('ready');return
 elseif lodCase=='stop' then enabled=false;frames(1,.6);stop('disabled');return
 elseif lodCase=='large_after' then
  light=false;identity='model-B';frames(1,dt);expect('waiting_world')
  frames(15,dt);expect('waiting_world')
  frames(1,dt);assert(covers==count);success(1);return
 elseif lodCase=='lost' then
  canReturn=false;frames(12,dt);canReturn=true
  frames(1,dt);expect('waiting_world')
  frames(239,dt);expect('waiting_world')
 elseif lodCase=='swap_after' then
  identity='model-B';frames(1,dt);expect('waiting_world')
  frames(239,dt);expect('waiting_world')
 else
  frames(89,dt);expect('waiting_world')
 end
 assert(covers==count and lodRuns==0 and not coverOwner and not visible)
 frames(1,dt);expect('scanning');assert(covers==count)
 if lodCase=='preflight_swap' then
  identity='model-C';light=false
  frames(1,dt);expect('waiting_world');assert(lodRuns==0 and not coverOwner)
  frames(16,dt);expect('waiting_world')
  frames(1,dt);success(1);assert(covers==count);return
 end
 if lodCase=='retry' or lodCase=='cap' then
  frames(1,dt);expect('waiting_world');assert(lodRuns==1 and not visible and not coverOwner)
  frames(600,dt)
  if lodCase=='cap' then
   stop('blocked');assert(lodRuns==3 and covers==count and traces[#traces]=='续穿 中止 重试 2')
  else
   expect('active');assert(lodRuns==2 and covers==count and visible and background==1)
   key=true;frames(1,dt);quiet()
  end
  return
 end
 success(1);assert(covers==count)
end
local function recovery()
 local c=recoveryCase
 local function ended(state,n)
  expect(state);quiet()
  assert(lodRuns==n and released==1 and not coverOwner and not visible and covers==4 and rec==1)
 end
 active()
 canReturn=false;frames(1,.01);expect('waiting_world')
 allowReturn,canReturn=true,true
 for i=1,3 do
  identity='model-'..i
  frames(3,.01);assert(lodRuns==i)
  if i==1 and c=='flash' then
   frames(1,.01);expect('active');allowReturn=false;frames(1,.01);allowReturn=true
  end
  if i<3 then expect('waiting_world') end
 end
 if c=='stale' then ended('ready',3);return end
 if c=='wrong_step' or c=='wrong_reason' or c=='blocked' or c=='implicit' or
    c=='wrong_world' or c=='wrong_user' or c=='no_baseline' or c=='no_identity' then
  ended('blocked',3);return
 end
 if c:match('^pending_') then
  expect('scanning');local previous=probes
  if c=='pending_cancel' then key=true;frames(1,.04);ended('ready',3);return end
  frames(1,.04);expect('scanning');assert(cleanupWait==2 and probes==previous)
  frames(1,.04);assert(probes==previous)
 end
 expect('waiting_world')
 assert(not coverOwner and not visible and owned and cache and covers==4)
 assert(traces[#traces]=='续穿 延迟等待 重试 2')
 if c~='same' then identity='model-4' end
 if c=='reduced' then light=true
 elseif c=='not_visible' then originalVisible=false
 elseif c=='missing_visible' then originalVisible=nil
 elseif c=='missing_slots' then light=nil end
 if c=='same' or c=='reduced' or c=='not_visible' or c=='missing_visible' or c=='missing_slots' then
  frames(119,.1);expect('waiting_world');assert(covers==4 and lodRuns==3 and not coverOwner)
  frames(1,.1);ended('blocked',3);assert(msg:find('超时',1,true));return
 end
 if c=='f8' then key=true;frames(1,.01);ended('ready',3);return
 elseif c=='restore' then issue('restore');frames(1,.01);ended('ready',3);return
 elseif c=='stop' then enabled=false;frames(1,.6);ended('disabled',3);return
 elseif c=='left' then world=false;frames(1,.01);ended('ready',3);return
 elseif c=='different' then canReturn='different';frames(1,.01);ended('ready',3);return
 elseif c=='gone' then canReturn=false;frames(1,.01);ended('ready',3);return
 elseif c=='session' then config.session='2001';frames(1,.01);ended('ready',3);return
 elseif c=='low_full' then
  light=true;frames(45,.1);expect('waiting_world')
  identity='restored';light=false
 elseif c=='swap' or c=='back' then
  frames(80,.01);expect('waiting_world');identity=c=='back' and 'model-3' or 'full-5'
 elseif c=='flicker' then
  frames(80,.01);originalVisible=false;frames(1,.01);expect('waiting_world');originalVisible=true
 elseif c=='unstable' then
  frames(80,.01);light=true;frames(1,.01);expect('waiting_world');light=false
 elseif c=='hitch' then
  frames(2,1);expect('waiting_world');identity='full-6'
 end
 frames(80,.01);expect('waiting_world')
 assert(covers==4 and not coverOwner and lodRuns==3)
 frames(1,.01);expect('scanning')
 assert(traces[#traces]=='续穿 延迟启动 重试 2' and lodRuns==3)
 if c=='preflight_swap' then identity='full-7';frames(1,.01);ended('blocked',3);return
 elseif c=='preflight_mask' then originalVisible=false;frames(1,.01);ended('blocked',3);return
 elseif c=='preflight_light' then light=true;frames(1,.01);ended('blocked',3);return
 elseif c=='preflight_restore' then issue('restore');frames(1,.01);ended('ready',3);return end
 frames(1,.01);assert(lodRuns==4)
 if c=='second_failure' then ended('blocked',4);return
 elseif c=='slow_timeout' then
  frames(599,.01);expect('scanning')
  frames(1,.01);ended('blocked',4);return
 elseif c=='inflight_swap' then identity='full-8';frames(1,.01);ended('blocked',4);return
 elseif c=='inflight_left' then world=false;frames(1,.01);ended('ready',4);return
 elseif c=='inflight_session' then config.session='2026';frames(1,.01);ended('ready',4);return
 elseif c=='inflight_f8' then key=true;frames(1,.01);ended('ready',4);return end
 frames(1,.01);expect('active')
 assert(visible and background==1 and applied==(c=='flash' and 3 or 2))
 if c=='flash_after' then allowReturn=false;frames(1,.01);ended('blocked',4);return end
 key=true;frames(1,.01);ended('ready',4)
end
local function run()
 expect('disabled')
 if scenario=='disabled_idle' then
  frames(600,1/60);expect('disabled')
  assert(reads==0 and worldCalls==0 and key_calls==0 and rec==0 and applied==0 and cleared==0 and checks==0)
  return
 end
 issue('record','00000000')
 enabled=true;frames(8);expect('ready');assert(rec==0)
 if recoveryCase then return recovery() end
 if lodCase then return lod() end
 if coverCase then return early() end
 if scenario=='invalid' then
  for _,v in ipairs({'0','-1','1.2','00042','1a',''}) do issue('record',nil,v);frames(4) end
  for _,v in ipairs({'bad',('g'):rep(32),('1'):rep(31),('2'):rep(33),('B'):rep(32)})do issue('record',nil,nil,v);frames(4) end
  issue('record','ffffffff');frames(4);cmd('apply');cmd('restore');cmd('misc');expect('ready');assert(rec==0 and applied==0 and cleared==0);return
 elseif scenario=='fresh_only' then
  issue('misc');frames(4);config.action='record';frames(8);assert(rec==0);return
 elseif scenario=='cross' then
  capture();world=false;frames(8);expect('waiting_world')
  cmd('apply');expect('waiting_world');assert(cache and not visible and cleared==0)
  world=true;frames(8);expect('captured');assert(cache and applied==0)
  cmd('apply');frames(3);expect('active');cmd('restore');expect('ready');quiet();return
 elseif scenario=='waiting_restore' then
  capture();world=false;frames(8);expect('waiting_world');issue('restore');frames(2);expect('ready');clean()
  frames(5);expect('waiting_world');world=true;frames(6);expect('ready');quiet();return
 elseif scenario=='wrong_session' then
  capture();issue('apply',nil,'1533');frames(10);expect('captured');assert(applied==0)
  cmd('restore');expect('ready');quiet();return
 elseif scenario=='captured_restore' then
  capture();cmd('record');expect('captured');assert(rec==1);cmd('restore');expect('ready');quiet();return
 elseif scenario=='ready_wait' then
  world=false;frames(6);expect('waiting_world');cmd('record');world=true;frames(6);expect('ready')
  assert(rec==0 and applied==0);return
 elseif scenario=='key_while_record' then
  key=true;capture();assert(cleared==0);cmd('restore');quiet();return
 elseif scenario=='record_restore' or scenario=='record_scene' then
  cmd('record');frames(1);assert(cache)
  if scenario=='record_scene' then world=false;frames(1);expect('waiting_world')
  else issue('restore');frames(1);expect('ready') end
  quiet();return
 elseif scenario=='late_record_restore' or scenario=='record_error' or scenario=='record_nil' or scenario=='timeout_record' then
  cmd('record');frames(49,1);expect(scenario=='late_record_restore' and 'ready' or 'blocked');quiet()
  if scenario=='record_error' then
   cmd('record');frames(3);expect('blocked');assert(rec==2 and cleared==2);cmd('restore');expect('ready')
  end
  return
 elseif scenario=='apply_scene' or scenario=='apply_restore' or scenario=='f8_apply' then
  applying()
  if scenario=='apply_scene' then world=false
  elseif scenario=='f8_apply' then key=true
  else issue('restore') end
  frames(1);expect(scenario=='apply_scene' and 'waiting_world' or 'ready');quiet();return
 elseif scenario=='apply_error' or scenario=='apply_nil' or scenario=='late_apply_restore' or scenario=='timeout_apply' then
  applying();frames(49,1);expect(scenario=='late_apply_restore' and 'ready' or 'blocked');quiet();return
 elseif scenario=='apply_and_clear_error' then
  applying();frames(6);expect('restore_failed');assert(visible and cleared==1)
  issue('restore');frames(1);expect('ready');quiet();return
 elseif scenario=='f8_held' then
  key=true;active();frames(10);assert(visible and cleared==0);key=false;frames(1);key=true;frames(1);expect('ready');quiet();return
 elseif scenario=='pending_scanning' then
  applying();local before=token;issue('restore');frames(1);expect('scanning')
  assert(token==before and msg:find('等待原皮网格',1,true));frames(3);expect('ready');quiet()
  assert(cleared==2 and applied==1 and checks==0);return
 elseif scenario=='stop_apply' then
  applying();enabled=false;frames(1,.6);expect('disabled');clean();return
 end
 if warmCase=='held' then key=true end
 active()
 if scenario=='cadence' then
  local steadyToken=token
  for _,hz in ipairs({30,60,144}) do
   local r,k,c=reads,key_calls,checks
   frames(hz*2,1/hz);expect('active')
   assert(checks-c==hz*2 and key_calls-k==hz*2)
   assert(reads-r>=10 and reads-r<=17,'manager polls '..(reads-r))
   assert(token==steadyToken and reports==2)
   perf[tostring(hz)..'Hz']=string.format('%d checks, %d keys, %d config reads in 2s',checks-c,key_calls-k,reads-r)
  end
  issue('restore');frames(20,1/144);expect('ready');quiet();return
 elseif scenario=='fast_key' then
  frames(1,1/144);local r=reads;key=true;frames(1,1/144);expect('ready')
  assert(reads==r and cleared==1);quiet();return
 elseif transfer then
  -- Same actor returns to a stable world, then may be rebuilt mid-apply.
  canReturn=false
  frames(1);expect('waiting_world');assert(cleared==1);clean()
  assert(traces[1]=='续穿 挂起 重试 0')
  allowReturn,canReturn=true,true
  frames(1,.04);expect('waiting_world');assert(probes==1 and applied==1)
  frames(1,.04);expect('scanning');assert(probes==2 and applied==1)
  if scenario=='resume_tp_world_at_start' then
   canReturn='different';frames(1);expect('ready');quiet();assert(applied==1);return
  end
  frames(1);assert(applied==2 and probes==3)
  if scenario=='resume_tp_loading' then
   world=false;frames(1);expect('waiting_world');clean()
   frames(14);assert(applied==2);world=true
  elseif scenario=='resume_tp_session_inflight' then
   config.session='2001';frames(1);expect('ready');quiet();return
  else frames(1) end
  if scenario=='resume_tp_different_commit' or scenario=='resume_tp_stop_on_failure' then
   expect('ready');quiet();assert(applied==2);return
  elseif scenario=='resume_tp_unauthorized' or scenario=='resume_tp_invalid_mesh' or scenario=='resume_tp_foreign' then
   expect('blocked');frames(140);quiet();assert(applied==2);return
  elseif scenario=='resume_tp_wait_hard' then
   expect('restore_failed');frames(80);assert(applied==2 and cleared==2 and visible);return
  elseif scenario:match('^resume_tp_wait_') then
   expect('scanning');assert(cleared==2 and visible and owned~=nil)
   local polls=probes
   if scenario=='resume_tp_wait_key' then key=true
   elseif scenario=='resume_tp_wait_restore' then issue('restore')
   elseif scenario=='resume_tp_wait_stop' then enabled=false end
   frames(3,.01);assert(cleared==2 and applied==2 and probes==polls and visible)
   frames(1,.01);assert(cleared==3 and visible)
   frames(3,.01);assert(cleared==3 and applied==2 and probes==polls and visible)
   frames(1,.01);clean();assert(cleared==4 and probes==polls)
   if scenario=='resume_tp_wait_stop' then frames(12);expect('disabled');assert(applied==2);return end
   if scenario=='resume_tp_wait_key' or scenario=='resume_tp_wait_restore' then
    expect('ready');quiet();assert(applied==2);return
   end
   expect('waiting_world')
   if scenario=='resume_tp_wait_world' then
    canReturn='different';frames(2);expect('ready');quiet();assert(applied==2);return
   end
  elseif scenario=='resume_tp_cap' or scenario=='resume_tp_flash' then
   frames(200);expect('blocked');quiet()
   assert(applied==4 and cleared==4,'budget exceeded')
   assert(traces[#traces]=='续穿 中止 重试 2');return
  elseif scenario=='resume_tp_stable' then
   expect('active')
   for _=1,4 do
    frames(110);allowReturn=false;frames(1);expect('waiting_world');clean()
    allowReturn=true;frames(10);expect('active')
   end
   assert(applied==6);key=true;frames(1);expect('ready');quiet();return
  end
  expect('waiting_world');clean()
  frames(scenario=='resume_tp_twice' and 20 or 10);expect('active')
  local attempts=scenario=='resume_tp_twice' and 2 or 1
  assert(applied==2+attempts and visible and traces[#traces]=='续穿 成功 重试 '..attempts)
  key=true;frames(1);expect('ready');quiet();return
 elseif warmCase then
  local function cached()
   expect('waiting_world')
   assert(owned and owned.handle==handle and cache and not visible and released==0)
  end
  local function disposed(trace,count)
   expect(warmCase=='stop' and 'disabled' or 'ready')
   quiet()
   assert(keepTrace==trace and released==1 and reused==count and rec==1 and applied==1+count,keepTrace)
  end
  canReturn=false
  frames(1,.01);assert(cleared==1 and keepTrace=='K')
  if warmCase:match('^pending_') then
   expect('scanning');assert(cache and visible and probes==0 and kept==0)
   frames(1,.04);expect('scanning');assert(keepTrace=='KK' and cache and visible)
   if warmCase=='pending_cancel' then key=true
   elseif warmCase=='pending_restore' then issue('restore') end
   frames(1,.04);assert(probes==0)
   if warmCase~='pending_ok' then disposed('KKD',0);assert(kept==0);return end
  end
  cached();assert(kept==1 and suspensions==1)
  local owner=owned
  frames(6,.04);cached();assert(owner==owned and applied==1 and probes==6)
  if warmCase=='held' then key=false;frames(1,.01);cached() end
  if warmCase=='f8' or warmCase=='held' then key=true;frames(1,.01)
  elseif warmCase=='restore' then issue('restore');frames(1,.04)
  elseif warmCase=='world' then canReturn='different';frames(1,.04)
  elseif warmCase=='session' then config.session='9999';frames(1,.04)
  elseif warmCase=='stop' then enabled=false;frames(1,.6)
  elseif warmCase=='release_pending' then
   issue('restore');frames(1,.04);expect('scanning');assert(keepTrace=='KD' and owned==owner)
   frames(29,.01);assert(cleared==2 and probes==6)
   frames(1,.01);assert(keepTrace=='KDD' and owned==owner and cache)
   frames(30,.01);disposed('KDDD',0);return
  elseif warmCase=='hard' then
   issue('restore');frames(1,.04);expect('restore_failed')
   assert(owned==owner and cache and not visible and keepTrace=='KD')
   key=true;frames(1,.01);disposed('KDD',0);return
  else
   allowReturn,canReturn=true,true
   frames(2,.04);expect('scanning');assert(owned==owner and reused==0 and not visible)
   if warmCase=='preflight_cancel' then issue('restore');frames(1,.01);disposed('KD',0);return end
   frames(1,.01);assert(reused==1 and visible and owned==owner)
   if warmCase=='apply_cancel' then key=true;frames(1,.01);disposed('KD',1);return end
   frames(1,.01)
   if warmCase=='retry' then
    cached();assert(kept==2 and owned==owner and keepTrace=='KK')
    frames(2,.04);frames(2,.01);expect('active');assert(visible and reused==2)
    key=true;frames(1,.01);disposed('KKD',2);return
   end
   expect('active');assert(visible and kept==1 and owned==owner and reused==1)
   key=true;frames(1,.01);disposed(warmCase=='pending_ok' and 'KKKD' or 'KD',1);return
  end
  disposed('KD',0);return
 elseif resumeCase then
  if scenario=='resume_screen' then world=false end
  canReturn=false
  frames(1);assert(suspensions==1 and applied==1)
  if asyncCase then
   expect('scanning');assert(cleared==1)
   if scenario=='resume_pending_timeout' or scenario=='resume_pending_backoff' or scenario=='resume_pending_slow' then
    local stamp=token
    if scenario=='resume_pending_slow' then
     frames(1,6.1);expect('restore_failed');assert(cleared==1 and visible and probes==0)
     releaseCleanup=true;issue('restore');frames(1);expect('ready');quiet();return
    end
    for i=1,3 do
     frames(3,.01);expect('scanning');assert(cleared==i and visible and probes==0)
     frames(1,.01);expect('scanning');assert(cleared==i+1 and visible and token==stamp)
    end
    for i=1,19 do
     frames(29,.01);expect('scanning');assert(cleared==3+i and probes==0 and applied==1)
     if scenario=='resume_pending_backoff' and i==1 then
      releaseCleanup=true;frames(1,.01);expect('waiting_world');clean();assert(cleared==5 and probes==0)
      allowReturn,canReturn=true,true;frames(2,.04);expect('scanning')
      frames(2,.01);expect('active');assert(applied==2);key=true;frames(1);quiet();return
     end
     frames(1,.01);expect('scanning');assert(cleared==4+i and visible and token==stamp)
    end
    frames(17,.01);expect('scanning');assert(cleared==23 and probes==0)
    frames(1,.01);expect('restore_failed');assert(cleared==23 and visible and msg:find('超时',1,true))
    frames(120);assert(cleared==23 and applied==1 and probes==0)
    releaseCleanup=true;key=true;frames(1);expect('ready');assert(cleared==24);quiet();return
   elseif scenario=='resume_pending_cancel' then key=true
   elseif scenario=='resume_pending_restore' then issue('restore')
   elseif scenario=='resume_pending_stop' then enabled=false;frames(14);expect('disabled');clean();assert(applied==1);return end
   frames(3,.01);assert(cleared==1 and visible)
   frames(1,.01);assert(cleared==2 and visible)
   frames(3,.01);assert(cleared==2 and visible and probes==0)
   frames(1,.01);assert(cleared==3 and probes==0)
   if scenario=='resume_pending_cancel' or scenario=='resume_pending_restore' then
    expect('ready');allowReturn=true;canReturn=true;quiet();assert(applied==1);return
   end
  end
  expect('waiting_world');clean();frames(14);expect('waiting_world');assert(applied==1)
  if not world then assert(probes==0);world=true end
  if scenario:match('^resume_fast_') then
   local start=probes
   canReturn,allowReturn=true,true
   local hz=tonumber(scenario:match('^resume_fast_(%d+)$'))
   if hz then
    local stride=math.ceil(.04*hz)
    for i=1,2 do
     frames(stride-1,1/hz);expect('waiting_world');assert(probes==start+i-1 and applied==1)
     frames(1,1/hz);expect(i==1 and 'waiting_world' or 'scanning')
     assert(probes==start+i and applied==1)
    end
    frames(1,1/hz);assert(applied==2 and probes==start+3 and visible)
    frames(1,1/hz);expect('active');assert(fast==1)
    perf.probeSeconds=2*stride/hz
    perf.syntheticActiveSeconds=(2*stride+2)/hz
   else
    frames(1,.04);expect('waiting_world');assert(probes==start+1)
    if scenario=='resume_fast_swap' then
     for i=1,8 do
      identity=i%2==1 and 'model-B' or 'model-A'
      frames(1,.04);expect('waiting_world');assert(applied==1 and probes==start+1+i)
     end
    elseif scenario=='resume_fast_unready' then
     world=false;frames(2,.04);assert(probes==start+1)
     world=true;frames(1,.04);expect('waiting_world');assert(probes==start+2 and applied==1)
    elseif scenario=='resume_fast_no_id' then
     for i=1,4 do
      identity=({[1]='',[2]=1,[3]=true})[i]
      frames(2,.04);expect('waiting_world');assert(applied==1)
      identity='model-A';frames(1,.04);expect('waiting_world');assert(applied==1)
     end
    elseif scenario=='resume_fast_f8' then
     key=true;frames(1,.001);expect('ready');quiet();assert(applied==1 and probes==start+1);return
    elseif scenario=='resume_fast_restore' then
     issue('restore');frames(1,.04);expect('ready');quiet();assert(applied==1 and probes==start+1);return
    end
    frames(1,.04);expect('scanning');assert(applied==1)
    local scheduled=probes
    if scenario=='resume_fast_preflight' or scenario=='resume_fast_lost_id' or scenario=='resume_fast_hidden' then
     if scenario=='resume_fast_preflight' then identity='model-B'
     elseif scenario=='resume_fast_lost_id' then identity=nil
     else canReturn=false end
     frames(1,.01);expect('waiting_world');clean()
     assert(applied==1 and probes==scheduled+1 and fast==0)
     identity,canReturn='model-B',true
     frames(1,.04);expect('waiting_world');assert(applied==1)
     frames(1,.04);expect('scanning');assert(applied==1)
     scheduled=probes
    elseif scenario=='resume_fast_session' then
     config.session='2345';frames(1,.01);expect('ready');quiet();assert(applied==1);return
    end
    frames(1,.01);assert(applied==2 and probes==scheduled+1 and visible)
    frames(1,.01);expect('active');assert(fast==1)
   end
   key=true;frames(1,.01);expect('ready');quiet()
   assert(applied==2 and rec==1 and suspensions==1 and fast==1);return
  end
  if scenario=='resume_cancel' then key=true;frames(1);expect('ready');quiet();return end
  if scenario=='resume_restore' then cmd('restore');expect('ready');quiet();return end
  if scenario=='resume_stop' then
   enabled=false;frames(1,.6);expect('disabled');allowReturn=true;canReturn=true;quiet();return
  end
  if scenario=='resume_world' or scenario=='resume_session' then
   if scenario=='resume_world' then canReturn='different' else config.session='9999' end
   frames(2);expect('ready');quiet();return
  end
  canReturn=true;allowReturn=true
  -- A transient match on the same actor must not start a second preview.
  local start=probes
  frames(3,.01);expect('waiting_world');assert(probes==start)
  frames(1,.01);expect('waiting_world');assert(probes==start+1 and applied==1)
  canReturn=false;frames(1,.04);expect('waiting_world')
  canReturn=true;frames(1,.04);expect('waiting_world');assert(probes==start+3)
  frames(1,.04);expect('scanning');assert(applied==1 and probes==start+4)
  if scenario=='resume_cancel_apply' then
   key=true;frames(1);expect('ready');quiet();assert(applied==1);return
  end
  frames(2);assert(applied==2)
  if scenario=='resume_interrupted' then expect('blocked');quiet();return end
  expect('active');frames(80,1/60);assert(applied==2 and visible and rec==1)
  key=true;frames(1,1/60);expect('ready');key=false;quiet();assert(applied==2 and suspensions==1)
  return
 end
 if scenario:match('^pending_') then
  if scenario=='pending_stop' then
   enabled=false;frames(1,.6);expect('stop_failed');assert(cleared==1 and visible)
   frames(2);assert(cleared==1 and visible);frames(1);assert(cleared==2 and visible)
   frames(3);assert(cleared==3);clean();frames(6);expect('disabled');assert(cleared==3);return
  end
  if scenario=='pending_scene' then world=false
  elseif scenario=='pending_key' then key=true
  elseif scenario~='pending_switch' then issue('restore') end
  frames(1);expect('scanning');assert(cleared==1 and visible and msg:find('等待原皮网格',1,true))
  local ticket=token
  if scenario=='pending_slow' then
   frames(1,6.1);expect('restore_failed');assert(cleared==1 and visible);return
  end
  frames(2);expect('scanning');assert(cleared==1 and token==ticket and visible)
  if scenario=='pending_repeat' then
   for i=1,7 do
    key=not key;issue('restore');frames(1);expect('scanning')
    assert(cleared==1+math.floor((2+i)/3) and token==ticket and visible)
   end
   frames(3);expect('ready');quiet();assert(cleared==5 and applied==1)
  elseif scenario=='pending_limit' or scenario=='pending_timeout' then
   frames(57);expect('scanning');assert(cleared==20)
   frames(1);assert(cleared==21)
   if scenario=='pending_timeout' then
    expect('restore_failed');assert(msg:find('超时',1,true));frames(12);assert(cleared==21 and visible)
    issue('restore');frames(1);assert(cleared==22)
   end
   expect('ready');quiet()
  elseif scenario=='pending_hard' or scenario=='pending_throw' then
   frames(1);expect('restore_failed');frames(8);assert(cleared==2 and visible)
   issue('restore');frames(1);expect('ready');quiet();assert(cleared==3)
  else
   frames(1);assert(cleared==2)
   if scenario=='pending_switch' then expect('blocked');assert(msg:find('当前角色改变',1,true))
   elseif scenario=='pending_scene' then expect('waiting_world');assert(msg:find('场景已改变',1,true))
   else expect('ready');assert(msg:find('已退出预览',1,true)) end
   quiet();assert(cleared==2)
  end
  return
 end
 if scenario=='switch' or scenario=='check_error' or scenario=='check_nil' then
  frames(1);expect('blocked');quiet();assert(checks==1);return
 elseif scenario=='scene' or scenario=='world_error' then
  if scenario=='scene' then world=false else world_error=true end
  frames(1);expect('waiting_world');quiet();world=true;world_error=false;frames(6);expect('ready');assert(applied==1);return
 elseif scenario=='stop' or scenario=='stop_pending' then
  enabled=false;frames(1,.6)
  if scenario=='stop_pending' then expect('stop_failed');assert(visible);frames(1,.6);assert(cleared==2) end
  expect('disabled');clean();return
 elseif scenario=='clear_false' or scenario=='clear_throw' then
  issue('restore');frames(1);expect('restore_failed');assert(visible and cleared==1)
  cmd('apply');cmd('record');assert(cleared==1 and applied==1 and rec==1)
  if scenario=='clear_throw' then key=true else issue('restore') end
  frames(1);expect('ready');quiet();return
 elseif scenario=='f8' then key=true;frames(1);expect('ready');quiet();assert(cleared==1 and key_calls>0);return
 elseif scenario=='normal' then
  frames(16);assert(checks==16 and visible and applied==1);cmd('record');cmd('apply');expect('active')
  assert(rec==1 and applied==1);cmd('restore');expect('ready');quiet();return
 end
 error('unknown scenario')
end
run()
assert(not protocolError,protocolError)
assert(p~='failed')
local result={record=rec,apply=applied,clear=cleared,check=checks,phase=p}
if lodCase then
 result.lodRuns=lodRuns;result.backgroundHandovers=background;result.pauses=pauses
end
if coverCase then
 assert(not coverOwner and not coverData and covers==handed+rolled,'unbalanced cover')
 result.covers=covers;result.handovers=handed;result.rollbacks=rolled;result.uncoverCalls=uncovered
end
if warmCase then result.owners=kept;result.reused=reused;result.disposed=released;result.keepTrace=keepTrace end
if resumeCase then result.suspensions=suspensions;result.probes=probes;result.fast=fast end
if transfer then
 for _,line in ipairs(traces) do assert(line:match('^续穿 [^ ]+ 重试 [012]$'),line) end
 result.lastStage=traces[#traces]
end
for k,v in pairs(perf)do result[k]=v end
return result
"""
cases="""normal invalid fresh_only cross waiting_restore wrong_session captured_restore ready_wait key_while_record
record_restore record_scene late_record_restore record_error record_nil timeout_record apply_scene apply_restore f8_apply
apply_error apply_nil late_apply_restore timeout_apply apply_and_clear_error f8_held stop_apply switch check_error check_nil
scene world_error stop stop_pending clear_false clear_throw f8
pending_ready pending_switch pending_scene pending_key pending_scanning pending_repeat pending_limit pending_timeout
pending_hard pending_throw pending_slow pending_stop
disabled_idle cadence fast_key resume_switch resume_screen resume_cancel resume_restore resume_stop
resume_world resume_session resume_cancel_apply resume_interrupted resume_pending_ok resume_pending_cancel
resume_pending_restore resume_pending_stop resume_pending_timeout resume_pending_slow resume_pending_backoff
resume_fast_30 resume_fast_60 resume_fast_144 resume_fast_swap resume_fast_no_id resume_fast_unready
resume_fast_preflight resume_fast_lost_id resume_fast_hidden resume_fast_session resume_fast_f8 resume_fast_restore
resume_warm_same resume_warm_new resume_warm_retry resume_warm_pending_ok resume_warm_pending_cancel
resume_warm_pending_restore resume_warm_f8 resume_warm_held resume_warm_restore resume_warm_world
resume_warm_session resume_warm_stop resume_warm_release_pending resume_warm_hard resume_warm_preflight_cancel resume_warm_apply_cancel
resume_cover_manual_fail resume_cover_manual_throw resume_cover_manual_cancel resume_cover_manual_timeout
resume_cover_same resume_cover_cold resume_cover_partial resume_cover_throw resume_cover_f8 resume_cover_restore
resume_cover_stop resume_cover_session resume_cover_different resume_cover_world resume_cover_lost resume_cover_missing
resume_cover_swap resume_cover_pending resume_cover_lag resume_cover_preflight_swap resume_cover_preflight_f8
resume_cover_apply_throw resume_cover_apply_timeout resume_cover_frames
resume_cover_uncover_swap resume_cover_uncover_lost resume_cover_uncover_fail resume_cover_uncover_throw
resume_cover_lod_chain resume_cover_lod_preflight_swap resume_cover_lod_hz30 resume_cover_lod_hz60 resume_cover_lod_hz144
resume_cover_lod_same resume_cover_lod_large_first resume_cover_lod_large_after
resume_cover_lod_swap_first resume_cover_lod_swap_after resume_cover_lod_lost
resume_cover_lod_f8 resume_cover_lod_restore resume_cover_lod_stop
resume_cover_lod_world resume_cover_lod_session resume_cover_lod_retry
resume_cover_lod_cap resume_cover_lod_uncover_fail resume_cover_lod_verify_staged
resume_cover_lod_verify_rig resume_cover_lod_verify_source resume_cover_lod_verify_optional
resume_cover_lod_verify_short resume_cover_lod_verify_wrongstage resume_cover_lod_verify_f8
resume_cover_lod_verify_session resume_cover_lod_verify_timeout resume_cover_lod_verify_pause_fail
resume_cover_lod_verify_pause_throw resume_cover_lod_verify_uncover_fail
resume_cover_lod_recovery_verify resume_cover_lod_recovery_source resume_cover_lod_recovery_hide
resume_cover_lod_recovery_wrong_step resume_cover_lod_recovery_wrong_reason resume_cover_lod_recovery_wrong_world
resume_cover_lod_recovery_wrong_user resume_cover_lod_recovery_blocked resume_cover_lod_recovery_implicit
resume_cover_lod_recovery_no_baseline resume_cover_lod_recovery_no_identity resume_cover_lod_recovery_stale
resume_cover_lod_recovery_same resume_cover_lod_recovery_reduced resume_cover_lod_recovery_not_visible
resume_cover_lod_recovery_missing_visible resume_cover_lod_recovery_missing_slots resume_cover_lod_recovery_low_full
resume_cover_lod_recovery_swap resume_cover_lod_recovery_back resume_cover_lod_recovery_flicker
resume_cover_lod_recovery_unstable resume_cover_lod_recovery_hitch resume_cover_lod_recovery_pending_cancel
resume_cover_lod_recovery_pending_success resume_cover_lod_recovery_f8 resume_cover_lod_recovery_restore
resume_cover_lod_recovery_stop resume_cover_lod_recovery_left resume_cover_lod_recovery_different
resume_cover_lod_recovery_gone resume_cover_lod_recovery_session resume_cover_lod_recovery_preflight_swap
resume_cover_lod_recovery_preflight_mask resume_cover_lod_recovery_preflight_light resume_cover_lod_recovery_preflight_restore
resume_cover_lod_recovery_inflight_swap resume_cover_lod_recovery_inflight_left resume_cover_lod_recovery_inflight_session
resume_cover_lod_recovery_inflight_f8 resume_cover_lod_recovery_second_failure resume_cover_lod_recovery_slow_timeout
resume_cover_lod_recovery_flash resume_cover_lod_recovery_flash_after
resume_tp_rebuilt resume_tp_lost resume_tp_actor resume_tp_foreign resume_tp_twice resume_tp_loading
resume_tp_cap resume_tp_flash resume_tp_stable resume_tp_unauthorized resume_tp_invalid_mesh
resume_tp_world_at_start resume_tp_session_inflight resume_tp_different_commit resume_tp_stop_on_failure
resume_tp_wait_hard resume_tp_wait_clean resume_tp_wait_key resume_tp_wait_restore resume_tp_wait_stop resume_tp_wait_world""".split()
results={}
for case in cases:
    vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=24*1024*1024)
    try:
        results[case]=dict(vm.execute(suite,main.decode('utf8'),boot.decode('utf8'),case))
    except Exception:
        print('FAILED',case)
        raise
    print('PASS',case)
report={'id':'atelier.metsa.retarget','version':'12.2.0','scope':'Offline AzurLua 0.2.14 bootstrap + main.lua with simulated look module. No game or host files accessed.',
        'sha256_main':hashlib.sha256(main).hexdigest(),'passed':len(results),'results':results}
report_path('Lifecycle.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf8')
print(f"{len(results)} synthetic lifecycle scenarios passed.")
