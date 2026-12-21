-- SPDX-License-Identifier: AGPL-3.0-only
-- atelier.metsa.retarget on AzurLua 0.2.14. Only the manager or panel writes
-- [options]. Keep the live choice separate from the last saved INI values.
local Switches={}
local names={'collision','patch','inertia'}
local defaults={collision='1',patch='0',inertia='1'}
local labels={'Ctrl+F9','Ctrl+F10','Ctrl+F11','Ctrl+F12 基础睡衣'}
local live={collision=false,patch=false,inertia=false,switch_id='',revision=0}
local saved,armed,remaining
local interval=0.2

local function snapshot(ctx)
 local token=ctx.setting('switch_id','')
 local values={}
 for _,name in ipairs(names) do
  values[name]=ctx.setting(name,defaults[name])=='1'
 end
 -- Each setting is an independent GetPrivateProfileStringW call. If the
 -- panel replaced the INI during this read, retry without committing it.
 if type(token)~='string' or ctx.setting('switch_id','')~=token then return end
 values.switch_id=token
 return values
end

local function announce(ctx,source)
 local function status(on) return on and '开' or '关' end
 pcall(ctx.log,string.format('米砂对比 · %s · 裙摆碰撞%s，腰部补面%s，裙摆惯性%s。',
  source,status(live.collision),status(live.patch),status(live.inertia)))
end

-- Arm only after seeing the function keys released. Reject a mixed chord
-- until every F9-F12 key is up, including a key held during module reload.
local function hotkey(ctx)
 local down=ctx.key_down
 local pressed
 for i=1,4 do
  if down(0x77+i) then
   if pressed then armed=false;return end
   pressed=i
  end
 end
 if not pressed then armed=true;return end
 if not armed then return end
 armed=false
 if down(0x11) and not down(0x10) and not down(0x12) and
    not down(0x5B) and not down(0x5C) and not down(0x76) and not down(0x77) then
  return pressed
 end
end

function Switches.init(ctx)
 armed=false
 local ok,values=pcall(snapshot,ctx)
 saved=ok and values or nil
 remaining=saved and interval or 0
 for _,name in ipairs(names) do live[name]=saved and saved[name] or false end
 live.switch_id=saved and saved.switch_id or ''
 live.revision=0
 announce(ctx,'启动')
 return live
end

function Switches.poll(ctx,dt)
 local ok,action=pcall(hotkey,ctx)
 if not ok then action=nil;armed=false end
 remaining=type(dt)=='number' and remaining-math.max(dt,0) or 0
 if not action and remaining>1e-8 then return live end

 local read,values=pcall(snapshot,ctx)
 if not read or not values then
  remaining=0
  return live
 end
 remaining=interval
 local tokenChanged=values.switch_id~=live.switch_id
 local reload=not saved or (tokenChanged and values.switch_id~='')
 local changed,configured=tokenChanged,tokenChanged
 for i,name in ipairs(names) do
  local nextValue=live[name]
  if reload or values[name]~=saved[name] then
   -- A panel commit wins over a simultaneous hotkey. Direct edits without
   -- a fresh token replace only the field that changed.
   nextValue=values[name]
   configured=true
  elseif action==4 then nextValue=false
  elseif action==i then nextValue=not nextValue end
  if nextValue~=live[name] then changed=true;live[name]=nextValue end
 end
 live.switch_id=values.switch_id
 saved=values
 if changed then
  live.revision=live.revision+1
  announce(ctx,configured and '读取配置' or labels[action])
 end
 return live
end

return Switches
