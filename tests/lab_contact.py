"""SPDX-License-Identifier: AGPL-3.0-only

Offline Lua 5.4 tests of the display-only contact adapter, using the
Lazarites / CabbirdAP v1.6.1 surface profile with synthetic rig transforms.
This does not load Unity or inspect any installed player, model or account.
"""
from pathlib import Path
import hashlib
import json
import runpy
import statistics
import time

from lupa.lua54 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mods/atelier.metsa.retarget"
BUILD = runpy.run_path(str(ROOT / "tools/lab_contact.py"))
FILES = {name:(MOD / (name+".lua")).read_text("utf-8-sig") for name in ("contact_data", "contact", "offset")}
if BUILD["generate"](json.loads(BUILD["RULES"].read_text("utf-8-sig"))) != FILES["contact_data"]:
    raise ValueError("Rebuild contact_data.lua before testing")

TEST = r"""
local src=...
local env={assert=assert,error=error,ipairs=ipairs,pairs=pairs,math=math,string=string,table=table,
 type=type,select=select,tostring=tostring,tonumber=tonumber,pcall=pcall}
local loaded={}
function env.require(name)
 if not loaded[name] then loaded[name]=assert(load(assert(src[name]),'@'..name,'t',env))() end
 return loaded[name]
end
local C=env.require('contact')
local data=env.require('contact_data')
local G=C.test
local solve=G.solve
G.solve=function(h,m,c,dt,page)return solve(h,m,c,dt,page,true,true)end
local abs,sin,cos,sqrt=math.abs,math.sin,math.cos,math.sqrt
local function near(a,b,epsilon)assert(abs(a-b)<(epsilon or 1e-8),tostring(a)..' vs '..tostring(b))end
local function same(a,b)for i=1,3 do near(a[i],b[i]) end end
local function length(p)return sqrt(p[1]^2+p[2]^2+p[3]^2) end
local a,b,c={0,0,0},{1,0,0},{0,1,0}
same(G.closest({.25,.25,1},a,b,c),{.25,.25,0})
same(G.closest({-1,-1,0},a,b,c),a)
same(G.closest({1,-1,0},a,b,c),b)
same(G.closest({0,1.1,0},a,b,c),c)
same(G.closest({1,1,0},a,b,c),{.5,.5,0})
same(G.closest({-.1,.1,0},a,b,c),{0,.1,0})
same(G.closest({.1,-.1,0},a,b,c),{.1,0,0})
local mat={1,0,0,.2,0,1,0,.3,0,0,1,-.002}
local face={a,b,c,n={0,0,1}}
local h={faces={face},proxy=a,margin=.008}
local body={scale=1,segments={}}
local p=G.solve(h,mat,body,1/60)
near(p[3],.008);near(h.applied,.010)
mat[12]=-.11;p=G.solve(h,mat,body,1/60);near(h.applied,.012);near(p[3],-.098)
mat[12]=.031;p=G.solve(h,mat,body,1/60);near(h.applied,0);near(p[3],.031)
mat[12]=-.3;p=G.solve(h,mat,body,1/60);near(h.applied,0)
local seg={a=a,ab=b,l2=1,r=.065}
local n,d=G.capsule({.25,.06,0},seg,.008);same(n,c);near(d,.013)
assert(not G.capsule({.25,.12,0},seg,.008))
local free={free=true,margin=.008,faces={},proxy=a}
local W={1,0,0,.2,0,1,0,.06,0,0,1,0}
p=G.solve(free,W,{segments={seg},scale=1},1/60);near(p[2],.073)
free.velocity={0,-1,0}
local control={velocity={0,-1,0},position=free.position}
local expected=G.spring(control,{.2,.06,0},1/60,1)
p=G.solve(free,W,{segments={seg},scale=1},1/60)
near(p[2],math.min(expected[2]+.018,.073));same(free.velocity,control.velocity);same(free.position,expected)
do
 local body={segments={seg},scale=1}
 local fixed={free=true,margin=.008,faces={},proxy=a}
 for j=1,80 do
  local out=solve(fixed,W,body,1/60,false,true,true)
  near(out[2],.073);near(fixed.inertiaMm,0)
 end
end
for _,fps in ipairs({20,30,60,120}) do
 local step={position={0,0,0},velocity={0,0,0}}
 for k=1,fps do
  step.position=G.spring(step,{.01,0,0},1/fps,1)
  assert(length(step.position)<.02)
 end
 near(step.position[1],.01-.01*math.exp(-11)*(cos(sqrt(29))+11*sin(sqrt(29))/sqrt(29)),1e-10)
 same(G.spring(step,{2,0,0},1/fps,1),{2,0,0})
 same(step.velocity,{0,0,0})
 same(G.spring(step,{.27,0,0},.2,1),{.27,0,0})
 step.velocity={-5,0,0};near(G.spring(step,{.3,0,0},1/fps,1)[1],.282)
end
local function matrix(x,y,z)return {1,0,0,x,0,1,0,y,0,0,1,z,0,0,0,1}end
-- Exact plane, normalized distance, capped and fractional corrections.
-- Leave room for ordinary projection to consume its unmodified budget first.
local front={margin=.014,proxy=a,faces={face},side=0}
for _,scale in ipairs({.5,1,2}) do
 local basis=matrix(.2,.3,-.08*scale)
 basis[1],basis[6],basis[11]=scale,scale,scale
 local scene={transforms={basis},anchors={{world=basis}},scale=scale,segments={}}
 local function fit(z,on)
  local out=G.solve(front,matrix(.2,.3,z*scale),scene,1/60,on)
  near(out[1],.2);near(out[2],.3)
  return out[3]/scale
 end
 near(fit(-.001,false),.011);near(front.clearanceMm,0)
 near(fit(-.001,true),.013);near(front.clearanceMm,2);near(front.applied,.012*scale)
 near(fit(.00135,true),.014);near(front.clearanceMm,.65)
 near(fit(.017,true),.017);near(front.clearanceMm,0)
 near(fit(-.1,true),-.088);near(front.clearanceMm,0)
 basis[12]=.08*scale
 near(fit(-.001,true),.011);near(front.clearanceMm,0)
 basis[12]=-.08*scale
 front.free=true
 near(fit(-.005,true),.014);near(front.clearanceMm,1)
 near(front.position[3],-.005*scale);near(front.inertiaMm,0)
 front.free=nil;front.position=nil
 -- Rotating the display 90 degrees maps lateral X onto world Z.
 basis[1],basis[3],basis[9],basis[11]=0,scale,-scale,0
 front.side=-1;near(fit(-.001,true),.013)
 front.side=1;near(fit(-.001,true),.011)
 basis[9],basis[3]=scale,-scale
 near(fit(-.001,true),.013)
 front.side=nil;near(fit(-.001,true),.011)
 front.side=0
end
local g={};local writes,rollbacks,flex,frames=0,0,0,0
local failAt,readFault,resetFault
local reads,probes,stockingCalls=0,0,0
local mode
local function plus(u,v)return {u[1]+v[1],u[2]+v[2],u[3]+v[3]}end
local function minus(u,v)return {u[1]-v[1],u[2]-v[2],u[3]-v[3]}end
local function position(t)return t.parent and plus(t.p,t.parent.p) or t.p end
function g.find(ns,name)return name end
function g.new(k,types,...)return {...} end
function g.invoke(item,method,args,x,y)
 if item.stocking then
  stockingCalls=stockingCalls+1
  error('unexpected stocking bridge call '..method)
 end
 if method=='get_gameObject' or method=='get_transform' then return item end
 if method=='get_localToWorldMatrix' then
  reads=reads+1
  if item.helper then
   probes=probes+1
   if readFault==probes then error('intentional read failure') end
   if mode=='inertia' then assert(item.tip) end
   local p=position(item)
   local m=item.world
   m[4],m[8],m[12]=p[1],p[2],p[3]
  end
  return item.world
 end
 if method=='ToString' then return table.concat(item,' ') end
 if method=='get_localPosition' then assert(item.helper);return item.p end
 if method=='set_position' then
  assert(item.helper and not item.actor and args[1]=='UnityEngine.Vector3')
  if mode=='inertia' then assert(item.tip) end
  writes=writes+1
  item.p=item.parent and minus(x,item.parent.p) or x
  if failAt==writes then error('intentional write failure')end
  assert(length(x)<100)
  return
 end
 if method=='set_localPosition' then
  assert(item.helper)
  if resetFault then resetFault=false;error('intentional restore failure') end
  item.p=x;rollbacks=rollbacks+1;return
 end
 error(method)
end
local ctx={game=g,log=function()end}
local root={t={world=matrix(0,0,0)}}
local nodes={}
local actor={actor=true}
local function bone(name,x,y,z,helper,depth)
 -- Simulated mesh frames have different origins. Raw bind poses alone would
 -- put all contact points >15 cm from the body and must not pass the test.
 local slot=helper and 2 or 1
 local dx=helper and .32 or -.1
 local v={name=name,parent=root,t={helper=helper,world=matrix(x,y,z),p={x,y,z},q={0,0,0,1}},used=true,bind=matrix(dx-x,-y,-z),depth=depth or 1,slots={[slot]=true}}
 nodes[name]=v
 return v
end
for i,name in ipairs(data.anchors) do
 local x=name:find('Left') and -.08 or name:find('Right') and .08 or 0
 local y=name:find('UpLeg') and 1 or name:find('Leg') and .56 or name:find('Foot') and .11 or 1.02
 local v=bone(name,x,y,0,false)
 if name:match('UpLeg$') then v.bind=nil end
end
for _,h in ipairs(data.helpers) do
 assert(h[1]:match('ClothSkirt[ABC]0[12]$') and (h[2]==2 or h[2]==3))
 local prox=h[4]
 local f=data.faces[h[6][1]]
 local sum={0,0,0}
 for _,ix in ipairs(f) do
  for k=1,3 do sum[k]=sum[k]+data.vertices[ix][k]/3 end
 end
 bone(h[1],sum[1]-prox[1],sum[2]-prox[2],sum[3]-prox[3],true,h[2]==3 and 3 or 2)
end
local math3={p=function(v)return a end,r=function(v)return {0,0,0,1}end,mul=function(a,b)return a end}
local function bump()flex=flex+1 end
local S={dst=root.t,src=actor,views={1,2,3,4,5,6,7,8,9,10},options={collision=true,inertia=true},cloth={math=math3,supports={},
 sides={{leg=nodes.LeftLeg,flex=bump,groups={{}},panels={}},{leg=nodes.RightLeg,flex=bump,groups={{}},panels={}}}}}
for _,row in ipairs(data.helpers) do
 local v=nodes[row[1]]
 local t=v.t
 local side=S.cloth.sides[v.name:match('^Left') and 1 or 2]
 if row[2]==3 then
  local parent=nodes[v.name:gsub('02$','01')]
  v.parent=parent
  t.parent=parent.t
  t.p=minus(t.p,t.parent.p)
  t.tip=true
  t.driver=true
 elseif row[2]==2 then
  local tip=nodes[v.name:gsub('01$','02')]
  t.driver={root=v,v=tip,single=not tip}
  table.insert(side.panels,t.driver)
 end
 t.rest=t.p
 t.baseline=t.p
end
S.views[1]={r={world=matrix(-.1,0,0)}}
S.views[2]={r={world=matrix(.32,0,0)}}
-- No stockings in the optional profile. The same 11 skirt controls must
-- prepare with or without the baseline's 112 controls and 8 extra rings.
local preserved=nodes.LeftClothSkirtA01
nodes.LeftClothSkirtA01=nil
assert(not C.prepare(ctx,S,nodes))
nodes.LeftClothSkirtA01=preserved
preserved.parent={t=actor};assert(not C.prepare(ctx,S,nodes));preserved.parent=root
local skirtOnly=assert(C.prepare(ctx,S,nodes));assert(#skirtOnly.helpers==11)
local stockings={}
for side,prefix in ipairs({'Left','Right'}) do
 for _,row in ipairs({'Front','Back','Side','Down'}) do
  for j=0,14 do
   local name=prefix..'Stocking'..row..(j==14 and 'Sec00' or string.format('%02d',j))
   local v=bone(name,side==1 and -.08 or .08,1-.065*j,.03,true,2)
   local t=v.t
   t.stocking,t.rest,t.ring=true,t.p,j
   if j>=2 and j<14 then
    t.driver={v=v}
    table.insert(S.cloth.sides[side].groups[1],t.driver)
   end
   stockings[#stockings+1]=t
  end
 end
end
assert(#stockings==120)
-- A stale or mislabeled target must still be rejected before access.
local target=data.helpers[1][1]
data.helpers[1][1]='LeftStockingFront02'
assert(not C.prepare(ctx,S,nodes))
data.helpers[1][1]=target
S.contact=assert(C.prepare(ctx,S,nodes))
local state=S.contact
assert(#state.helpers==11 and #state.faces==41 and #state.vertices==104 and #data.anchors==29)
local selected,freeCount=0,0
for _,h in ipairs(state.helpers) do
 if h.side~=nil then selected=selected+1;assert(h.node.name:match('ClothSkirt[AB]0[12]$')) end
 if h.free then freeCount=freeCount+1 end
end
assert(selected==7 and freeCount==5)
local function checkStockings()
 assert(stockingCalls==0)
 for _,t in ipairs(stockings) do
  assert(t.p==t.baseline and t.q==t.rotation)
  same(t.p,t.snapshot)
 end
end
local function advance(i)
 local collision,inertia=S.options.collision,S.options.inertia
 local armed=collision or inertia
 local nextmode=collision and (inertia and 'both' or 'collision') or (inertia and 'inertia' or 'baseline')
 local change=mode~=nextmode
 mode=nextmode
 local before,priorReads,priorProbes=writes,reads,probes
 assert(C.before(g,S)==armed)
 if frames>0 then checkStockings() end
 if change then
  near(state.inertiaFrames,0);near(state.inertiaPeakMm,0)
 end
 local angle=math.rad(70-70*cos(i*math.pi/30))
 local ca,sa=cos(angle),sin(angle)
 local delta=.012*sin(i*math.pi/13)
 for _,name in ipairs(data.anchors) do
  local m=nodes[name].t.world
  m[4]=(name:find('Left') and -.08 or name:find('Right') and .08 or 0)+delta
  if name:match('Leg$') and not name:match('UpLeg$') or name:find('Foot') then
   m[6],m[7],m[10],m[11]=ca,-sa,sa,ca
   local y=name:find('Foot') and -.45 or 0
   m[8],m[12]=.56+ca*y,sa*y
  end
 end
 -- Mimic the baseline writing only its own groups. The mesh frame is not
 -- the old bind frame, and the free ends inherit the skirt root position.
 for _,side in ipairs(S.cloth.sides)do side.flex() end
 for _,t in ipairs(stockings) do
  if t.driver then
   t.p=plus(t.rest,{delta,.011*sa,-.0212*ca})
   t.driver.expected=t.p
   t.q={sin(angle/2),0,0,cos(angle/2)}
  end
  t.baseline,t.rotation,t.snapshot=t.p,t.q,{t.p[1],t.p[2],t.p[3]}
 end
 for _,h in ipairs(state.helpers) do
  local t=h.node.t
  if not t.driver then same(t.p,t.rest)
  elseif t.tip then
   t.p=plus(t.rest,{delta,.005*sa,.006*ca})
  else
   t.p=plus(t.rest,{delta,0,.0107})
   t.driver.waist=t.p
  end
  t.baseline,t.rotation=t.p,t.q
 end
 local prior,maximum=state.inertiaFrames,state.inertiaPeakMm
 assert(C.drive(g,S,1/60)==armed);frames=frames+1
 checkStockings()
 if collision then
  assert(probes-priorProbes==11 and reads-priorReads==40)
  assert(writes-before<=11)
 elseif inertia then
  assert(probes-priorProbes==5 and reads-priorReads==6 and writes-before<=5)
  near(state.contacts,0)
 else
  assert(writes==before and reads==priorReads and probes==priorProbes)
  near(state.contacts,0)
 end
 if not inertia or change then near(state.inertiaNowMm,0) end
 local lag,clearance=0,0
 for _,h in ipairs(state.helpers) do
  local t=h.node.t
  assert(t.q==t.rotation)
  local base=t.parent and plus(t.baseline,t.parent.baseline) or t.baseline
  local distance=length(minus(position(t),base))
  assert(distance<=h.applied+(h.inertiaMm+h.clearanceMm)/1000+1e-7)
  if not collision then
   near(h.applied,0);near(h.clearanceMm,0)
   if not h.free then same(t.p,t.baseline) end
   near(distance*1000,h.inertiaMm,1e-5)
  end
  if not inertia then near(h.inertiaMm,0);assert(not h.position) end
  assert(h.applied>=0 and h.applied<=(h.free and .018001 or .012001))
  assert(h.inertiaMm>=0 and h.inertiaMm<=18.000001)
  assert(h.clearanceMm>=0 and h.clearanceMm<=2.000001)
  if not h.free then near(h.inertiaMm,0) end
  if not S.page or S.page.kind~='角色页' or h.side==nil then near(h.clearanceMm,0) end
  lag=math.max(lag,h.inertiaMm)
  clearance=math.max(clearance,h.clearanceMm)
 end
 near(state.inertiaNowMm,lag)
 near(state.inertiaPeakMm,math.max(maximum,lag))
 near(state.clearanceMm,clearance)
 assert(state.inertiaFrames==prior+(lag>.01 and 1 or 0))
 return state.contacts
end
assert(advance(0)>0)
near(state.inertiaFrames,0)
local function finish()
 local moved=false
 for _,h in ipairs(state.helpers)do
  if h.free then assert(h.position);moved=true end
 end
 assert(moved and state.inertiaFrames>0 and state.inertiaPeakMm>.01)
 local worldFrames,worldPeak,worldCount=state.inertiaFrames,state.inertiaPeakMm,frames
 local observed,characterFrames,teamFrames=0,0,0
 for _,kind in ipairs({'角色页','编队页'}) do
  C.reset(S)
  near(state.inertiaFrames,0);near(state.inertiaPeakMm,0);near(state.clearanceMm,0)
  S.page={kind=kind}
  for i=0,60 do
   advance(i)
   if i==0 then near(state.inertiaNowMm,0) end
   if kind=='角色页' then observed=math.max(observed,state.clearanceMm)
   else near(state.clearanceMm,0) end
  end
  assert(state.inertiaFrames>0 and state.inertiaPeakMm>.01)
  if kind=='角色页' then characterFrames=state.inertiaFrames else teamFrames=state.inertiaFrames end
 end
 assert(observed>0)
 local function restored()
  checkStockings()
  for _,h in ipairs(state.helpers) do
   local t=h.node.t
   same(t.p,t.baseline);assert(t.q==t.rotation)
  end
 end
 C.reset(S)
 restored()
 for _,h in ipairs(state.helpers)do assert(h.position==nil and h.velocity==nil) end
 local extraStart=frames
 local static,transitions=0,0
 for cycle=1,12 do
  for _,options in ipairs({{false,false},{false,true},{true,true},{true,false}}) do
   S.options.collision,S.options.inertia=options[1],options[2]
   transitions=transitions+1
   advance(0)
   local still={}
   for _,h in ipairs(state.helpers) do still[h]=position(h.node.t) end
   for k=1,3 do
    advance(0)
    for _,h in ipairs(state.helpers)do same(still[h],position(h.node.t)) end
    near(state.inertiaNowMm,0)
    static=static+1
   end
   advance(4);advance(8)
   if options[2] then assert(state.inertiaFrames>0) end
   if options[1] then assert(state.contacts>0) end
  end
 end
 S.options.collision,S.options.inertia=false,false
 assert(not C.before(g,S));restored()
 assert(not C.drive(g,S,1/60));restored()
 S.options.collision,S.options.inertia=true,true
 advance(3);C.reset(S);restored()
 assert(flex==frames*2)
 local flushed=rollbacks
 failAt=writes+2
 assert(not C.drive(g,S,1/60) and S.contact==nil and rollbacks-flushed==2)
 restored()
 near(state.inertiaFrames,0);near(state.clearanceMm,0)
 assert(not C.drive(g,S,1/60))
 S.contact=assert(C.prepare(ctx,S,nodes))
 readFault=probes+6
 local priorWrites=writes
 assert(not C.drive(g,S,1/60) and S.contact==nil and writes==priorWrites)
 restored()
 S.contact=assert(C.prepare(ctx,S,nodes))
 assert(C.drive(g,S,1/60))
 resetFault=true
 S.options.collision,S.options.inertia=false,false
 assert(not C.before(g,S) and S.contact==nil)
 restored()
 assert(actor.p==nil and actor.q==nil)
 return state.stats,worldCount,worldFrames,worldPeak,characterFrames,teamFrames,observed,
  frames-extraStart,static,transitions,#stockings,stockingCalls
end
return advance,finish
"""
module, sep, _ = FILES["contact"].rpartition("return C")
assert sep
FILES["contact"] = module + "\nC.test={closest=closest,solve=solve,spring=spring,capsule=capsule}\nreturn C\n"
lua = LuaRuntime(register_eval=False, register_builtins=False, max_memory=24*1024*1024)
advance, finish = lua.execute(TEST, lua.table_from(FILES))
durations, counts = [], []
for i in range(1,181):
    t = time.perf_counter()
    counts.append(advance(i))
    durations.append(1000*(time.perf_counter()-t))
(stats, frames, world_lag, world_peak, character_lag, team_lag, extra, switched, static,
 transitions, stockings, stocking_calls) = finish()
result = {"scope":"Synthetic poses and Lua 5.4 mocks only. No Unity bridge timing or in-game verification.",
          "profile":stats, "frames":frames+122+switched, "world_frames":frames, "bend_degrees":[0,140], "cycles":5,
          "switching_frames":switched, "mode_transitions":transitions, "stationary_repeat_frames":static,
          "modes":["baseline","inertia","collision","collision+inertia"],
          "rollback_tests":["read","write","restore"],"inertia_only_matrix_reads":6,
          "collision_matrix_reads":40, "stocking_controls_monitored":stockings,
          "stocking_bridge_calls":stocking_calls, "baseline_stocking_positions_unchanged":True,
          "unchanged_rotations":True,"baseline_restored":True,
          "inertia_frames_over_0_01_mm":{"world":world_lag,"character":character_lag,"team":team_lag},
          "inertia_peak_world_mm":round(world_peak,5),
          "page_frames_each":61, "character_clearance_peak_mm":round(extra,5),
          "team_and_world_clearance_mm":0, "eligible_anchors":7, "spring_tips":5,
          "contacts_per_frame":[min(counts),max(counts)],
          "mock_ms_median":round(statistics.median(durations),3),
          "mock_ms_p95":round(sorted(durations)[170],3), "mock_ms_max":round(max(durations),3),
          "source_sha256":{n:hashlib.sha256((MOD/(n+'.lua')).read_bytes()).hexdigest() for n in FILES},
          "status":"passed"}
out=ROOT/'build/tests/lab_contact.json'
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
