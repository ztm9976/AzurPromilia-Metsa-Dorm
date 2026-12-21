-- SPDX-License-Identifier: AGPL-3.0-only
-- v12.2.0. Skirt motion is part of the outfit. Never import lab switches
-- or poll the configuration for runtime overrides. Only the optional waist
-- surface can be toggled for the current session.
local Switches={}
local live={collision=true,patch=false,inertia=true,switch_id='',revision=0}
local armed=false

local function announce(ctx)
 pcall(ctx.log,'米砂 · 裙摆碰撞与惯性常开，腰部补面'..(live.patch and '开' or '关')..'。')
end

local function waistPressed(down)
 if not down(0x79) then armed=true;return false end
 if not armed then return false end
 armed=false
 return down(0x11) and not down(0x10) and not down(0x12) and
        not down(0x5B) and not down(0x5C) and not down(0x76) and
        not down(0x77) and not down(0x78) and not down(0x7A) and not down(0x7B)
end

function Switches.init(ctx)
 armed=false
 live.patch,live.revision=false,0
 announce(ctx)
 return live
end

function Switches.poll(ctx)
 local ok,pressed=pcall(waistPressed,ctx.key_down)
 if not ok then
  armed=false
 elseif pressed then
  live.patch=not live.patch
  live.revision=live.revision+1
  announce(ctx)
 end
 return live
end

return Switches
