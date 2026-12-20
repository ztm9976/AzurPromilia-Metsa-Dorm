"""Synthetic tests for clothing-only helper joints, using Garment's in-memory Unity mock."""
from pathlib import Path
from _paths import report_path
import sys, hashlib, json

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
from Garment import SUITE as GARMENT, LuaRuntime, load_sources

# Garment defines vectors, quaternions, the mock Unity API and bilateral garment
# nodes before calling its target. Reuse those definitions without patching disk.
PRELUDE, separator, _ = GARMENT.partition("L.prepare(ctx,S,nodes)\n")
assert separator, "Garment setup changed"
SCENARIOS = ("exclusive", "mixed", "shared", "with_children")
SETUP = r"""
local case,fixture=select(3,...)
local helpers,guarded,allowed={},{},{}
local records,writeCount={},{}
local function setSlots(n,...)
 n.slots={}
 n.slot=select(1,...)
 for i=1,select('#',...) do n.slots[select(i,...)]=true end
end
for _,n in pairs(nodes)do
 if not n.used then setSlots(n)
 elseif n.name:find('Stocking',1,true) then setSlots(n,2)
 elseif n.name:find('ClothSkirt',1,true) then setSlots(n,5)
 else setSlots(n,1) end
end
local radial={}
for _,side in ipairs(sides) do
 local sign=side=='Left' and -1 or 1
 local up,leg=side..'UpLeg',side..'Leg'
 local adjust,twist=side..'UpLegAdjust',side..'UpLegTwist03'
 setSlots(joint(adjust,up,V(0,0,0)),1)
 setSlots(joint(twist,adjust,V(0,-.37,0)),1)
 local specs={
  {'BackLegAssist',leg,V(0,0,-.055)},
  {'BackAboveLegAssist',twist,V(0,0,-.057)},
  {'BackBelowLegAssist',leg,V(0,-.08,-.052)},
  {'SideUpLegAssist',up,V(sign*.065,-.05,0)},
  {'BackUpLegAssist',up,V(0,-.05,-.065)}
 }
 for index,spec in ipairs(specs) do
  -- In mixed mode exactly one side of each pair is eligible. A name match
  -- alone is never permission to move a point in a different renderer.
  local reject=case=='mixed' and (index+(sign+1)/2)%2==0
  local child=case=='with_children' or (reject and index==4)
  local otherOnly=reject and index==3
  local shared=case=='shared' or (reject and not child and not otherOnly)
  local eligible=not (child or otherOnly or shared)
  local n=joint(side..spec[1],spec[2],spec[3],eligible,true)
  if otherOnly then setSlots(n,2)
  elseif shared then setSlots(n,1,index%2==0 and 5 or 2)
  else setSlots(n,1) end
  if child then
   local c=joint(n.name..'Child',n.name,V(0,-.02,0))
   setSlots(c,2)
  end
  helpers[#helpers+1]=n;records[n.t]=n
  radial[n]=unit(V(n.p0.x,0,n.p0.z))
  if eligible then allowed[n.name]=true else guarded[n.name]=true end
 end
end
local children={}
for _,n in pairs(nodes) do
 if n.parent then
  local list=children[n.parent.t] or {}
  list[#list+1]=n.t;children[n.parent.t]=list
 end
end
for _,n in ipairs(helpers)do
 local valid=n.slots[1]==true and not children[n.t]
 for slot,used in pairs(n.slots) do if used and slot~=1 then valid=false end end
 assert((not not valid)==(not not allowed[n.name]),n.name..' invalid fixture masks')
end
assert(#helpers==10)
local invoke=g.invoke
function g.invoke(o,m,sig,...)
 if m=='get_childCount' then return #(children[o] or {}) end
 if m=='GetChild' then return assert(children[o][(...)+1]) end
 local n=records[o]
 if n and m:sub(1,4)=='set_' then
  guard(allowed[n.name] and not guarded[n.name],'write to shared/body helper '..n.name)
  guard(m=='set_localPosition','only helper position is writable: '..n.name)
  writeCount[n.name]=(writeCount[n.name] or 0)+1
 end
 return invoke(o,m,sig,...)
end
"""
DRIVER = r"""
local function count(t)local n=0;for _ in pairs(t) do n=n+1 end;return n end
local samples,cycles=0,0
local minShift,minInward,maxAxisDrift,maxStaticDelta=math.huge,math.huge,0,0
local neutral,peak={},{}
local maxShift,maxTurn,drift,twist=0,0,0,0
local function pose(side,thigh,knee)
 nodes[side..'UpLeg'].t.q=rotX(thigh)
 nodes[side..'Leg'].t.q=rotX(knee)
end
local function sample(lt,lk,rt,rk)
 pose('Left',lt,lk);pose('Right',rt,rk)
 L.drive(g,S)
 samples=samples+1
 for _,n in ipairs(helpers)do
  local tr=n.t
  local offset,turn=dist(tr.p,n.p0),angle(tr.q,n.q0)
  if guarded[n.name] then
   assert(not writers[n.name] and not writeCount[n.name],n.name..' must never be written')
   assert(offset<1e-10 and turn<1e-5,n.name..' was changed')
  elseif not fixture then
   local d=sub(tr.p,n.p0)
   local inward=-dot(d,radial[n])
   assert(offset>=.003-1e-7 and offset<=.020+1e-7,n.name..' displacement (m) '..offset)
   assert(inward>0 and lengthXZ(tr.p)<lengthXZ(n.p0),n.name..' moved away from limb axis')
   assert(turn<1e-5,n.name..' rotation changed')
   minShift,minInward=min(minShift,offset),min(minInward,inward)
   maxAxisDrift=max(maxAxisDrift,abs(d.y))
  end
  if samples==1 then neutral[n]={p=tr.p,q=tr.q} end
  local travel,rotation=dist(tr.p,neutral[n].p),angle(tr.q,neutral[n].q)
  peak[n.name]=max(peak[n.name] or 0,travel)
  maxStaticDelta=max(maxStaticDelta,travel)
  maxShift,maxTurn=max(maxShift,offset),max(maxTurn,rotation)
  if lt==0 and lk==0 and rt==0 and rk==0 then
   drift,twist=max(drift,travel),max(twist,rotation)
  end
 end
end
L.prepare(ctx,S,nodes)
sample(0,0,0,0)
for cycle=1,4 do
 for i=1,40 do
  local amount=math.rad(min(i,40-i)/20)
  local left=cycle~=2 and amount or 0
  local right=cycle~=1 and amount or 0
  sample(-55*left,100*left,cycle==4 and 38*right or -43*right,100*right)
 end
 cycles=cycles+1
end
assert(#accessErrors==0,table.concat(accessErrors,','))
assert(drift<1e-5 and twist<.001,'helper drift after return to neutral')
local intended=({exclusive=10,mixed=5,shared=0,with_children=0})[case]
assert(count(allowed)==intended)
if not fixture then
 assert(count(writeCount)==intended,'incorrect number of inner-layer helpers driven')
 for name in pairs(allowed) do assert(writeCount[name],name..' not driven') end
 assert(maxStaticDelta<1e-5,'rest-based offset varied through flexion')
end
local report={samples=samples,cycles=cycles,helpers=#helpers,guarded=count(guarded),
 writable=count(allowed),written=count(writeCount),maxShiftM=maxShift,maxTurnDeg=maxTurn,
 minShiftM=minShift<math.huge and minShift or 0,minInwardM=minInward<math.huge and minInward or 0,
 maxAxisDriftM=maxAxisDrift,maxStaticDeltaM=maxStaticDelta,maxNeutralDriftM=drift,maxNeutralDriftDeg=twist}
for key,value in pairs(peak)do report[key..'TravelM']=value end
return report
"""

def run(*, fixture=False):
    if fixture:
        # Plumbing only. This branch cannot produce a production test result.
        src = {"look": "return {prepare=function()end, drive=function()end}"}
    else:
        src, hashes = load_sources()
    results = {}
    for case in SCENARIOS:
        vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=32*1024*1024)
        values = vm.execute(PRELUDE + SETUP + DRIVER, vm.table_from(src), 'right_b_root', case, fixture)
        results[case] = dict(values)
        print("FIXTURE" if fixture else "PASS", case, results[case]["guarded"], "protected")
    if not fixture:
        for name in ('Garment.py','Support.py'):
            hashes[name]=hashlib.sha256((HERE/name).read_bytes()).hexdigest()
        report={'scope':'Offline Lua auxiliary joint checks with synthetic inner-layer slot masks and simulated transforms.',
                'sha256':hashes, 'passed':len(results), 'cases':results}
        report_path('Support.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+'\n',encoding='utf8')
    return results

if __name__ == "__main__":
    run(fixture="--fixture" in sys.argv)
