"""Run extracted flex closure in an isolated offline Lua mock."""
import hashlib, re, json
from pathlib import Path
from _paths import MOD, report_path
here=Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime
raw=(MOD / 'look.lua').read_bytes()
src=raw.decode('utf-8-sig').replace('\r\n', '\n')
tables=re.search(r'local inner=\{.*?local extra=\{.*?\}',src,re.S).group()
closure=re.search(r'local prev=0\s+local reported=false\s+S.cloth.sides\[i\].flex=function\(bend\).*?\n  end\n',src,re.S).group()
mock="""
local S={cloth={sides={{}}}}
local i,side=1,'Left'
local ctx={log=function()end}
local function vec(x,y,z)return {x,y,z}end
local m={scale=function(c,k)return vec(c[1]*k,c[2]*k,c[3]*k)end}
local function invoke(o,key,sig,x,y)
 if key=='Angle' then return y end
 o[key]=x
end
local list={}
for name,e in pairs(extra) do
 local k=inner[name]
 local c=vec(.04,0,-.021)
 list[#list+1]={center=c,k=k,extra=e,axis={set_localScale=vec(k,1,k),set_localPosition=m.scale(c,1-k)}}
end
"""
suite="""
local lo,hi,drift,axial,lag,n=1,0,0,0,0,0
local repeatDrift,heldDrift=0,0
for round=1,6 do
 for tick=0,560 do
  local angle=140-math.abs(280-tick)/2
  S.cloth.sides[1].flex(angle)
  local u=math.max(0,math.min(1,(angle-12)/65))
  local w=u*u*(3-2*u)
  for _,d in ipairs(list)do
   local r=d.axis.set_localScale
   local p=d.axis.set_localPosition
   local k=r[1]
   assert(k>=d.k-d.extra-1e-12 and k<=d.k and k>0 and r[3]==k)
   d.history=d.history or {}
   if round==1 then d.history[tick]=k
   else repeatDrift=math.max(repeatDrift, math.abs(k-d.history[tick])) end
   if tick>0 then
    if tick<=280 then assert(k<=d.last) else assert(k>=d.last) end
   end
   d.last=k
   local error=math.abs(k-(d.k-d.extra*w))
   assert(error<=.003*d.extra+1e-12)
   lag=math.max(lag,error)
   if angle==0 or angle==140 then drift=math.max(drift,error) end
   if angle<=12 or angle>=77 then heldDrift=math.max(heldDrift,error) end
   axial=math.max(axial,math.abs((p[2]+r[2]*.43)-p[2]-.43))
   for j=1,3 do assert(math.abs(p[j]+r[j]*d.center[j]-d.center[j])<1e-12) end
   lo,hi,n=math.min(lo,k),math.max(hi,k),n+1
  end
 end
end
assert(drift==0 and axial<1e-12 and #list==9 and repeatDrift==0 and heldDrift==0)
return {cycles=6,frames=3366,controls=#list,samples=n,minK=lo,maxK=hi,
 maxEndDrift=drift,maxAxisLengthError=axial,maxDeadbandError=lag,
 maxCycleDrift=repeatDrift,maxPlateauDrift=heldDrift,monotonic=true}
"""
out=dict(LuaRuntime().execute('\n'.join((tables,mock,closure,suite))))
out.update(scope='Extracted Lua flex with synthetic angles 0-140-0, local axis, no Unity',sha256=hashlib.sha256(raw).hexdigest())
print(out)
report_path('Flex.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
