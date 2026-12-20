"""Synthetic Lua integration test of the independent display, with isolated scene objects."""
from pathlib import Path
from _paths import MOD, report_path
import json, hashlib
here=Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

files={k:(MOD / (k+'.lua')).read_bytes() for k in ('look','mapping','offset')}
suite=r"""
local source,test=...
local modules={}
local env=setmetatable({},{__index=_G})
function env.require(name)
 if not modules[name] then modules[name]=assert(load(assert(source[name]),'@'..name,'t',env))() end
 return modules[name]
end
local L=env.require('look')
local g,S={},{}
local session='520'
local ctx={game=g,setting=function(k,d)if k=='session' then return session end;return d end,log=function()end}
local fast=test:match('^fast_')~=nil
local threshold=fast and 2 or 4
local seen,sourceSeen,firstHide,firstReset,clockReads={},{},nil,nil,0
local idx,frame,acquired,disposed,drawn,hideCount,writes=0,0,0,0,0,0,0
local errors={}
local function check(ok,why)
 if not ok then errors[#errors+1]=why;error(why,0) end
end
local function obj(kind,owner,t)
 idx=idx+1;t=t or {};t.GetInstanceID=idx;t.kind=kind;t.owner=owner;return t
end
local baseName,dressName='pre_1_05_107002','pre_1_05_107004'
local base,room,model,view,pivot,asset
local constraint,sourceItem,sourceRead,readActive,usedArray=nil,nil,0,0,false
local lagError,maxHipError,lagFrames=0,0,0
local function vecError(a,b)
 return math.max(math.abs(a[1]-b[1]),math.abs(a[2]-b[2]),math.abs(a[3]-b[3]))
end
local visibleAt,shownAfter,world=nil,nil,8
local function vec(x,y,z)return {x,y,z}end
local function quat(x,y,z,w)return {x,y,z,w}end
local function node(name,owner,parent)
 local o=obj('GameObject',owner,{get_name=name,get_layer=12,get_activeInHierarchy=true,get_activeSelf=true})
 local t=obj('Transform',owner,{get_gameObject=o,get_parent=parent,get_name=name,children={},
  get_position=vec(0,0,0),get_rotation=quat(0,0,0,1),get_lossyScale=vec(1,1,1)})
 o.get_transform=t
 if parent then parent.children[#parent.children+1]=t end
 return t
end
local clothLost=false
local targets,created,original,readback={},{},{},{}
local assigned,changed,axisReads=0,0,0
local function copy(t)return {table.unpack(t)}end
local function normalize(t)
 local m=0;for _,v in ipairs(t)do m=m+v*v end
 check(m>1e-14,'zero alignment axis')
 for k,v in ipairs(t)do t[k]=v/math.sqrt(m) end
 return t
end
local function fromTo(a,b)
 a,b=normalize(copy(a)),normalize(copy(b))
 local d=a[1]*b[1]+a[2]*b[2]+a[3]*b[3]
 if d<-.999999 then return quat(1,0,0,0) end
 return normalize(quat(a[2]*b[3]-a[3]*b[2],a[3]*b[1]-a[1]*b[3],a[1]*b[2]-a[2]*b[1],1+d))
end
local names={'Hips','LowerBack','Spine','Spine1','Neck','Head',
 'LeftShoulder','LeftArm','LeftForeArm','LeftHand','LeftUpLeg','LeftLeg','LeftFoot',
 'RightShoulder','RightArm','RightForeArm','RightHand','RightUpLeg','RightLeg','RightFoot'}
local parents={0,1,2,3,4,5,4,7,8,9,1,11,12,4,14,15,16,1,18,19}
local function rig(owner,parent)
 local dress=owner~='base'
 local root=node((dress and dressName or baseName)..'(Clone)',owner,parent)
 local o=root.get_gameObject
 o.renderers={};o.joints={};o.byName={}
 local list=dress and {'1_05_cloth_020','1_05_hair_035','1_05_head_032'} or {'1_05_cloth_014','1_05_hair_008','1_05_head_012'}
 local sizes=dress and {5,2,3} or {3,2,3}
 local count,total=dress and 390 or 212,dress and 486 or 444
 -- Keep the transform graph separate from the renderer bone arrays. Several
 -- parents drive wrists and ankles despite having no skinning slots at all.
 -- Reuse placeholder slots, keeping the measured weighted joint counts intact.
 local helpers={[21]='LeftUpLegAdjust',[22]='LeftFrontLegAssist',[23]=dress and 'LeftLegAdjust' or nil}
 local knee=vec(.12,.44,0)
 local origins={LeftLeg=knee,LeftLegAdjust=knee,LeftUpLegAdjust=vec(.12,.68,0),LeftFrontLegAssist=vec(.12,.61,.05)}
 local extraParents={}
 local ix=24
 for _,side in ipairs({'Left','Right'}) do
  local up=side=='Left' and 11 or 18
  local x=side=='Left' and .12 or -.12
  origins[side..'UpLeg']=vec(x,.89,0)
  origins[side..'Leg']=vec(x,.44,0)
  origins[side..'Foot']=vec(x,-.01,0)
  for _,suffix in ipairs({'Leg','LegTwist01','LegTwist02','LegTwist03','UpLegTwist02','UpLegTwist03',
    'BackLegAssist','FrontLegAssist','BackAboveLegAssist','FrontAboveLegAssist','BackBelowLegAssist','FrontBelowLegAssist'}) do
   local n=side..suffix
   targets[n]=true
   if suffix~='Leg' and n~='LeftFrontLegAssist' then
    helpers[ix]=n
    local upper=suffix:find('UpLeg') or suffix:find('Above')
    extraParents[ix]=upper and up or up+1
    origins[n]=vec(x,upper and .61 or .33,suffix:find('Assist') and (suffix:find('Back') and -.05 or .05) or 0)
    ix=ix+1
   end
  end
 end
 local wears={}
 if dress then
  local index=130
  for _,side in ipairs({'Left','Right'}) do
   local up=side=='Left' and 11 or 18
   for _,row in ipairs({'Front','Back','Side','Down'}) do
    for rank=0,13 do
     wears[index]={name=side..'Stocking'..row..string.format('%02d',rank),parent=up,pos=vec(.04,-.45-(rank-5)*.05,0)}
     index=index+1
    end
   end
   for _,sector in ipairs({'A','B','C'}) do
    wears[index]={name=side..'ClothSkirt'..sector..'01',parent=1,pos=vec(.10,.1,.1)}
    wears[index+1]={name=side..'ClothSkirt'..sector..'02',parent=index,pos=vec(.01,-.13,.01)}
    index=index+2
   end
  end
 end
 local weighted,twists={},{}
 for j=1,count+(dress and 6 or 8) do
  local original=(wears[j] and wears[j].name) or names[j] or helpers[j] or (j<=125 and 'Finger'..j..(j%2==0 and '_L' or '_R') or (dress and 'Dress' or 'Gear')..j)
  local n=original
  if owner=='view' and test=='unmatched' then n='Hair_'..j end
  local p=(wears[j] and wears[j].parent) or parents[j] or extraParents[j] or (helpers[j] and 11) or (j%2==0 and 10 or 17)
  if owner=='view' and test=='broken_chain' and n=='LeftForeArm' then p=7 end
  local t=node(n,owner,o.joints[p] or root)
  o.joints[j]=t;o.byName[n]=t
  t.get_localRotation=quat(0,0,0,1)
  t.get_localPosition=wears[j] and wears[j].pos or vec(0,0,0)
  if n=='LowerBack' then t.get_localPosition=vec(0,.1,0) end
  if n=='LeftLeg' or n=='RightLeg' or n=='LeftFoot' or n=='RightFoot' then t.get_localPosition=vec(0,-.45,0) end
  if test=='bad_sock' and n=='RightStockingFront13' then t.get_localPosition=vec(0,-.05,0) end
  if test=='bad_skirt' and n=='LeftClothSkirtC02' then t.get_parent=nil; t.get_name='NotTheSkirt' end
  local pos=origins[original]
  if pos then
   t.get_position=vec(pos[1],pos[2],pos[3])
   -- Inverse bind transform for a translation in this identity-oriented rig.
   t.bindText=string.format('1 0 0 %.7f 0 1 0 %.7f 0 0 1 %.7f 0 0 0 1',-pos[1],-pos[2],-pos[3])
  end
  local unweighted=original:match('Arm$') or original:match('UpLeg$') or
   (not dress and (original=='LeftLeg' or original=='RightLeg'))
  if not unweighted then weighted[#weighted+1]=t end
  if original=='LeftLegTwist03' or original=='RightLegTwist03' then twists[#twists+1]=#weighted end
 end
 if owner=='view' and test=='duplicate_name' then node('LeftForeArm',owner,o.byName.LeftArm) end
 assert(#weighted==count)
 local parts,slot={},0
 for k,n in ipairs(list)do
  local part={partName=n,renderers={}};parts[k]=part
  for i=1,sizes[k] do
   local rgo=node('Part'..k..'_'..i,owner,root).get_gameObject
   local mesh=obj('Mesh',owner,{get_bindposes={}})
   local r=obj('SkinnedMeshRenderer',owner,{get_enabled=true,get_gameObject=rgo,get_sharedMesh=mesh,
    get_forceRenderingOff=false,get_isVisible=true,get_bones={},group=k})
   local m=math.floor(total/(dress and 10 or 8))
   if #o.renderers==0 then m=total-((dress and 10 or 8)-1)*m end
   for b=1,m do
    -- Keep both Twist03 bones in renderer 1 and repeat them in renderer 2.
    -- Move the displaced slots into spare repeats to preserve 390 distinct bones.
    local ix=(slot%count)+1
    if dress and #o.renderers==1 and b<=2 then ix=twists[b] end
    if dress and slot>=count then
     ix=97+slot-count
     if slot==count+2 or slot==count+3 then ix=55+slot-count-2 end
     if test=='sleeve_shared' and slot<count+2 then
      local pick=slot==count and 'LeftLeg' or 'RightLeg'
      for index,t in ipairs(weighted) do if t.get_name==pick then ix=index;break end end
      targets[pick]=nil
     end
    end
    r.get_bones[b]=weighted[ix]
    mesh.get_bindposes[b]={ToString=weighted[ix].bindText or '1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1'}
    slot=slot+1
   end
   part.renderers[i]={renderer=r};o.renderers[#o.renderers+1]=r
  end
 end
 local used,unique={},0
 for _,r in ipairs(o.renderers)do
  for _,t in ipairs(r.get_bones)do
   if not used[t] then used[t]=true;unique=unique+1 end
  end
 end
 assert(slot==total and unique==count)
 if not (owner=='view' and test=='unmatched') then
  for _,side in ipairs({'Left','Right'}) do
   for _,joint in ipairs({'Arm','ForeArm','UpLeg'}) do assert(not used[o.byName[side..joint]]) end
   assert((used[o.byName[side..'Leg']]==true)==dress)
   assert(used[o.byName[side..'Hand']] and used[o.byName[side..'Foot']])
  end
 end
 local a=obj('BiologyAvatar',owner,{get_partModel={},data={part={avatarPartMap={get_luaList=parts}}},get_enabled=true})
 o.avatar=a
 o.components={Collider={obj('Collider',owner,{get_enabled=true})},Behaviour={a,obj('Animator',owner,{get_enabled=true})},Renderer=o.renderers,Rigidbody={}}
 if owner=='view' then
  if test=='rigid' then o.components.Rigidbody[1]=obj('Rigidbody',owner) end
  if test=='cross' then o.renderers[1].get_bones[1]=base.joints[1] end
  if test=='poses' then o.renderers[1].get_sharedMesh.get_bindposes[1].ToString='malformed' end
  if test=='mesh' then o.renderers[1].get_sharedMesh=nil end
  if test=='duplicate' then o.joints[2].GetInstanceID=o.joints[1].GetInstanceID end
  if test=='overlap' then o.joints[1].GetInstanceID=base.joints[1].GetInstanceID end
  if test=='missing' then parts[1].partName='other' end
 end
 for _,r in ipairs(o.renderers)do original[r]=copy(r.get_bones) end
 return o
end
function g.find(ns,k)
 if k=='Time' and test=='fast_no_clock' then return nil end
 if k=='PositionConstraint' or k=='ConstraintSource' then
  check(ns=='UnityEngine.Animations','wrong constraint namespace')
 end
 return {kind=k}
end
function g.reflection_type(c)return c end
function g.get(o,k)return o[k]end
function g.methods(o)
 if test=='no_dispose' and o.kind=='AssetHandle' then return {} end
 return {{name='Dispose',params={}},{name='LoadAssetAsync',params={'System.String','System.Type','YooAsset.LoadPriority'}},
 {name='GetData',params={'System.Int32'}},{name='GetModelPath',params={'System.Int32','System.Int32'}}}
end
function g.new(o,sig,...)
 if o.kind=='ConstraintSource' then
  check(#sig==0 and not sourceItem,'unexpected ConstraintSource construction')
  if test=='constraint_array' then error('no default value constructor') end
  sourceItem=obj('ConstraintSource','pivot',{})
  return sourceItem
 end
 if o.kind=='GameObject' then
  local name=...
  if name=='MetsaSleeveAxis' or name=='MetsaSleeveTip' then
   check(view~=nil,'sleeve before view')
   local tr=node(name,'view')
   created[tr]=name
   tr.get_localPosition=vec(0,0,0);tr.get_localRotation=quat(0,0,0,1);tr.get_localScale=vec(1,1,1)
   return tr.get_gameObject
  end
  check(not pivot,'unexpected extra root');pivot=node((...),'pivot').get_gameObject;return pivot
 end
 if o.kind=='Vector3' or o.kind=='Quaternion' then return {...} end
 check(false,'unexpected new '..o.kind)
end
local function shown()
 if test=='fast_flash' and visibleAt and frame>visibleAt and frame<visibleAt+4 then return false end
 return visibleAt and frame>=visibleAt and test~='culled' and test~='fast_culled' and pivot.get_activeSelf and view.get_activeSelf and not view.gone
end
local function sourceReady()
 if test=='fast_base_hidden' then return false end
 if test=='fast_base_late' then return visibleAt and frame>=visibleAt+1 or false end
 return true
end
local function expected(r)
 if (test=='fast_sparse' or test=='normal_sparse') and r.group==1 then return r==view.renderers[1] or r==view.renderers[5] end
 if test=='fast_no_head' and r.group==3 then return false end
 return true
end
local function verified()
 -- Multiple calls to get_isVisible during a single tick count as one frame.
 for f=frame-threshold+1,frame do
  for _,r in ipairs(view.renderers)do if expected(r) and not (seen[f] and seen[f][r]) then return false end end
  if fast and not sourceSeen[f] then return false end
 end
 return true
end
function g.invoke(o,m,sig,i,j,k)
 if o.kind=='Time' and (m=='get_realtimeSinceStartupAsDouble' or m=='get_realtimeSinceStartup') then
  clockReads=clockReads+1
  return frame/60+clockReads*(test=='fast_budget' and .0004 or 1e-7)
 end
 if m=='get_bones' then
  local arr=copy(o.get_bones);arr.renderer=o;return arr
 end
 if m=='GetValue' and o.renderer and assigned>0 and o.renderer==view.renderers[1] then readback[i+1]=true end
 if m=='SetValue' then
  check(view and o.renderer==view.renderers[1] and sig[1]=='System.Object' and sig[2]=='System.Int32','foreign bone array write')
  local prev=original[o.renderer][j+1]
  check(prev and targets[prev.get_name] and created[i]=='MetsaSleeveTip' and i.get_parent.get_parent==prev,'wrong bone slot')
  o[j+1]=i;changed=changed+1;return
 end
 if m=='set_bones' then
  check(o==view.renderers[1] and i.renderer==o and sig[1]=='UnityEngine.Transform[]','wrong renderer')
  check(#i==#original[o],'array length changed')
  assigned=assigned+1;o.get_bones=copy(i)
  for k,tr in ipairs(i) do
   local old=original[o][k]
   if targets[old.get_name] then
    local axis=assert(tr.get_parent);local scale=axis.get_localScale
    check(scale[1]<1 and scale[1]>0 and scale[3]==scale[1] and scale[2]==1,'invalid radial scaling')
    check(vecError(tr.get_localPosition,vec(0,0,0))<1e-6,'tip drift')
    check(vecError(tr.get_localRotation,vec(-axis.get_localRotation[1],-axis.get_localRotation[2],-axis.get_localRotation[3]))<1e-6 and tr.get_localRotation[4]==axis.get_localRotation[4],'wrong inverse rotation')
    check(created[tr]=='MetsaSleeveTip' and tr.get_parent.get_parent==old,'incomplete replacement')
   else check(tr==old,'unrelated slot changed') end
  end
  if test=='sleeve_mismatch' then
   for k,tr in ipairs(i) do if created[tr] then o.get_bones[k]=original[o][k];break end end
  end
  return
 end
 if m=='SetParent' then
  check(created[o] and i.owner=='view' and j==false,'modified external hierarchy')
  check((created[o]=='MetsaSleeveAxis' and targets[i.get_name]) or
        (created[o]=='MetsaSleeveTip' and created[i]=='MetsaSleeveAxis'),'wrong sleeve parent')
  o.get_parent=i;i.children[#i.children+1]=o;return
 end
 if m=='InverseTransformPoint' then
  check(o.owner=='view','wrong coordinate space')
  local p=o.get_position;axisReads=axisReads+1
  return vec(i[1]-p[1],i[2]-p[2],i[3]-p[3])
 end
 if m=='FromToRotation' then return fromTo(i,j) end
 if m=='Inverse' then return quat(-i[1],-i[2],-i[3],i[4]) end
 if m=='set_localScale' and o~=pivot.get_transform then check(created[o]~=nil,'scaled existing joint') end
 if m=='CreateInstance' then
  check(o.kind=='Array' and i.kind=='ConstraintSource' and j==1 and not sourceItem,'invalid value-array fallback')
  usedArray=true;sourceItem=obj('ConstraintSource','pivot',{})
  return {sourceItem}
 end
 if m=='get_zero' and o.kind=='Vector3' then return vec(0,0,0) end
 if m=='AddComponent' then
  check(o==pivot and not constraint and i.kind=='PositionConstraint' and sig[1]=='System.Type',
        'constraint may only attach to the independent pivot')
  constraint=obj('PositionConstraint','pivot',{get_sourceCount=0,get_constraintActive=false,get_enabled=true})
  return constraint
 end
 if o==sourceItem and o~=nil then
  if m=='set_sourceTransform' then
   check(sig[1]=='UnityEngine.Transform' and i==base.get_transform,'wrong constraint source')
   o.get_sourceTransform=i;return
  elseif m=='get_sourceTransform' then
   sourceRead=sourceRead+1
   if test=='invalid_source' then return view.get_transform end
   return o.get_sourceTransform
  elseif m=='set_weight' then
   check(i==1,'unexpected source weight');o.get_weight=i;return
  elseif m=='get_weight' then return o.get_weight end
 end
 if o==constraint and o~=nil then
  if m=='set_constraintActive' then
   if i then
    check(o.configured and o.get_weight==1 and o.get_sourceCount==1 and o.get_locked and
          o.get_translationOffset and vecError(o.get_translationOffset,vec(0,0,0))<1e-7,'incomplete constraint')
   else o.configured=true end
   o.get_constraintActive=i;return
  elseif m=='get_constraintActive' then
   readActive=readActive+1;return o.get_constraintActive
  elseif m=='set_weight' then
   check(i==1,'constraint weight');o.get_weight=i;return
  elseif m=='AddSource' then
   check(i==sourceItem and i.get_sourceTransform==base.get_transform and i.get_weight==1 and
         o.get_sourceCount==0 and not o.get_constraintActive,'unexpected source binding')
   o.item=i;o.get_sourceCount=1;return 0
  elseif m=='GetSource' then
   check(i==0 and o.get_sourceCount==1,'bad source index');return o.item
  elseif m=='set_translationOffset' then
   check(vecError(i,vec(0,0,0))<1e-7,'non-zero translation offset')
   o.get_translationOffset=i;return
  elseif m=='set_locked' then o.get_locked=i;return end
 end
 if constraint and constraint.get_constraintActive and o==pivot.get_transform then
  check(m~='SetPositionAndRotation' and m~='set_position' and m~='set_localPosition',
        'script overwrote native pivot translation')
 end
 local function dot(a,b)return a[1]*b[1]+a[2]*b[2]+a[3]*b[3]end
 if m=='get_magnitude' then return math.sqrt(dot(o,o)) end
 if m=='get_normalized' then local n=math.sqrt(dot(o,o));return vec(o[1]/n,o[2]/n,o[3]/n) end
 if m=='op_Subtraction' then return vec(i[1]-j[1],i[2]-j[2],i[3]-j[3])end
 if m=='op_Addition' then return vec(i[1]+j[1],i[2]+j[2],i[3]+j[3])end
 if m=='op_Multiply' and o.kind=='Vector3' then return vec(i[1]*j,i[2]*j,i[3]*j)end
 if m=='op_Multiply' and sig[2]=='UnityEngine.Vector3' then return j end
 if m=='Inverse' or m=='Slerp' then return i end
 if m=='Dot' then return dot(i,j)end
 if m=='Angle' or m=='Distance' then return 0 end
 if m=='get_isReadable' then return false end
 if m=='get_vertexCount' or m=='get_subMeshCount' then return 10 end
 if m=='get_updateWhenOffscreen' then return true end
 if m=='get_sharedMaterial' then return {kind='Material'} end
 if m=='Find' then if room and room.get_name==i then return room end;return end
 if m=='get_CurWorldId' then return world end
 if m=='get_Instance' or m=='get_playerMgr' or m=='get_myPlayerUnit' or m=='get_entity' or m=='get_ControllingHeroEntity' then return {} end
 if m=='get_model' then return model end
 if m=='GetComponentInChildren' then check(i.kind=='BiologyAvatar','wrong avatar');return o.avatar end
 if m=='GetComponentsInChildren' then check(j==true,'inactive children excluded');return assert(o.components[i.kind]) end
 if m=='get_Count' or m=='get_Length' then return #o end
 if m=='get_Item' or m=='GetValue' then return o[i+1] end
 if m=='get_childCount' then return #o.children end
 if m=='GetChild' then return o.children[i+1] end
 if m=='GetType' then return {get_Name=o.kind} end
 if m=='op_Implicit' then return i~=nil and not i.gone end
 if m=='GetData' then check(i==105008,'unexpected unit');return {} end
 if m=='GetModelPath' then return 'Models/'..dressName..'.prefab' end
 if m=='GetAllPackages' then return {{kind='Package'}} end
 if m=='CheckLocationValid' then return true end
 if m=='IsNeedDownloadFromRemote' then return test=='remote' end
 if m=='LoadAssetAsync' then
  check(test~='remote' and test~='no_dispose' and not asset,'unexpected acquisition')
  acquired=acquired+1;asset={get_IsValid=true,get_AssetObject={get_name=test=='wrong_asset' and 'other' or dressName},at=frame+2}
  return asset
 end
 if m=='get_IsDone' then return frame>=o.at end
 if m=='Dispose' then check(o==asset and disposed==0,'unexpected disposal');disposed=disposed+1;return end
 if m=='InstantiateSync' then
  check(o==asset and i==pivot.get_transform and j==false and not pivot.get_activeSelf,'invalid display parent')
  view=rig('view',i);return view
 end
 if m=='Destroy' then
  check(i==pivot or i==view,'destroyed unrelated object')
  if test=='destroy_pending' and i==pivot then i.queued=true;return end
  i.gone=true
  if i==pivot and view then view.gone=true end
  return
 end
 if m=='get_isVisible' and o.owner=='base' then
  if sourceReady() and not o.get_forceRenderingOff then sourceSeen[frame]=true;return true end
  return false
 end
 if m=='get_isVisible' and o.owner=='view' then
  if (clothLost and o.group==1) or not expected(o) then return false end
  if shown() and not o.get_forceRenderingOff then
   drawn=drawn+1;shownAfter=shownAfter or frame
   seen[frame]=seen[frame] or {};seen[frame][o]=true
   return true
  end
  return false
 end
 if m=='SetActive' or m=='SetPositionAndRotation' or m:sub(1,4)=='set_' or m=='Init' or m=='UsePreviewLodLevelByInt' or m=='UpdateAllPart' then
  if o.owner=='base' then
   check(m=='set_forceRenderingOff' and o.kind=='SkinnedMeshRenderer','wrote source bone or other source data')
   if i then
    check(shown() and not clothLost and sourceReady(),'hid source with an unavailable display')
    if hideCount<8 then
     check(verified(),'hid source before consecutive visible frames')
     check(not fast or sourceSeen[frame],'fast handover without checking current base visibility')
     firstHide=firstHide or frame
    else
     check(o==base.renderers[1] and test:match('^reset_'),'unexpected source re-hide')
     firstReset=firstReset or frame
    end
    if (test=='hide_error' or test=='fast_hide_error') and hideCount==2 then error('synthetic hide error') end
    hideCount=hideCount+1
   end
  else check(o.owner=='view' or o.owner=='pivot','unexpected write to '..tostring(o.owner)) end
  if m=='SetActive' then o.get_activeInHierarchy=i;o.get_activeSelf=i;return end
  if m=='SetPositionAndRotation' then o.get_position=i;o.get_rotation=j;writes=writes+1;return end
  if m=='set_rotation' then writes=writes+1 end
  if m=='set_forceRenderingOff' and o.owner=='view' and not i then visibleAt=visibleAt or frame+5 end
  if m:sub(1,4)=='set_' then o['get_'..m:sub(5)]=i;return end
  if m=='Init' then o.get_partModel={} end
  return
 end
 if m=='op_Multiply' then return i end
 if o[m]~=nil then return o[m] end
 if m=='get_sharedMesh' or m=='get_parent' or m=='get_partModel' then return nil end
 check(false,'unknown call '..m)
end
local function run(fn)
 local co=coroutine.create(function()return fn(ctx,S)end)
 for i=1,1300 do
  frame=frame+1
  local ok,msg=coroutine.resume(co)
  if not ok or coroutine.status(co)=='dead' then return ok,msg end
  if test=='cancel' and view then return false,'cancelled' end
  if test=='switch_setup' and view then model={get_name='other'} end
  if test=='fast_model_change' and visibleAt and model==base then model=rig('base') end
  if test=='fast_world_change' and visibleAt then world=9 end
  if test=='fast_session_lost' and shownAfter then session='999' end
 end
 error('coroutine did not finish in time')
end
room=rig('room')
if test=='absent' then room=nil end
local accepted,note=run(L.record)
if test=='absent' then assert(not accepted and acquired==0 and #errors==0);return {accepted=false} end
assert(accepted,note);assert(acquired==0)
room=nil;base=rig('base');model=base
S.fast=fast
if test=='fast_session_change' then session='999' end
if test=='fast_identity' or test=='fast_identity_change' then
 local ok,key=L.canResume(ctx,{world=world,session=session})
 assert(ok and type(key)=='string' and #key>0,'missing resume identity')
 S.identity=key
 if test=='fast_identity_change' then model=rig('base') end
end
local begin=frame
local complete,message=run(L.apply)
local prepared=frame-begin
assert(#errors==0,table.concat(errors,','))
local success=({sleeve_shared=true,teleport=true,gone_display=true,stalled_pivot=true,reset_render=true,disabled_constraint=true,follow=true,native_lag=true,constraint_array=true,stop=true,suspend=true,lost_view=true,destroy_pending=true,world_change=true,cloth_only_loss=true})[test] or false
if ({fast_reload=true,fast_flash=true,fast_base_late=true,fast_sparse=true,normal_sparse=true,fast_budget=true,fast_no_clock=true,fast_identity=true,
 reset_repeat=true,reset_mesh=true,reset_renderer=true,reset_dark=true,reset_unflagged=true})[test] then success=true end
assert(complete==success,'completion '..tostring(complete)..' '..tostring(message))
local driven,lossFrames,resumeAfterClear=0,0,nil
if complete then
 assert(assigned==1 and changed==(test=='sleeve_shared' and 22 or 24) and axisReads==changed*2,'wrong sleeve coverage '..changed)
 for i,side in ipairs({'Left','Right'}) do
  local bone=assert(view.byName[side..'LegTwist03'])
  assert(view.renderers[2].get_bones[i]==bone,'outer twist changed')
  local found=false
  for k,tr in ipairs(original[view.renderers[1]])do
   if tr==bone then
    local proxy=view.renderers[1].get_bones[k]
    assert(created[proxy]=='MetsaSleeveTip' and proxy.get_parent.get_parent==bone,'inner twist proxy missing')
    found=true
   end
  end
  assert(found,'inner twist not present')
 end
 for k in ipairs(original[view.renderers[1]])do assert(readback[k],'missing readback '..k)end
 assert(constraint and constraint.get_constraintActive and constraint.item==sourceItem and sourceRead>0 and readActive>0,'unverified constraint')
 assert(usedArray==(test=='constraint_array'),'unexpected fallback')
 assert(type(message)=='string' and shownAfter==visibleAt and firstHide>=visibleAt+threshold-1)
 if test=='fast_flash' then assert(firstHide>=visibleAt+5,'non-consecutive visibility accepted') end
 if test=='fast_sparse' or test=='normal_sparse' then assert(S.vis==7,'expected clothing 2/5, hair 2/2 and head 3/3') end
 if test=='fast_no_clock' then assert(clockReads==0,'unavailable engine timer was still used') end
 assert(#view.renderers==10 and #base.renderers==8 and hideCount==8)
 assert(view.components.Collider[1].get_enabled==false and view.components.Behaviour[2].get_enabled==false)
 assert(view.avatar.get_enabled==true)
 for _,r in ipairs(base.renderers)do assert(r.get_forceRenderingOff)end
 for _,r in ipairs(view.renderers)do assert(not r.get_forceRenderingOff)end
 driven=#S.links;assert(driven>=65)
 local token=assert(L.ticket(ctx,S))
 if test=='follow' or test=='native_lag' or test=='constraint_array' then
  local lag=test=='native_lag' and .035 or 0
  for f=1,60 do
   frame=frame+1
   base.get_transform.get_position=vec(.035*f,2,3)
   -- The engine has evaluated the constraint before this script tick. A
   -- one-frame-late pivot has a 35 mm offset, without a second script write.
   assert(constraint.get_constraintActive and constraint.item.get_sourceTransform==base.get_transform)
   local rootP=base.get_transform.get_position
   local engineP=lag==0 and rootP or vec(rootP[1]-lag,rootP[2],rootP[3])
   pivot.get_transform.get_position=engineP
   base.get_transform.get_rotation=quat(0,0,math.sin(.01*f),math.cos(.01*f))
   local hipP=vec(rootP[1]+.03*math.sin(f*.2),rootP[2]+.94+.08*math.cos(.12*f),rootP[3]-.04)
   base.byName.Hips.get_position=hipP
   local expected=vec(engineP[1]+hipP[1]-rootP[1],engineP[2]+hipP[2]-rootP[2],engineP[3]+hipP[3]-rootP[3])
   for j,name in ipairs(names) do
    local angle=.03*f+.02*j
    base.byName[name].get_rotation=quat(math.sin(angle),0,0,math.cos(angle))
   end
   local count=writes
   assert(L.check(ctx,S,1/60)==true)
   assert(writes==count+driven+1)
   assert(vecError(pivot.get_transform.get_position,engineP)<1e-6,'pivot translation changed')
   assert(pivot.get_transform.get_rotation==base.get_transform.get_rotation)
   local result=view.byName.Hips.get_position
   maxHipError=math.max(maxHipError,vecError(result,expected))
   lagError=math.max(lagError,math.abs(hipP[1]-result[1]-lag))
   lagFrames=lagFrames+1
   assert(maxHipError<1e-6 and lagError<1e-6,'hip translation lost or applied twice')
   for _,name in ipairs(names) do
    assert(view.byName[name].get_rotation==base.byName[name].get_rotation,'missing motion '..name..' at frame '..f)
   end
  end
 elseif test=='teleport' then
  base.get_transform.get_position=vec(0,0,0)
  pivot.get_transform.get_position=vec(0,0,0)
  assert(L.check(ctx,S,1/60))
  base.get_transform.get_position=vec(10,4,0)
  base.byName.Hips.get_position=vec(10,5,0)
  pivot.get_transform.get_position=vec(10,4,0)
  for n=1,28 do assert(L.check(ctx,S,1/60)) end
  assert(S.watch and not S.watch.recheck and not S.noWatch)
 elseif test=='gone_display' then
  local w=writes
  pivot.gone=true;view.gone=true
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and pause and writes==w)
 elseif test=='stalled_pivot' then
  base.get_transform.get_position=vec(14,0,3)
  for n=1,4 do assert(L.check(ctx,S,1/60)) end
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and pause)
 elseif test:match('^reset_') then
  local originalRenderer=base.renderers[1]
  local owner,display=S.anchor,S.object
  local function poll()
   for n=1,12 do
    frame=frame+1
    local ok,why,pause=L.check(ctx,S,1/60)
    if not ok then assert(pause,'unsafe reset should suspend');return false end
    if originalRenderer.get_forceRenderingOff then return true end
   end
   error('source reset ignored for 12 ticks')
  end
  if test=='reset_mesh' then
   originalRenderer.get_sharedMesh=obj('Mesh','base')
  elseif test=='reset_renderer' or test=='reset_unflagged' then
   -- Swap the renderer, keeping its mesh and leaving the old instance alive.
   local replacement={}
   for k,v in pairs(originalRenderer) do replacement[k]=v end
   obj('SkinnedMeshRenderer','base',replacement)
   replacement.get_forceRenderingOff=false
   base.renderers[1]=replacement
   base.avatar.data.part.avatarPartMap.get_luaList[1].renderers[1].renderer=replacement
  elseif test=='reset_dark' then clothLost=true end
  if test~='reset_unflagged' then originalRenderer.get_forceRenderingOff=false end
  if test=='reset_render' or test=='reset_repeat' then
   assert(poll() and hideCount==9 and #S.hidden==8,'same-instance flag reset rebuilt the display')
   assert(owner==S.anchor and display==S.object and acquired==1 and disposed==0)
   if test=='reset_repeat' then
    originalRenderer.get_forceRenderingOff=false
    assert(poll() and hideCount==10 and #S.hidden==8,'second reset failed')
    originalRenderer.get_forceRenderingOff=false
    assert(not poll() and hideCount==10,'repeated flag conflict did not suspend')
   end
  elseif test=='reset_unflagged' then
   -- The new renderer becomes visible while the stale object still reports hidden.
   for i=1,36 do
    frame=frame+1
    local ok,why,pause=L.check(ctx,S,1/60)
    if not ok then assert(pause);lossFrames=i;break end
   end
   assert(lossFrames>0 and hideCount==8,'renderer changed without resetting stale flag')
  else
   assert(not poll() and hideCount==8,'unsafe renderer change was re-hidden')
  end
 elseif test=='disabled_constraint' then
  constraint.get_constraintActive=false
  for n=1,11 do assert(L.check(ctx,S,1/60)) end
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and pause)
 elseif test=='world_change' then
  local before=writes
  world=9;frame=frame+1
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and writes==before,'continued driving same model after a world change')
  assert(L.canResume(ctx,token)=='different')
  S.suspended=pause
 elseif test=='cloth_only_loss' then
  clothLost=true
  local visible=0
  for _,r in ipairs(view.renderers) do
   if g.invoke(r,'get_isVisible',{}) then visible=visible+1;assert(r.group~=1) end
  end
  assert(visible==5,'hair and head must remain visible')
  for i=1,72 do
   frame=frame+1
   local ok,why,pause=L.check(ctx,S,1/60)
   if ok==false then lossFrames=i;S.suspended=pause;break end
  end
  assert(lossFrames>0 and lossFrames<=72,'clothing disappeared but original was not requested back')
 elseif test=='suspend' then
  model={get_name='other'}
  local w=writes
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and pause and writes==w)
  assert(not L.canResume(ctx,token));model=base
  world=9;assert(L.canResume(ctx,token)=='different');world=8
  resumeAfterClear=token;S.suspended=true
 elseif test=='lost_view' then
  view.renderers[1].get_sharedMesh=nil
  for i=1,11 do assert(L.check(ctx,S,1/60)) end
  local ok,why,pause=L.check(ctx,S,1/60)
  assert(ok==false and pause)
 end
elseif test=='sleeve_mismatch' then
 assert(assigned==1 and hideCount==0,'bad sleeve readback was not rejected')
elseif test=='invalid_source' then
 assert(constraint and sourceRead>0 and hideCount==0 and drawn==0,'bad source must reject before hiding')
elseif test=='hide_error' or test=='fast_hide_error' then assert(hideCount==2)
elseif test=='fast_base_hidden' then assert(shownAfter and hideCount==0,'must prepare but not hide while source is off screen')
elseif test=='fast_culled' then assert(visibleAt and not shownAfter and hideCount==0)
elseif test=='fast_session_change' or test=='fast_identity_change' then assert(acquired==0 and hideCount==0)
elseif test=='fast_no_head' or test=='fast_session_lost' then assert(shownAfter and hideCount==0)
elseif test=='fast_world_change' or test=='fast_model_change' then assert(visibleAt and hideCount==0)
else assert(hideCount==0) end
local clean,why,status=L.clear(ctx,S)
if test=='destroy_pending' then
 assert(not clean and status=='pending' and pivot.queued and disposed==0)
 pivot.gone=true;view.gone=true
 clean=L.clear(ctx,S)
end
assert(clean,why)
if resumeAfterClear then assert(L.canResume(ctx,resumeAfterClear)) end
assert(L.clear(ctx,S)==true,'cleanup not idempotent')
for _,r in ipairs(base.renderers) do assert(not r.get_forceRenderingOff,'source was not restored')end
assert(not pivot or pivot.gone)
assert(not view or view.gone)
assert(acquired==disposed)
for r,before in pairs(original)do
 if r.owner=='base' then assert(not r.get_forceRenderingOff,'left old renderer hidden') end
 if not view or r~=view.renderers[1] then
  assert(#r.get_bones==#before)
  for k,tr in ipairs(before)do assert(r.get_bones[k]==tr,'source or unrelated bone was changed')end
 end
end
for tr in pairs(created)do
 local ancestor=tr
 for i=1,24 do if not ancestor or ancestor==pivot.get_transform then break end;ancestor=ancestor.get_parent end
 assert(ancestor==pivot.get_transform and pivot.gone,'orphaned temporary sleeve node')
end
assert(#errors==0,table.concat(errors,','))
local summary={active=complete,sleeveChanges=changed,driven=driven,clothingLossFrames=lossFrames,hidden=hideCount,restored=8,acquired=acquired,disposed=disposed,frames=frame}
summary.fast=fast;summary.prepareFrames=prepared
summary.firstVisibleFrame=shownAfter and shownAfter-begin
summary.firstHideFrame=firstHide and firstHide-begin
summary.firstRepairTicks=firstReset and firstReset-begin-prepared
if test=='reset_unflagged' then summary.rendererLossTicks=lossFrames;summary.clothingLossFrames=0 end
if lagFrames>0 then
 summary.motionFrames=lagFrames;summary.nativeLagM=test=='native_lag' and .035 or 0
 summary.maxHipErrorM=maxHipError;summary.maxLagErrorM=lagError;summary.sourceArrayFallback=usedArray
end
return summary
"""
cases="""sleeve_mismatch sleeve_shared teleport gone_display stalled_pivot reset_render disabled_constraint follow native_lag invalid_source constraint_array stop bad_sock bad_skirt suspend lost_view destroy_pending absent remote no_dispose wrong_asset cancel switch_setup rigid cross
poses mesh duplicate overlap missing unmatched culled hide_error broken_chain duplicate_name world_change cloth_only_loss
fast_reload fast_flash fast_base_late fast_base_hidden fast_culled fast_model_change fast_world_change fast_session_change fast_hide_error
reset_repeat reset_mesh reset_renderer reset_dark fast_sparse fast_no_head fast_no_clock fast_identity fast_identity_change
fast_session_lost normal_sparse fast_budget reset_unflagged""".split()
out={}
for t in cases:
 vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 try: out[t]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),t))
 except Exception:
  print('FAILED',t)
  raise
 print('PASS',t)
normal,fast=(out[k]['prepareFrames'] for k in ('stop','fast_reload'))
assert fast<normal, 'fast path did not reduce preparation frames'
assert out['fast_sparse']['prepareFrames']<out['normal_sparse']['prepareFrames']
assert out['fast_budget']['prepareFrames']>fast, 'clock budget did not yield under load'
report={'scope':'Offline Lua 5.4 with simulated display objects and local asset handle. No client, host or packaging.',
        'reloadComparison':{'measurement':'Ticks inside L.apply only, two ticks to acquire and five ticks to visibility.',
            'normal':normal,'fast':fast,'saved':normal-fast,'fastWithoutClock':out['fast_no_clock']['prepareFrames'],
            'budgetLimited':out['fast_budget']['prepareFrames'],
            'normalSevenVisible':out['normal_sparse']['prepareFrames'],'fastSevenVisible':out['fast_sparse']['prepareFrames']},
        'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},'passed':len(out),'results':out}
report_path('Render.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf8')
print(f"{len(out)} synthetic display scenarios passed.")
