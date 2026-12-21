-- SPDX-License-Identifier: AGPL-3.0-only
-- 2026-12-21. Metsa contact lab. Separate ID, staged fitting and safe restore.
local L=require('look')
local mod={manages_status=true}
local S, phase, nonce, revision, retained, risk, held
local task, mode, age, elapsed, pending

local resume,ticket,stable,candidate
local automatic,armed,paused,temporary,quickHeld
local AUTO_WAIT='自动跟随已开启，等待米砂出场。按 F8 暂停。'
local AUTO_OFF='自动跟随已暂停，重新启用模组或下次启动游戏时恢复。'
local function activeSession(ctx)
 if L.activeSession then return L.activeSession(ctx) end
 return ctx.setting('session','')
end
local function disarm()
 if automatic then paused=not temporary end
 automatic,armed,temporary=nil,false,false
 if L.disarm then L.disarm() end
end
local PROBE=.04
local COVER_LIMIT=1.5
local light,settled=false,0
local LIGHT_WAIT=2.4
-- Keep the original world/session ticket through every automatic attempt.
-- A brief active flash must not reset the budget for a hidden character.
local runs,steady=0,0
local LIMIT=3
local RECOVERY_WAIT,RECOVERY_STABLE=12,.8
local REBUILD={
 ['验证跟随']='验证跟随 · 验证期间原皮部件发生变化，重新匹配。',
 ['临时隐藏原皮']='临时隐藏原皮 · 原皮网格发生变化。',
 ['读取动作源']='读取动作源 · 检查中外观资源发生变化。'
}
local function trace(ctx,stage)
 pcall(ctx.log,'续穿 '..stage..' 重试 '..math.max(0,runs-1))
end
local INTERVAL=.125
local poll,activeNote,expired
local function report(ctx,p,note)
 if phase==p and p=='active' and note==activeNote then return end
 activeNote=p=='active' and note or nil
 if phase~=p then
  if p=='active' then poll=INTERVAL end
  local prev=nonce
  repeat nonce=string.format('%08x',math.random(0,0x7fffffff)) until nonce~=prev
  phase=p
 end
 ctx.report(p,'['..nonce..'] '..note)
end
local function detail(x,otherwise)
 if type(x)=='string' and #x>0 and #x<=320 and not x:find('[%c]') and not x:find('%.lua:') then return x end
 return otherwise
end
-- Do not resume a cancelled coroutine. Keep the exact ownership table until
-- cleanup is acknowledged, including when a partially completed apply failed.
local function timeout(ctx)
 disarm()
 if resume then trace(ctx,'清理超时') end
 expired=true
 resume,ticket=nil,nil
 pending=nil
 report(ctx,'restore_failed','等待原皮网格超时，请保持模组启用并重试还原。')
end
local function finish(ctx,p,note)
 task,mode,retained=nil,nil,nil
 local keep=resume~=nil and p=='waiting_world'
 local closed=true
 if not keep and L.closePages then
  local good,v=pcall(L.closePages,ctx)
  closed=good and v==true
 end
 local ok,done,msg,state=pcall(L.clear,ctx,S,keep)
 if not closed and ok and done then done,msg,state=false,'正在恢复界面原皮。','pending' end
 if ok and done==true then
  -- Transfer ownership only after the previous original has been restored.
  -- All cancellation paths and on_stop clear the same table without keep.
  local nextState=keep and type(msg)=='table' and msg or {}
  S,risk,held,pending=nextState,next(nextState)~=nil,keep and held or false,nil
  if p then report(ctx,p,note) end
  return true
 end
 if ok and done==false and state=='pending' then
  if not pending then
   pending={phase=p or 'ready',note=note or '已退出预览并清除本次记录。',age=0,wait=0,quick=resume and 3 or 0,fromStop=p==nil}
   report(ctx,'scanning','正在等待原皮网格恢复，请稍候。')
  elseif pending.age>=6-1e-8 then timeout(ctx) end
  return false
 end
 disarm()
 if resume then trace(ctx,'清理失败') end
 pending,resume,ticket=nil,nil,nil
 report(ctx,'restore_failed','还原未完成，请重试还原。'..detail(ok and msg or done,'请保持模组启用。'))
 return false
end
local function fail(ctx,reason)
 disarm()
 if resume then trace(ctx,'中止') end
 resume,ticket=nil,nil
 finish(ctx,'blocked',detail(reason,'本次预览中止，已清理临时记录。'))
end
local function restore(ctx)
 disarm()
 if resume then trace(ctx,'取消') end
 expired=false
 resume,ticket=nil,nil
 finish(ctx,'ready',paused and AUTO_OFF or '已退出预览并清除本次记录。')
end

local function command(ctx)
 local id=ctx.setting('revision','')
 if id==revision then return end
 local token=ctx.setting('nonce','')
 local session=ctx.setting('session','')
 local a=ctx.setting('action','')
 if ctx.setting('revision','')~=id then return end
 revision=id
 if type(id)~='string' or #id~=32 or not id:match('^[0-9a-f]+$') or token~=nonce
    or type(session)~='string' or not session:match('^[1-9]%d*$') then return end
 if a=='restore' and phase~='ready' then return a end
 if a=='resume_auto' and (phase=='ready' or phase=='blocked') and L.saved and L.saved(ctx) then return a end
 if a=='record' and (phase=='ready' or phase=='blocked') and not (L.saved and L.saved(ctx)) then return a,session end
 if a=='apply' and phase=='captured' and retained==session then return a,session end
end

-- Only the verifier's explicit mesh rebuild can spend a single, separate
-- recovery. A ticket is scoped to the current world and manager session.
local function recoverable(reason)
 return mode=='resume' and runs==LIMIT and resume and not resume.recovery and
  type(reason)=='string' and reason==REBUILD[S.step] and S.retryable==true and
  S.seen==resume.session and S.world==resume.world and
  type(resume.sourceSlots)=='number' and resume.sourceSlots>0 and
  type(S.identity)=='string' and S.identity~=''
end
local function queueResume(ctx,reason)
 stable,steady,elapsed,candidate=0,0,0,nil
 light,settled=false,0
 if runs>=LIMIT then
  if recoverable(reason) then
   if activeSession(ctx)~=resume.session or not ctx.world_ready() then return restore(ctx) end
   -- Keep the normal budget exhausted. Clear the old original before
   -- observing the new one; no subsequent pass may hide it for a probe.
   resume.recovery={failed=S.identity,wait=0}
   resume.background=true
   trace(ctx,'延迟等待')
   return finish(ctx,'waiting_world','原皮网格正在重建，最多等 12 秒。原皮稳定后在后台续穿一次，按 F8 取消。')
  end
  return fail(ctx,'多次等待后外观仍未稳定，已停止续穿。请在米砂出场后重新操作。')
 end
 trace(ctx,runs==0 and '挂起' or '待重试')
 -- Only a successful clear can enter waiting_world. Pending cleanup keeps
 -- this ticket cancellable but cannot reach another application.
 finish(ctx,'waiting_world','等待米砂回到同一大世界。按 F8 取消并释放。')
end
local function suspend(ctx)
 -- Catch a manager stop issued between the last throttled poll and this tick.
 if command(ctx)=='restore' then return restore(ctx) end
 S.suspended=true
 resume,ticket=ticket,nil
 return queueResume(ctx)
end
local function transient(msg)
 if type(msg)~='string' or type(S.step)~='string' then return false end
 -- Only explicit rebuild signals and known transient visibility failures.
 -- Never infer retryability from a generic error, timeout or resource stage.
 if S.retryable==false then return false end
 if msg==S.step..' · 操控角色或场景发生变化，已停止。' then return S.retryable==true end
 if S.step=='核实已购睡衣的本地引用' then return false end
 if S.retryable==true then return true end
 if S.step=='验证跟随' then
  return msg:match('^验证跟随 · 独立外观未稳定显示，可见峰值 %d+/10，已保留原皮。$')~=nil
 end
 if S.step=='核对原皮' or S.step=='临时隐藏原皮' then
  return msg==S.step..' · 请让原皮米砂出现在镜头里。' or
         msg==S.step..' · 原皮网格发生变化。'
 end
 return false
end
local function arm(ctx,fromRoom)
 temporary=fromRoom==true
 if temporary then
  automatic=L.armWorn(ctx)
 else
  automatic=L.arm and L.arm(ctx) or nil
 end
 armed=automatic~=nil
 if armed then
  paused=false
  runs,steady,settled,stable,candidate,light,elapsed=0,0,0,0,nil,false,0
  if temporary then
   report(ctx,'waiting_world','已确认 10 个睡衣部件。回到大世界让米砂出场，F8 还原。')
   pcall(ctx.log,'F7 已确认当前宿舍睡衣，仅本次跟随。')
  else
   report(ctx,'waiting_world',AUTO_WAIT)
   pcall(ctx.log,'自动跟随已待命，仅使用本机已保存的胧夜弥纱选择。')
  end
 end
 return armed
end
local function step(ctx,dt)
 -- Coalesce repeated restore commands and hotkeys into the existing wait.
 -- Keep polling the original owner even when the controlled character changed.
 if pending then
  local _,action=pcall(command,ctx)
  local cancel=action=='restore'
  if risk or resume or armed then
   local ok,key=pcall(ctx.key_down,0x77)
   if ok then cancel=cancel or (key and not held);held=key end
  end
  local q=pending
  if cancel and (resume or armed) then
   disarm()
   trace(ctx,'取消')
   resume,ticket=nil,nil
   q.phase='ready';q.note=paused and AUTO_OFF or '已取消续穿并还原。'
  end
  -- The loader may call on_tick immediately after a rejected on_stop.
  if q.fromStop then q.fromStop=false;return end
  q.age,q.wait=q.age+dt,q.wait+dt
  if q.age>6+1e-8 then return timeout(ctx) end
  local interval=q.quick>0 and PROBE or .3
  if q.wait>=interval-1e-8 then
   if q.quick>0 then q.quick=q.quick-1 end
   q.wait=0
   return finish(ctx,q.phase,q.note)
  end
  if q.age>=6-1e-8 then timeout(ctx) end
  return
 end
 -- F8 is edge-triggered only while applying or while a preview may exist.
 if risk or resume or armed then
  local pressed=ctx.key_down(0x77)
  if pressed and not held then held=true;return restore(ctx) end
  held=pressed
 end
 if S.cover and phase~='restore_failed' then
  S.cover.age=(S.cover.age or 0)+math.max(0,dt or 0)
  S.cover.frames=(S.cover.frames or 0)+1
  if S.cover.age>=COVER_LIMIT-1e-8 or S.cover.frames>720 then
   -- The invisibility deadline is independent of the resume deadline.
   -- A mesh transition or an already built display can finish behind the
   -- original. Failed/empty local assets still follow immediate rollback.
   local staged=S.views and #S.views==10 and S.handle
   local probing=resume and mode=='resume' and S.step=='验证跟随' and staged
   local awaiting=resume and phase=='waiting_world' and light
   local slowRig=(S.step=='核对独立骨架' or S.step=='衣料测试') and staged
   local source=resume and mode=='resume' and S.step=='读取动作源' and S.handle
   if probing and L.pauseProbe and not L.pauseProbe(ctx,S) then
    return fail(ctx,'未能暂挂独立显示，已中止续穿。')
   end
   local cold=resume and resume.firstAuto and mode=='resume' and S.handle and
    (S.step=='核实已购睡衣的本地引用' or S.step=='初始化独立衣装' or S.step=='选择试穿细节级别')
   if (cold or probing or awaiting or slowRig or source) and L.uncover and L.uncover(ctx,S) then
    S.slow=true
    if resume then resume.background=true end
    pcall(ctx.log,'已恢复原皮，保留睡衣并继续核对。阶段 '..tostring(S.step))
    if resume then report(ctx,phase,'已恢复原皮，正在等待米砂模型稳定。按 F8 取消。') end
   else
    return fail(ctx,'睡衣未在 1.5 秒内就绪，已停止加载并还原原皮。')
   end
  end
  if activeSession(ctx)~=S.seen then return restore(ctx) end
 end
 -- Sample the F7 edge before the idle poll throttle. Only an idle instance
 -- may start. A simultaneous restore takes precedence over the shortcut.
 local quick=false
 if L.armWorn and not automatic and not task and not risk and
    (phase=='ready' or phase=='blocked') then
  local pressed=ctx.key_down(0x76)
  quick=pressed and not quickHeld and not ctx.key_down(0x77)
  quickHeld=pressed
 end
 if not quick and not task and phase~='active' and phase~='restore_failed' then
  elapsed=elapsed+dt
  local spacing=(resume and phase=='waiting_world') and (L.cover and 0 or PROBE) or .2
  if elapsed<spacing-1e-8 then return end
  elapsed=0
 end
 -- Poll configuration independently. Never skip a motion frame or hotkey
 -- check just because the next manager poll is not due yet.
 local action,session
 if phase=='active' then
  poll=math.min(INTERVAL,poll+dt)
  if poll>=INTERVAL-1e-8 then
   poll=0
   action,session=command(ctx)
  end
 else
  action,session=command(ctx)
 end
 if action=='restore' then return restore(ctx) end
 if phase=='restore_failed' then return end
 if quick and not action then
  if L.saved(ctx) then
   arm(ctx)
  elseif ctx.world_ready() then
   arm(ctx,true)
  end
  return
 end
 if action=='resume_auto' then
  if not arm(ctx) then return restore(ctx) end
  return
 end
 if automatic and activeSession(ctx)~=automatic then return restore(ctx) end
 if armed then
  if not ctx.world_ready() then return end
  local ok,w=pcall(L.automaticWorld,ctx,automatic)
  if not ok or not w then return end
  -- No local resources are acquired here. The page and world paths each
  -- validate their own live source and only then acquire the outfit.
  resume={session=automatic,world=w,fromMenu=true,firstAuto=true}
  armed=false
  pcall(ctx.log,'自动跟随 场景已就绪，等待米砂原皮或独立展示模型。')
 end
 -- The page preview has independent renderers and a separate owner.
 -- Never spend a rebuild attempt just because the user opened a menu.
 if L.pageTick and (ticket or resume) then
  local link=ticket or resume
  if activeSession(ctx)~=link.session then return restore(ctx) end
  local ok,show=pcall(L.pageTick,ctx,link,dt,phase=='waiting_world' and not task and not S.cover)
  if not ok then
   pcall(ctx.log,'界面跟随异常，撤销独立界面显示。')
   local closed,done=pcall(L.closePages,ctx)
   if not closed or done~=true then return fail(ctx,'界面原皮等待复核，已暂停跟随。') end
   return
  elseif show then
   if phase=='active' and ticket then
    S.suspended=true
    resume,ticket=ticket,nil
    resume.recovery,resume.background=nil,nil
    runs,steady,settled,stable,candidate,light,elapsed=0,0,0,0,nil,false,0
    return finish(ctx,'waiting_world','正在展示米砂界面装扮。返回大世界后自动续穿，按 F8 还原。')
   end
   if mode=='resume' or S.cover then
    runs,steady,settled,stable,candidate,light,elapsed=0,0,0,0,nil,false,0
    resume.recovery,resume.background=nil,nil
    return finish(ctx,'waiting_world','已切入米砂展示页。返回大世界后自动续穿，按 F8 还原。')
   end
   if resume and phase=='waiting_world' then
    stable,candidate,light,settled=0,nil,false,0
    return
   end
  end
 end
 if resume and phase=='waiting_world' then
  if activeSession(ctx)~=resume.session then return restore(ctx) end
  local recovery=resume.recovery
  if not ctx.world_ready() then
   if recovery then return restore(ctx) end
   if S.cover then return queueResume(ctx) end
   stable,candidate=0,nil;return
  end
  local match,identity,reduced,visible=L.canResume(ctx,resume,S.cover)
  if match=='different' then
   if automatic and activeSession(ctx)==automatic then
    -- Drop the previous world's objects before accepting a new world.
    resume,ticket=nil,nil
    armed=true
    runs,steady,settled,stable,candidate,light,elapsed=0,0,0,0,nil,false,0
    return finish(ctx,'waiting_world',AUTO_WAIT)
   end
   return restore(ctx)
  end
  if recovery then
   if match~=true then return restore(ctx) end
   recovery.wait=recovery.wait+math.max(0,dt or 0)
   if recovery.wait>=RECOVERY_WAIT-1e-8 then
    return fail(ctx,'原皮网格等待超时，已保留原皮并停止续穿。')
   end
   -- A streamed-out mesh may return with its old identity. Require a
   -- verified change at least once, then accept the current stable one.
   local known=type(identity)=='string' and identity~=''
   if known and identity~=recovery.failed then recovery.changed=true end
   if not known or not recovery.changed or reduced~=false or visible~=true then
    stable,candidate,settled=0,nil,0
    return
   end
  end
  if S.cover and (match~=true or identity~=candidate) then
   if not L.uncover or not L.uncover(ctx,S) then return queueResume(ctx) end
   stable,candidate=0,nil
  end
  if match~=true or type(identity)~='string' or identity=='' then stable,candidate=0,nil;return end
  if candidate~=identity or light~=(reduced==true) then
   stable,candidate,settled,light=0,identity,0,reduced==true
   if light then pcall(ctx.log,'原皮骨槽暂少，等待同世界模型稳定。') end
  end
  if L.cover and not S.cover and not resume.background then
   S.seen,risk=resume.session,true
   if not L.cover(ctx,S,resume,identity) then return fail(ctx,'当前原皮显隐状态不符，已停止续穿。') end
  end
  if stable>0 then settled=settled+math.min(recovery and .1 or .2,math.max(0,dt or 0)) end
  stable=stable+1
  if stable<2 or (light and settled<LIGHT_WAIT-1e-8) then return end
  if resume.background and settled<(recovery and RECOVERY_STABLE or .16)-1e-8 then return end
  stable=0
  if not recovery then runs=runs+1 end
  trace(ctx,recovery and '延迟启动' or '启动')
  S.retryable=nil
  S.seen=resume.session
  S.fast,S.identity,S.fastFrames=true,candidate,0
  S.slow=resume.background or nil
  S.baselineSlots=resume.sourceSlots
  S.baselineUsed=resume.sourceUsed
  S.sourceFrames,S.targetFrames=0,0
  mode,age,risk='resume',0,true
  task=coroutine.create(function()return L.apply(ctx,S)end)
  report(ctx,'scanning',S.slow and '保留原皮，正在后台完成续穿。按 F8 取消。' or '米砂已回到大世界，正在继续试穿。按 F8 还原。')
  return
 end
 if not ctx.world_ready() then
  if phase=='active' and ticket then return suspend(ctx) end
  if mode=='resume' then
   if resume.recovery then return restore(ctx) end
   return queueResume(ctx)
  end
  if task or phase=='active' then
   return finish(ctx,'waiting_world','场景已改变，预览已取消。')
  end
  if phase~='waiting_world' then
   report(ctx,'waiting_world',retained and '保留本次睡衣记录，等待场景就绪。' or '等待进入可操作场景。')
  end
  return
 end
 if phase=='waiting_world' then
  if retained then report(ctx,'captured','记录已保留，请切到米砂原皮后再预览。')
  else report(ctx,'ready',paused and AUTO_OFF or '在宿舍让穿着「胧夜弥纱」的米砂出镜，按 F7 或点击确认睡衣。') end
  return
 end
 if phase=='active' then
  local ok,why,paused=L.check(ctx,S,dt)
  if ok~=true then
   if paused and ticket then
    pcall(ctx.log,'挂起原因 '..detail(why,'场景或模型切换。'))
    return suspend(ctx)
   end
   return fail(ctx,why)
  end
  if runs>0 then
   steady=steady+math.min(dt,.25)
   if steady>=10 or (steady>=1 and S.proven) then runs,steady=0,0 end
  end
  if why then report(ctx,'active',why) end
  return
 end
 if task then
  if mode=='resume' then
   if activeSession(ctx)~=resume.session then return restore(ctx) end
   if age==0 or resume.recovery then
    -- Revalidate before the coroutine starts. During delayed assembly
    -- keep checking identity. The final handoff can itself hide the base.
    local match,identity,reduced,visible=L.canResume(ctx,resume,S.cover)
    if match=='different' or (resume.recovery and match~=true) then return restore(ctx) end
    if resume.recovery and (identity~=S.identity or reduced~=false or (age==0 and visible~=true)) then
     return fail(ctx,'原皮再次变化，已停止本次后台续穿。')
    end
    if match~=true or identity~=S.identity then return queueResume(ctx) end
   end
  end
  age=age+dt
  if S.fast then S.fastFrames=(S.fastFrames or 0)+1 end
  local slowLimit=resume and resume.firstAuto and 12 or (mode=='resume' and 6 or 4)
  if age>45 or (S.slow and age>slowLimit) then return fail(ctx,'读取超时，本次操作已取消。') end
  local ok,msg=coroutine.resume(task)
  if not ok then
   if command(ctx)=='restore' then return restore(ctx) end
   if mode=='resume' and transient(msg) then return queueResume(ctx,msg) end
   return fail(ctx,msg)
  end
  if coroutine.status(task)~='dead' then return end
  -- A restore may have arrived during the final, non-yielding step.
  if command(ctx)=='restore' then return restore(ctx) end
  if type(msg)~='string' or msg=='' then return fail(ctx,'未取得有效的预览回执。') end
  local p=mode=='record' and 'captured' or 'active'
  if p=='active' and L.ticket then ticket=L.ticket(ctx,S) end
  if mode=='resume' then
   if not ticket or ticket.world~=resume.world or ticket.session~=resume.session or
      activeSession(ctx)~=resume.session then return restore(ctx) end
   if S.fastFrames then pcall(ctx.log,string.format('快速续穿准备 %d 帧，游戏计时 %.3f 秒，源检查 %d，目标检查 %d。',S.fastFrames,age,S.sourceFrames or 0,S.targetFrames or 0)) end
   trace(ctx,'成功')
   resume,steady=nil,0
  end
  task,mode=nil,nil
  report(ctx,p,msg)
  return
 end
 if not action then return end
 runs,steady=0,0
 mode,age=action,0
 if action=='record' then
  retained=session
  task=coroutine.create(function()return L.record(ctx,S)end)
  report(ctx,'scanning','正在记录米砂睡衣，请保持当前画面。')
 else
  held=ctx.key_down(0x77)
  risk=true
  if L.beginPage then
   local ok,t=pcall(L.beginPage,ctx,S)
   if ok and t and t.session==session then
    mode,retained=nil,nil
    resume,stable,candidate,light,settled=t,0,nil,false,0
    report(ctx,'waiting_world','正在核对米砂的界面模型。返回大世界后自动续穿，按 F8 还原。')
    return
   end
  end
  if L.cover then
   if not L.cover(ctx,S,nil,nil) then return fail(ctx,'当前原皮显隐状态不符，已停止试穿。') end
   S.fast,S.fastFrames=true,0
  end
  task=coroutine.create(function()return L.apply(ctx,S)end)
  report(ctx,'scanning','正在准备试穿，请保持当前角色。按 F8 可还原。')
 end
end

function mod.on_start(ctx)
 if ctx.id=='atelier.metsa.retarget' then
  ctx.log('米砂 · 胧夜弥纱 12.2.0 · 碰撞仅影响裙摆 · AzurLua / horizon8964 · Cabbird 1.6.1 / Lazarites · AGPL-3.0-only。请勿同时启用其他米砂外穿版本。')
 end
 if L.initCompare then L.initCompare(ctx) end
 runs,steady=0,0
 poll,activeNote,expired=0,nil,false
 resume,ticket,stable,candidate=nil,nil,0,nil
 light,settled=false,0
 S,retained,risk,held={},nil,false,false
 phase,task,mode,elapsed,pending=nil,nil,nil,0,nil
 revision=ctx.setting('revision','')
 paused,temporary,quickHeld=false,false,false
 if not arm(ctx) then report(ctx,'ready','在宿舍让穿着「胧夜弥纱」的米砂出镜，按 F7 或点击确认睡衣。') end
end
function mod.on_tick(ctx,dt)
 if L.tickWorld then L.tickWorld(dt) end
 if L.pollCompare then L.pollCompare(ctx,dt) end
 local ok,err=pcall(step,ctx,dt)
 if not ok then fail(ctx,err) end
 if L.publishCompare then L.publishCompare(ctx,phase) end
end
function mod.on_stop(ctx)
 disarm()
 if resume then trace(ctx,'停止') end
 resume,ticket=nil,nil
 if pending or expired then return false end
 if phase=='ready' and not next(S) then return true end
 return finish(ctx)
end
return mod
