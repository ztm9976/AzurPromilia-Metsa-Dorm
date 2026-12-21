-- SPDX-License-Identifier: AGPL-3.0-only
-- Copyright (C) 2026 Lazarites. Modified Lua adaptation, 2026.
-- Derived from Lazarites, CabbirdAP/Cabbird v1.6.1 (3ec8d6183a151bec275d3daf6bace87d703713b1)
-- plugins/SpecialDormOutfit/display_retarget.hpp and skirt_motion.hpp.
-- Lua adaptation: skirt-only collision and inertia on the disposable display.
-- Legs are read-only references. Stockings stay entirely on the baseline pose.
-- This module never modifies a mesh, the source actor, or global scene state.
local C={}
local data=require('contact_data')
local offset=require('offset')
local sqrt,abs,min,max=math.sqrt,math.abs,math.min,math.max
local EMPTY,STR={}, {'System.String'}
local V={'UnityEngine.Vector3'}
local F='System.Single'
local XYZ={F,F,F}
local function finite(x)return type(x)=='number' and abs(x)<1e6 end
local function check(ok,msg) if not ok then error(msg,0) end end
local function add(a,b)return {a[1]+b[1],a[2]+b[2],a[3]+b[3]}end
local function sub(a,b)return {a[1]-b[1],a[2]-b[2],a[3]-b[3]}end
local function dot(a,b)return a[1]*b[1]+a[2]*b[2]+a[3]*b[3]end
local function cross(a,b)return {a[2]*b[3]-a[3]*b[2],a[3]*b[1]-a[1]*b[3],a[1]*b[2]-a[2]*b[1]}end
local function mul(a,t)return {a[1]*t,a[2]*t,a[3]*t}end
local function mad(a,b,t)return {a[1]+b[1]*t,a[2]+b[2]*t,a[3]+b[3]*t}end
local function unit(v)
 local l=dot(v,v)
 if l>1e-16 then return mul(v,1/sqrt(l)) end
end
local zero={0,0,0}

-- Affines use 3 rows of 4 numbers, with translation in the last column.
local function pos(m)return {m[4],m[8],m[12]}end
local function point(m,p)
 local x,y,z=p[1],p[2],p[3]
 return {m[1]*x+m[2]*y+m[3]*z+m[4],m[5]*x+m[6]*y+m[7]*z+m[8],m[9]*x+m[10]*y+m[11]*z+m[12]}
end
local function mm(a,b)
 local out={}
 for i=0,8,4 do
  local x,y,z=a[i+1],a[i+2],a[i+3]
  out[i+1]=x*b[1]+y*b[5]+z*b[9]
  out[i+2]=x*b[2]+y*b[6]+z*b[10]
  out[i+3]=x*b[3]+y*b[7]+z*b[11]
  out[i+4]=x*b[4]+y*b[8]+z*b[12]+a[i+4]
 end
 return out
end
local function inverse(m)
 local x,y,z={m[1],m[5],m[9]},{m[2],m[6],m[10]},{m[3],m[7],m[11]}
 local a,b,c=cross(y,z),cross(z,x),cross(x,y)
 local d=dot(x,a)
 check(abs(d)>1e-10,'支点矩阵退化')
 local p=pos(m)
 return {a[1]/d,a[2]/d,a[3]/d,-dot(a,p)/d,b[1]/d,b[2]/d,b[3]/d,-dot(b,p)/d,c[1]/d,c[2]/d,c[3]/d,-dot(c,p)/d}
end
local function closest(p,a,b,c)
 local ab,ac,ap=sub(b,a),sub(c,a),sub(p,a)
 local d1,d2=dot(ab,ap),dot(ac,ap)
 if d1<=0 and d2<=0 then return a end
 local bp=sub(p,b)
 local d3,d4=dot(ab,bp),dot(ac,bp)
 if d3>=0 and d4<=d3 then return b end
 local vc=d1*d4-d3*d2
 if vc<=0 and d1>=0 and d3<=0 and d1>d3 then return mad(a,ab,d1/(d1-d3)) end
 local cp=sub(p,c)
 local d5,d6=dot(ab,cp),dot(ac,cp)
 if d6>=0 and d5<=d6 then return c end
 local vb=d5*d2-d1*d6
 if vb<=0 and d2>=0 and d6<=0 and d2>d6 then return mad(a,ac,d2/(d2-d6)) end
 local va=d3*d6-d5*d4
 local k,l=d4-d3,d5-d6
 if va<=0 and k>=0 and l>=0 and k+l>0 then return mad(b,sub(c,b),k/(k+l)) end
 local s=va+vb+vc
 if abs(s)<1e-15 then return a end
 return mad(mad(a,ab,vb/s),ac,vc/s)
end

-- Skin each unique sampled vertex once for both the nearest-triangle and
-- penetration passes. No body vertices or indices are read from the renderer.
local function sample(c)
 local transforms=c.transforms
 for i,v in ipairs(data.vertices) do
  local x,y,z,nx,ny,nz=v[1],v[2],v[3],v[4],v[5],v[6]
  local X,Y,Z,A,B,D=0,0,0,0,0,0
  local sum=0
  for j=7,#v,2 do
   local m=transforms[v[j]]
   local w=v[j+1]
   if m then
    X=X+w*(m[1]*x+m[2]*y+m[3]*z+m[4])
    Y=Y+w*(m[5]*x+m[6]*y+m[7]*z+m[8])
    Z=Z+w*(m[9]*x+m[10]*y+m[11]*z+m[12])
    A=A+w*(m[1]*nx+m[2]*ny+m[3]*nz)
    B=B+w*(m[5]*nx+m[6]*ny+m[7]*nz)
    D=D+w*(m[9]*nx+m[10]*ny+m[11]*nz)
    sum=sum+w
   end
  end
  local p=c.vertices[i]
  -- A missing optional arm/tip reference invalidates its triangle, never
  -- transfers its weight to the pelvis or the other leg.
  p.valid=sum>.99999
  p[1],p[2],p[3],p[4],p[5],p[6]=X,Y,Z,A,B,D
 end
 for _,f in ipairs(c.faces) do
  local a,b,d=f[1],f[2],f[3]
  f.n=nil
  if a.valid and b.valid and d.valid then
   local n=unit({a[4]+b[4]+d[4],a[5]+b[5]+d[5],a[6]+b[6]+d[6]})
   local face=unit(cross(sub(b,a),sub(d,a)))
   if n and face then f.n=n end
  end
 end
end
local function project(h,p,scale)
 local nearest=(.15*scale)^2
 local reach=nearest
 local contact,outward,amount,penetration
 local margin=h.margin*scale
 for _,f in ipairs(h.faces) do
  local n=f.n
  if n then
   local delta=sub(p,closest(p,f[1],f[2],f[3]))
   local d=dot(delta,delta)
   local signed=dot(n,delta)
   if h.free and signed<margin and d-signed*signed<(.03*scale)^2 and d<reach then
    contact,penetration,reach=n,margin-signed,d
   end
   if d<nearest then nearest,outward,amount=d,n,margin-signed end
  end
 end
 if contact then return contact,penetration end
 if outward and amount>0 then return outward,amount end
end

-- Exact underdamped spring, with the velocity component that would cross
-- the excursion bound removed. Teleports and skipped frames reset history.
local function spring(h,goal,dt,scale)
 if not h.position or dt<=0 or dt>.1 then h.velocity=zero;return goal end
 local d=sub(h.position,goal)
 if dot(d,d)>(.5*scale)^2 then h.velocity=zero;return goal end
 local v=h.velocity
 local w=sqrt(150-11*11)
 local f=math.exp(-11*dt)
 local s=math.sin(w*dt)/w
 local cs=math.cos(w*dt)
 local dx=add(mul(d,f*(cs+11*s)),mul(v,f*s))
 v=add(mul(v,f*(cs-11*s)),mul(d,-f*150*s))
 local limit=.018*scale
 if dot(dx,dx)>limit*limit then
  local n=unit(dx)
  dx=mul(n,limit)
  v=mad(v,n,-max(0,dot(n,v)))
 end
 h.velocity=v
 return add(goal,dx)
end
local function capsule(p,segment,margin)
 local v=sub(p,segment.a)
 local t=max(0,min(1,dot(v,segment.ab)/segment.l2))
 local delta=mad(v,segment.ab,-t)
 local l=dot(delta,delta)
 local r=segment.r+margin
 if l<r*r and l>1e-14 then return unit(delta),r-sqrt(l) end
end
-- Character preview only. A is the front panel, B is the lateral one.
-- Fit to the remaining *measured* gap, using the current pelvis frame.
-- Reject remote, grazing and opposite-side samples. Zero is a valid side
-- code for front, -1 is left, +1 is right. Keep the rear panel untouched.
local function radialGap(h,c,p)
 local hip=c.transforms[1]
 local up=unit({hip[2],hip[6],hip[10]})
 local expected=h.side==0 and unit({hip[3],hip[7],hip[11]}) or
   unit({hip[1]*h.side,hip[5]*h.side,hip[9]*h.side})
 if not up or not expected then return end
 local ray=sub(p,pos(c.anchors[1].world))
 local radial=mad(ray,up,-dot(ray,up))
 local r2=dot(radial,radial)
 local scale=c.scale
 if r2<(.015*scale)^2 or r2>(.32*scale)^2 then return end
 local axis=unit(radial)
 if not axis or dot(axis,expected)<.35 then return end
 local nearest=(.03*scale)^2
 local gap,projection
 for _,f in ipairs(h.faces) do
  if f.n then
   local delta=sub(p,closest(p,f[1],f[2],f[3]))
   local d=dot(delta,delta)
   if d<nearest then
    nearest,gap,projection=d,dot(delta,f.n),dot(axis,f.n)
   end
  end
 end
 if not gap or projection<.55 or nearest-gap*gap>(.018*scale)^2 then return end
 local missing=h.margin*scale-gap
 if missing>1e-7*scale then return axis,min(.002*scale,missing/projection) end
end
local function solve(h,m,c,dt,characterPage,collision,inertia)
 local scale=c.scale
 local goal=pos(m)
 local dynamic=h.free and inertia
 local p=dynamic and spring(h,goal,dt,scale) or goal
 local lag=sub(p,goal)
 -- Never feed a collision displacement into the next spring step. A static
 -- overlap must not count as a moving hem, even with both switches enabled.
 if dynamic then h.position=p end
 h.inertiaMm=dynamic and sqrt(dot(lag,lag))*1000/scale or 0
 h.applied,h.clearanceMm=0,0
 if not collision then return p end
 local proxy=add(point(m,h.proxy),lag)
 local budget=(h.free and .018 or .012)*scale
 local initial=budget
 local function push(n,d)
  if not n or d<1e-7 or budget<=0 then return false end
  local step=min(d,budget)
  budget=budget-step
  p=mad(p,n,step)
  proxy=mad(proxy,n,step)
  return true
 end
 for _=1,h.free and 6 or 2 do
  if not push(project(h,proxy,scale)) then break end
  if budget<=0 then break end
 end
 if h.free then
  for _=1,2 do
   for _,seg in ipairs(c.segments) do
    if budget<=0 then break end
    push(capsule(proxy,seg,h.margin*scale))
   end
  end
 end
 h.applied=initial-budget
 if characterPage and h.side~=nil then
  local axis,step=radialGap(h,c,proxy)
  if axis then
   -- World-space visual offset, never added to the spring state.
   p=mad(p,axis,step)
   h.clearanceMm=step*1000/scale
  end
 end
 return p
end

local function world(g,node)
 local matrix=g.invoke(node.t,'get_localToWorldMatrix',EMPTY)
 return offset.parse(g.invoke(matrix,'ToString',STR,'F7'))
end
local function readPose(g,c,hipOnly)
 local a=c.anchors
 for i,name in ipairs(data.anchors) do
  local t=a[i]
  if t then
   t.world=world(g,t.node)
   c.transforms[i]=mm(t.world,t.bind)
  end
  if hipOnly then break end
 end
 local hip=c.transforms[1]
 c.scale=sqrt(hip[1]^2+hip[5]^2+hip[9]^2)
 check(c.scale>.001 and c.scale<100,'显示缩放异常')
 if hipOnly then return end
 for _,s in ipairs(c.segments) do
  s.a=pos(a[s.start].world)
  s.ab=sub(pos(a[s.finish].world),s.a)
  s.l2=dot(s.ab,s.ab)
  s.r=s.radius*c.scale
  check(s.l2>(.02*c.scale)^2 and s.l2<(5*c.scale)^2,'腿部胶囊长度异常')
 end
end
local function clearCounters(c)
 c.contacts,c.inertiaFrames,c.inertiaPeakMm,c.inertiaNowMm,c.clearanceMm=0,0,0,0,0
end
local function assemble(ctx,S,b)
 local g=ctx.game
 check(S and S.cloth and S.dst and S.dst~=S.src and S.views and #S.views==10,'缺少独立显示')
 local c={anchors={},transforms={},vertices={},faces={},helpers={},tips={},log=ctx.log,
  changes={},touched=0,game=g,
  segments={{start=2,finish=3,radius=.065},{start=3,finish=4,radius=.045},
            {start=5,finish=6,radius=.065},{start=6,finish=7,radius=.045}},
  vector=g.find('UnityEngine','Vector3')}
 local function owned(v)
  local p=v
  for i=0,80 do
   if not p.parent then return p.t==S.dst end
   p=p.parent
  end
  return false
 end
 local hip=b.Hips
 check(hip and hip.bind and owned(hip),'缺少独立骨盆参考')
 -- Bind poses are mesh-local. The first slot containing the node supplied
 -- v.bind in rig(). Express all ten renderers in the same display frame
 -- before using profile points, including on scaled character pages.
 local basis=world(g,{t=S.dst})
 local rootInv=inverse(basis)
 local renderers={}
 local function modelBind(v)
  if not v.bind then return mm(inverse(world(g,v)),basis) end
  for i,r in ipairs(S.views) do
   if v.slots and v.slots[i] then
    if not renderers[i] then
     local obj=g.invoke(r.r,'get_gameObject',EMPTY)
     local tr=g.invoke(obj,'get_transform',EMPTY)
     renderers[i]=inverse(mm(rootInv,world(g,{t=tr})))
    end
    return mm(v.bind,renderers[i])
   end
  end
  error('缺少绑定姿态的部件索引',0)
 end
 local anchorCount=0
 for i,name in ipairs(data.anchors) do
  local v=b[name]
  if v and owned(v) then
   -- Structural parents such as UpLeg are not always in the skin palette.
   -- This is called before the first drive, when the clone is still at rest.
   local bind=modelBind(v)
   c.anchors[i]={node=v,bind=bind}
   anchorCount=anchorCount+1
  elseif i<=7 then error('缺少腿部参考 '..name,0) end
 end
 for i=1,#data.vertices do c.vertices[i]={} end
 for i,f in ipairs(data.faces) do
  c.faces[i]={c.vertices[f[1]],c.vertices[f[2]],c.vertices[f[3]]}
 end
 -- Explicit allowlist from the baseline skirt panels. Only their six roots
 -- and five driven tips may be moved, even if a different profile is loaded.
 local driven,byNode={},{}
 for _,side in ipairs(S.cloth.sides) do
  for _,p in ipairs(side.panels or {}) do
   driven[p.root]=p
   if not p.single then driven[p.v]=true end
  end
 end
 local settled=0
 for _,d in ipairs(data.helpers) do
  local name=d[1]
  local v=b[name]
  check(v and v.used and v.bind and v.name==name and driven[v] and not byNode[v],
    '缺少独立裙摆参考 '..name)
  check(owned(v) and d[2]==(driven[v]==true and 3 or 2),'裙摆节点归属不明')
  local h={node=v,free=d[2]==3,margin=d[3],proxy=d[4],driven=driven[v],faces={}}
  byNode[v]=h
  if h.free then c.tips[#c.tips+1]=h end
  if name:match('ClothSkirtA0[12]$') then h.side=0
  elseif name:match('ClothSkirtB0[12]$') then h.side=name:match('^Left') and -1 or 1 end
  local p=point(inverse(modelBind(v)),h.proxy)
  local near=false
  for _,index in ipairs(d[6]) do
   h.faces[#h.faces+1]=c.faces[index]
   local f=data.faces[index]
   local delta=sub(p,closest(p,data.vertices[f[1]],data.vertices[f[2]],data.vertices[f[3]]))
   if dot(delta,delta)<.15^2 then near=true end
  end
  if near then settled=settled+1 end
  c.helpers[#c.helpers+1]=h
 end
 check(#c.helpers==11 and #c.tips==5,'裙摆规则不完整')
 check(settled>=#c.helpers*.8,'裙摆绑定姿态与接触参考系不符')
 table.sort(c.helpers,function(x,y)
  if x.node.depth~=y.node.depth then return x.node.depth<y.node.depth end
  return x.node.name<y.node.name
 end)
 for _,h in ipairs(c.helpers) do h.parent=byNode[h.node.parent] end
 readPose(g,c)
 clearCounters(c)
 c.stats=string.format('仅裙摆 %d，接触面 %d，身体支点 %d。',#c.helpers,#c.faces,anchorCount)
 return c,c.stats
end
local function clearHistory(c)
 clearCounters(c)
 for _,h in ipairs(c.helpers) do
  h.position,h.velocity,h.shifted=nil,nil,false
  h.applied,h.inertiaMm,h.clearanceMm=0,0,0
 end
end
local function switches(S,c)
 local opts=S.options or {}
 local collision,inertia=opts.collision==true,opts.inertia==true
 if collision~=c.collision or inertia~=c.inertia then
  clearHistory(c)
  c.collision,c.inertia=collision,inertia
 end
 return collision or inertia
end
-- Each snapshot is the exact local Vector3 from *this* baseline, not a bind
-- position. Local values survive parent motion. On normal ticks the driver
-- is about to rewrite its own groups, so only restore the other rows.
local function restore(g,c,baselineNext)
 local pending=0
 for i=1,c.touched do
  local h=c.changes[i]
  if not (baselineNext and h.driven) then
   if not pcall(g.invoke,h.node.t,'set_localPosition',V,h.backup) then
    pending=pending+1
    c.changes[pending]=h
   end
  end
 end
 c.touched=pending
 return pending==0
end
local function disable(g,S,c,err)
 c.disabled=true
 clearHistory(c)
 if restore(g,c,false) then S.contact=nil end
 if c.log then pcall(c.log,'接触适配已回退。'..tostring(err):sub(1,100)) end
 return false
end
local function frame(g,S,c,dt)
 local collision,inertia=c.collision,c.inertia
 readPose(g,c,not collision)
 if collision then sample(c) end
 local pushes,peak,extra,count=0,0,0,0
 local characterPage=S.page and S.page.kind=='角色页'
 for _,h in ipairs(collision and c.helpers or c.tips) do
  -- Freeze each actual post-baseline world matrix before moving any parent.
  -- Its translation includes the baseline waist, lift and swing offsets.
  local matrix=world(g,h.node)
  local p=solve(h,matrix,c,dt,characterPage,collision,inertia)
  peak=max(peak,h.inertiaMm)
  extra=max(extra,h.clearanceMm)
  if h.applied>1e-7 then pushes=pushes+1 end
  check(finite(p[1]) and finite(p[2]) and finite(p[3]),'接触位置异常')
  local delta=sub(p,pos(matrix))
  h.shifted=dot(delta,delta)>(1e-7*c.scale)^2
  -- A shifted root must not shift the free end a second time. Commit the
  -- independently solved world target there even if its own delta is zero.
  if h.shifted or (collision and h.parent and h.parent.shifted) then
   local ref=h.driven
   h.backup=(type(ref)=='table' and ref.waist) or
    g.invoke(h.node.t,'get_localPosition',EMPTY)
   h.p=g.new(c.vector,XYZ,p[1],p[2],p[3])
   check(h.backup and h.p,'衣物姿态不可用')
   count=count+1
   c.changes[count]=h
  end
 end
 -- Only position changes. No reference-pose rotation or scale is applied.
 for i=1,count do
  local h=c.changes[i]
  c.touched=i
  g.invoke(h.node.t,'set_position',V,h.p)
 end
 c.contacts=pushes
 c.inertiaNowMm,c.clearanceMm=peak,extra
 c.inertiaPeakMm=max(c.inertiaPeakMm,peak)
 if peak>.01 then c.inertiaFrames=c.inertiaFrames+1 end
end
function C.prepare(ctx,S,b)
 local ok,c,stats=pcall(assemble,ctx,S,b)
 if ok then return c,stats end
 return nil,'接触适配未启用，沿用基础跟随。'..tostring(c):sub(1,100)
end
function C.reset(S)
 local c=S.contact
 if not c then return end
 clearHistory(c)
 if not restore(c.game,c,false) then disable(c.game,S,c,'复位不完整') end
end
function C.before(g,S)
 local c=S.contact
 if not c then return false end
 if c.disabled then
  if restore(g,c,false) then S.contact=nil end
  return false
 end
 local enabled=switches(S,c)
 if not restore(g,c,enabled) then return disable(g,S,c,'局部复位失败') end
 return enabled
end
function C.drive(g,S,dt)
 local c=S.contact
 if not c or c.disabled then return false end
 local enabled=switches(S,c)
 if c.touched>0 and not restore(g,c,enabled) then return disable(g,S,c,'局部复位失败') end
 if not enabled then return false end
 local ok,err=pcall(frame,g,S,c,finite(dt) and dt or 1/60)
 if ok then return true end
 return disable(g,S,c,err)
end
return C
