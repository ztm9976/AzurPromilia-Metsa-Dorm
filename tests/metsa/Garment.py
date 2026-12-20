"""Offline garment kinematics. Only the two local helpers are exposed, in memory."""
from pathlib import Path
from _paths import MOD, report_path
import hashlib, json, re
HERE = Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

def load_sources():
    raw = {name: (MOD / (name + '.lua')).read_bytes()
           for name in ('look', 'offset', 'mapping')}
    src = {name: content.decode('utf-8-sig') for name, content in raw.items()}
    for name in ('prepareCloth', 'driveCloth'):
        assert re.search(r'\blocal\s+function\s+' + name + r'\s*\(', src['look']), 'Missing helper ' + name
    src['look'], count = re.subn(r'\breturn\s+L\s*\Z',
        'return {prepare=prepareCloth, drive=driveCloth}\n', src['look'])
    assert count == 1, 'Expected exactly one trailing return L'
    return src, {key:hashlib.sha256(data).hexdigest() for key,data in raw.items()}

SUITE = r"""
local src,mode=...
local env={assert=assert,error=error,ipairs=ipairs,next=next,pairs=pairs,pcall=pcall,
 math=math,string=string,table=table,type=type,select=select,tostring=tostring,
 tonumber=tonumber,coroutine=coroutine,rawget=rawget,rawset=rawset,setmetatable=setmetatable}
local modules={}
function env.require(name)
 if not modules[name] then
  modules[name]=assert(load(assert(src[name]),'@'..name..'.lua','t',env))()
 end
 return modules[name]
end
local L=env.require('look')
assert(type(L.prepare)=='function' and type(L.drive)=='function')
local sqrt,sin,cos,abs,min,max=math.sqrt,math.sin,math.cos,math.abs,math.min,math.max
local function clamp(x,l,h)return max(l,min(h,x))end
local function V(x,y,z)return {kind='Vector3',x=x,y=y,z=z} end
local function Q(x,y,z,w)return {kind='Quaternion',x=x,y=y,z=z,w=w} end
local function I()return Q(0,0,0,1)end
local function add(a,b)return V(a.x+b.x,a.y+b.y,a.z+b.z)end
local function sub(a,b)return V(a.x-b.x,a.y-b.y,a.z-b.z)end
local function dot(a,b)return a.x*b.x+a.y*b.y+a.z*b.z+(a.w or 0)*(b.w or 0)end
local function scale(a,s)
 if a.w then return Q(a.x*s,a.y*s,a.z*s,a.w*s) end
 return V(a.x*s,a.y*s,a.z*s)
end
local function mag(a)return sqrt(dot(a,a))end
local function unit(a)
 local m=mag(a)
 if m<1e-10 then return a.w and I() or V(0,0,0) end
 return scale(a,1/m)
end
local function dist(a,b)return mag(sub(a,b))end
local function inv(a)return scale(Q(-a.x,-a.y,-a.z,a.w),1/dot(a,a))end
local function product(a,b)
 if type(b)=='number' then return scale(a,b) end
 if type(a)=='number' then return scale(b,a) end
 if not b.w then
  local t=product(product(a,Q(b.x,b.y,b.z,0)),inv(a))
  return V(t.x,t.y,t.z)
 end
 return Q(a.w*b.x+a.x*b.w+a.y*b.z-a.z*b.y,
  a.w*b.y-a.x*b.z+a.y*b.w+a.z*b.x,
  a.w*b.z+a.x*b.y-a.y*b.x+a.z*b.w,
  a.w*b.w-a.x*b.x-a.y*b.y-a.z*b.z)
end
local function angle(a,b)
 local d=dot(unit(a),unit(b))
 if a.w then return math.deg(2*math.acos(clamp(abs(d),0,1))) end
 return math.deg(math.acos(clamp(d,-1,1)))
end
local function slerp(a,b,t)
 t=clamp(t,0,1)
 a,b=unit(a),unit(b)
 local d=dot(a,b)
 if d<0 then b=scale(b,-1);d=-d end
 local u,v=1-t,t
 if d<.99999 then
  local theta=math.acos(clamp(d,-1,1))
  u=sin(theta*(1-t))/sin(theta);v=sin(theta*t)/sin(theta)
 end
 return unit(Q(a.x*u+b.x*v,a.y*u+b.y*v,a.z*u+b.z*v,a.w*u+b.w*v))
end
local function cross(a,b)
 return V(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x)
end
local function fromTo(a,b)
 assert(mag(a)>1e-10 and mag(b)>1e-10,'degenerate FromToRotation')
 local u,v=unit(a),unit(b)
 local d=clamp(dot(u,v),-1,1)
 if d>1-1e-12 then return I() end
 if d< -1+1e-12 then
  local axis=unit(cross(u,abs(u.x)<.8 and V(1,0,0) or V(0,1,0)))
  return Q(axis.x,axis.y,axis.z,0)
 end
 local c=cross(u,v)
 return unit(Q(c.x,c.y,c.z,1+d))
end
local single=mode=='right_b_root'
local rootName,tipName='RightClothSkirtB01','RightClothSkirtB02'
local fromToCalls,anchorShift,rootSwing,hemTravel=0,0,0,0
local neutralTip
local function rotX(rad)return Q(sin(rad/2),0,0,cos(rad/2))end
-- Analytical, independent reference for the expected trajectories.
local function rotateX(v,t)return V(v.x,cos(t)*v.y-sin(t)*v.z,sin(t)*v.y+cos(t)*v.z)end
local function lengthXZ(v)return sqrt(v.x*v.x+v.z*v.z)end
local g={}
local notes={}
local ctx={game=g,log=function(s)notes[#notes+1]=s end}
local classes={Vector3={kind='Vector3'},Quaternion={kind='Quaternion'}}
function g.find(ns,n)assert(ns=='UnityEngine',ns);return assert(classes[n],n)end
function g.new(o,sig,...)
 assert(#sig==select('#',...))
 if o.kind=='Vector3' then return V(...) end
 assert(o.kind=='Quaternion');return Q(...)
end
local writers,accessErrors={},{}
local function guard(ok,why)
 if not ok then accessErrors[#accessErrors+1]=why;error(why,0) end
end
function g.invoke(o,m,sig,...)
 guard(o and #sig==select('#',...),'bad args '..m)
 local a,b,c=...
 if m=='get_localPosition' then return assert(o.p) end
 if m=='get_localRotation' then return assert(o.q) end
 if m=='set_localPosition' or m=='set_localRotation' then
  guard(o.garment,'wrote non-garment transform '..o.name)
  guard(type(a)=='table' and mag(a)>=0 and mag(a)<10,'nonfinite transform '..o.name)
  if single then
   guard(o.name~=tipName,'unskinned tip was written')
  end
  writers[o.name]=true
  if m=='set_localPosition' then
   guard(a.kind=='Vector3','expected Vector3');o.p=a
  else
   guard(a.kind=='Quaternion' and abs(mag(a)-1)<1e-5,'invalid quaternion');o.q=a
  end
  return
 end
 if m=='op_Addition' then return add(a,b) end
 if m=='op_Subtraction' then return sub(a,b) end
 if m=='op_Multiply' then return product(a,b) end
 if m=='Dot' then return dot(a,b) end
 if m=='Angle' then return angle(a,b) end
 if m=='Inverse' then return inv(a) end
 if m=='FromToRotation' then
  guard(o==classes.Quaternion and sig[1]=='UnityEngine.Vector3' and sig[2]=='UnityEngine.Vector3','bad FromToRotation signature')
  fromToCalls=fromToCalls+1
  return fromTo(a,b)
 end
 if m=='Slerp' then return slerp(a,b,c) end
 if m=='get_normalized' then return unit(o) end
 if m=='get_magnitude' then return mag(o) end
 if m=='Distance' then return dist(a,b) end
 if m=='get_identity' then return I() end
 guard(false,'unexpected mock call '..m)
end
local nodes,garments={},{}
local function joint(n,p,pos,garment,used)
 assert(not nodes[n],n)
 local tr={name=n,p=pos,q=I(),garment=garment}
 local item={name=n,t=tr,parent=p and assert(nodes[p],p),used=used~=false,p0=pos,q0=tr.q}
 nodes[n]=item;if garment then garments[#garments+1]=item end
 return item
end
local sides={'Left','Right'}
local cols={'Front','Back','Side','Down'}
local skirtRows={'A','B','C'}
local function sock(side,col,i)return side..'Stocking'..col..string.format('%02d',i)end
local function skirt(side,row,i)return side..'ClothSkirt'..row..string.format('%02d',i)end
joint('Hips',nil,V(0,0,0))
joint('LowerBack','Hips',V(0,.1,0))
for _,side in ipairs(sides) do
 local sign=side=='Left' and -1 or 1
 local up,leg,foot=side..'UpLeg',side..'Leg',side..'Foot'
 joint(up,'Hips',V(.105*sign,-.04,0),false,false)
 joint(leg,up,V(0,-.44,0))
 joint(foot,leg,V(0,-.42,0))
 local offsets={Front=V(0,0,.038),Back=V(0,0,-.038),Side=V(sign*.038,0,0),Down=V(-sign*.038,0,0)}
 for _,col in ipairs(cols) do
  for i=0,13 do
   local y=i<=5 and (-.10-.34*i/5) or (-.44-.42*(i-5)/8)
   -- Probe both sides of the ±0.30 padding limit. Preserve the existing
   -- end points, the knee-centre band and the rigid rows at both ends.
   if i==3 or i==7 then
    local x=mode=='knees' and .301 or (mode=='both' and .225 or .25)
    y=-.44+(i==3 and 1 or -1)*.42*x
   end
   joint(sock(side,col,i),up,add(V(0,y,0),offsets[col]),true)
  end
 end
 for ix,row in ipairs(skirtRows) do
  local rootOnly=single and side=='Right' and row=='B'
  -- Offset the rear panel so a backwards thigh swing actually engages it.
  local bearing=rootOnly and -.53 or (ix-2)*.81
  local outward=V(sign*cos(bearing),0,sin(bearing))
  local upper=skirt(side,row,1)
  local a=joint(upper,'Hips',add(scale(outward,.19),V(0,-.08,0)),true,true)
  if rootOnly then
   a.q0=Q(0,sin(.11),0,cos(.11));a.t.q=a.q0
  end
  local localOut=product(inv(a.q0),outward)
  joint(skirt(side,row,2),upper,add(scale(localOut,.049),V(0,-.15,0)),true,not rootOnly)
 end
end
assert(#garments==124)
if single then
 assert(nodes[rootName].used and not nodes[tipName].used and nodes[tipName].parent==nodes[rootName])
end
local S={quat=g.find('UnityEngine','Quaternion'),vec=classes.Vector3}
L.prepare(ctx,S,nodes)
local maxAnkle,maxCuff,maxDrift,maxTwist,minSkirt=0,0,0,0,math.huge
local samples,cycles=0,0
local baseline,initialOffset,shinError,shinAngle,kneeRadius={},0,0,0,0
local minPad,maxPad,pitch,worst={},{},{},{}
local centerLimits={Front={.012,.016},Back={.019,.021},Side={.010,.012},Down={.010,.012}}
local standingPad,waistRest={},{}
local minWaist,maxWaist,waistDrift,waistY=math.huge,0,0,0
local outsideError,radialError,projections=0,0,0
local function checkColumn(side,col,leg,foot,thigh,knee)
 local hip=nodes[side..'UpLeg']
 local down=unit(foot.p0)
 local prevP,prevQ
 for i=0,13 do
  local n=nodes[sock(side,col,i)]
  local offset=sub(n.p0,leg.p0)
  local along=dot(offset,down)
  local fraction=along/mag(foot.p0)
  -- Remove the band's instantaneous rotation before measuring its padding.
  -- This oracle does not need the implementation's blend curve or constants.
  local deltaQ=product(n.t.q,inv(n.q0))
  local localOffset=product(inv(deltaQ),sub(n.t.p,leg.p0))
  local change=sub(localOffset,offset)
  local normal=unit(sub(offset,scale(down,along)))
  local pad=dot(change,normal)
  radialError=max(radialError,mag(sub(change,scale(normal,pad))))
  if samples==1 then standingPad[n]=pad end
  kneeRadius=max(kneeRadius,abs(pad-standingPad[n]))
  assert(pad>=-.00001 and pad<.021,n.name..' padding out of range '..pad)
  if i==5 then
   local limits=centerLimits[col]
   assert(pad>=limits[1]-.00005 and pad<=limits[2]+.00005,n.name..' centre padding '..pad)
   minPad[col]=min(minPad[col] or math.huge,pad)
   maxPad[col]=max(maxPad[col] or 0,pad)
  elseif abs(fraction)>.30 then
   outsideError=max(outsideError,mag(change))
  elseif i==4 or i==6 then
   assert(pad>0,n.name..' missing padding inside knee band')
  end
  if fraction<=-.24 then assert(angle(deltaQ,I())<.001,n.name..' thigh rotation') end
  if fraction>=.24 then assert(angle(deltaQ,rotX(knee))<.001,n.name..' shin rotation') end
  -- In this fixture Hips is world-aligned. Project each world-space edge
  -- on the average orientation of its endpoints, not on a fixed world Y.
  local wp=add(hip.t.p,rotateX(n.t.p,thigh))
  local wq=product(hip.t.q,n.t.q)
  if prevP then
   local mid=slerp(prevQ,wq,.5)
   local advance=dot(sub(wp,prevP),product(mid,down))
   projections=projections+1
   if not pitch[col] or advance<pitch[col] then
    pitch[col]=advance
    worst[col]=string.format('%s %02d-%02d at %.1f deg, frame %d',side,i-1,i,math.deg(knee),samples)
   end
   assert(advance>0,'folded column '..col..' '..worst[col]..' projection '..advance)
  end
  prevP,prevQ=wp,wq
 end
end
local function pose(side,thigh,knee)
 nodes[side..'UpLeg'].t.q=rotX(thigh)
 nodes[side..'Leg'].t.q=rotX(knee)
end
local function sample(side,thigh,knee)
 local leg,foot=nodes[side..'Leg'],nodes[side..'Foot']
 local ankle=add(leg.p0,rotateX(foot.p0,knee))
 local expectedStraight=add(leg.p0,foot.p0)
 for _,col in ipairs(cols) do
  local tip=nodes[sock(side,col,13)]
  local cuff=nodes[sock(side,col,0)]
  local gap=abs(dist(ankle,tip.t.p)-dist(expectedStraight,tip.p0))
  maxAnkle=max(maxAnkle,gap)
  -- All six lower rows retain their original unpadded rigid transforms.
  for i=8,13 do
   local r=nodes[sock(side,col,i)]
   local expected=add(leg.p0,rotateX(sub(r.p0,leg.p0),knee))
   shinError=max(shinError,dist(r.t.p,expected))
   shinAngle=max(shinAngle,angle(r.t.q,rotX(knee)))
  end
  checkColumn(side,col,leg,foot,thigh,knee)
  local cuffExpected=rotateX(cuff.p0,thigh)
  maxCuff=max(maxCuff,dist(rotateX(cuff.t.p,thigh),cuffExpected))
 end
 for _,row in ipairs(skirtRows) do
  local a,b=nodes[skirt(side,row,1)],nodes[skirt(side,row,2)]
  local rootShift=sub(a.t.p,a.p0)
  local outward=unit(V(a.p0.x,0,a.p0.z))
  local amount=dot(rootShift,outward)
  minWaist,maxWaist=min(minWaist,amount),max(maxWaist,amount)
  waistY=max(waistY,abs(rootShift.y))
  assert(amount>=.00595 and amount<=.01205,a.name..' waistband padding '..amount)
  assert(mag(sub(rootShift,scale(outward,amount)))<.00001,a.name..' waistband not radial')
  if samples==1 then waistRest[a]=a.t.p end
  waistDrift=max(waistDrift,dist(a.t.p,waistRest[a]))
  if b.used then assert(angle(a.t.q,a.q0)<.001,'dual-bone root rotated') end
  local top=a.t.p
  local tip=add(top,product(a.t.q,b.t.p))
  local original=add(a.p0,product(a.q0,b.p0))
  if not b.used then
   assert(single and a.name==rootName and b.name==tipName)
   anchorShift=max(anchorShift,dist(top,waistRest[a]))
   assert(dist(b.t.p,b.p0)<.00001 and angle(b.t.q,b.q0)<.001,'unskinned tip local pose changed')
   assert(abs(dist(tip,top)-mag(b.p0))<.00001,'root-only panel length changed')
   neutralTip=neutralTip or tip
   hemTravel=max(hemTravel,dist(tip,neutralTip))
   if baseline[a] then rootSwing=max(rootSwing,angle(a.t.q,baseline[a].q)) end
  end
  minSkirt=min(minSkirt,lengthXZ(tip)-lengthXZ(original))
 end
end
local function step(lt,lk,rt,rk)
 pose('Left',lt,lk);pose('Right',rt,rk)
 L.drive(g,S);samples=samples+1
 sample('Left',lt,lk);sample('Right',rt,rk)
 if lt==0 and lk==0 and rt==0 and rk==0 then
  for _,n in ipairs(garments) do
   if samples==1 then
    -- The driven skirt has deliberate standing clearance. Keep this value
    -- separate from the change between subsequent returns to neutral.
    baseline[n]={p=n.t.p,q=n.t.q}
    if n.name:find('ClothSkirt',1,true) then
     initialOffset=max(initialOffset,dist(n.t.p,n.p0))
    else
     assert(angle(n.t.q,n.q0)<.001,'sock rotated while standing')
    end
   end
   maxDrift=max(maxDrift,dist(n.t.p,baseline[n].p))
   maxTwist=max(maxTwist,angle(n.t.q,baseline[n].q))
  end
 end
end
step(0,0,0,0)
for cycle=1,4 do
 for f=1,40 do
  local t=math.rad(min(f,40-f)/20)
  local lt,lk,rt,rk=-55*t,100*t,-43*t,96*t
  if mode=='left' then rt,rk=0,0
  elseif mode=='right' then lt,lk=0,0;rk=100*t
  elseif mode=='knees' then lt,rt=0,0;rk=100*t
  elseif single then lt,lk,rt,rk=0,0,50*t,100*t end
  step(lt,lk,rt,rk)
 end
 cycles=cycles+1
end
local driven=0
for _ in pairs(writers)do driven=driven+1 end
assert(#accessErrors==0,table.concat(accessErrors,','))
assert(driven>0,'no garment writes')
assert(maxAnkle<.0001,'ankle gap changed (m) '..maxAnkle)
assert(shinError<.0001 and shinAngle<.001,'shin mismatch '..shinError..' m, '..shinAngle..' deg')
assert(kneeRadius<.00001,'knee padding changed during flexion '..kneeRadius)
assert(outsideError<.00001 and radialError<.00001,'non-radial or out-of-band padding')
assert(waistY<.00001 and waistDrift<.00001,'waistband drift or vertical offset')
assert(projections==samples*2*4*13,'incomplete column sampling')
assert(maxCuff<.0001,'stocking cuff left thigh (m) '..maxCuff)
assert(minSkirt>=-.0001,'skirt hem moved inward (m) '..minSkirt)
assert(maxDrift<.00001 and maxTwist<.001,'neutral drift '..maxDrift..' m, '..maxTwist..' deg')
if single then
 assert(writers[rootName] and not writers[tipName] and fromToCalls==samples,'incorrect single-bone dispatch')
 assert(rootSwing>.1 and hemTravel>.001,'rear panel did not follow thigh')
end
local stats={garmentNodes=#garments,updated=driven,samples=samples,cycles=cycles,
 standingSkirtOffsetM=initialOffset,maxLowerSockErrorM=shinError,maxLowerSockAngleDeg=shinAngle,maxKneeRadiusDeltaM=kneeRadius,
 maxAnkleGapDeltaM=maxAnkle,maxCuffDeltaM=maxCuff,minHemRadiusDeltaM=minSkirt,
 maxNeutralPositionDriftM=maxDrift,maxNeutralRotationDriftDeg=maxTwist}
stats.minWaistPadM=minWaist;stats.maxWaistPadM=maxWaist
stats.maxWaistVerticalM=waistY;stats.maxWaistDriftM=waistDrift
stats.maxOutsidePadM=outsideError;stats.maxNonradialErrorM=radialError
stats.edgeProjections=projections
for _,col in ipairs(cols)do
 stats[col..'MinPadM']=minPad[col];stats[col..'MaxPadM']=maxPad[col]
 stats[col..'MinProjectionM']=pitch[col];stats[col..'WorstEdge']=worst[col]
end
if single then
 stats.fromToCalls=fromToCalls;stats.maxRootDynamicTranslationM=anchorShift
 stats.maxRootSwingDeg=rootSwing;stats.maxTipTravelM=hemTravel
 stats.tipLocalWritten=writers[tipName] or false
end
return stats
"""

def run():
    src, hashes=load_sources()
    results={}
    for mode in ('left','right','knees','both','right_b_root'):
        lua=LuaRuntime(register_eval=False, register_builtins=False, max_memory=32*1024*1024)
        try:
            results[mode]=dict(lua.execute(SUITE,lua.table_from(src),mode))
        except Exception:
            print("FAILED", mode)
            raise
        print("PASS",mode,results[mode])
    report={'scope':'Offline Lua helper tests against synthetic transform trees only. No rendering, game, or visual verification.',
            'sha256':hashes,'cases':results,'passed':len(results)}
    report_path('Garment.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+'\n',encoding='utf8')
    print(f"{len(results)} synthetic garment checks passed.")

if __name__=='__main__':
    run()
