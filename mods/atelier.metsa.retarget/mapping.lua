-- Pure transform pairing. Node names must match exactly; normalization is
-- for anatomical classification only, never for looking up a counterpart.
local O=require('offset')
local M={}
local rank={}
local function group(n,words)
 for key in words:gmatch('%S+') do rank[key]=n end
end
group(1,'pelvis hips hip spine chest upperchest torso waist neck head abdomen ribcage 骨盆 胯 髋 腰 脊柱 脊椎 上胸 胸 胸椎 颈 颈部 头 头部')
group(2,'clavicle collarbone shoulder scapula arm upperarm uparm forearm lowerarm elbow wrist hand palm thigh femur upperleg upleg calf lowerleg leg knee shin ankle foot ball toe toes toebase 锁骨 肩 肩膀 上臂 前臂 小臂 肘 手腕 腕 手 手掌 大腿 小腿 膝 膝盖 脚踝 踝 脚 脚掌 脚趾')
group(3,'armtwist uparmtwist upperarmtwist forearmtwist lowerarmtwist twistthigh thightwist calftwist legtwist upperlegtwist lowerlegtwist')
group(4,'finger thumb index middle ring pinky little pointer indexfinger middlefinger ringfinger pinkyfinger littlefinger handthumb handindex handmiddle handring handpinky handlittle handfinger 拇指 大拇指 食指 中指 无名指 小指 手指')
local center={pelvis=1,hips=2,hip=3,['骨盆']=1,['胯']=2,['髋']=3}
local prefixes={'mixamorig','armature','ccbase','joint','bone','bip','jnt','def','skel','bn','jbip','j','b'}
local sides={'right','left','右','左','r','l'}
local mid={'center','centre','mid','中','c'}
local exclude={'hair','tail','skirt','dress','cloth','sleeve','cape','ribbon','ornament','accessor','prop','phys','spring','jiggle','breast','weapon','socket','attach','helper','iktarget','pendant','strap','metal','rivet','tassel','shield','collider','rbd','eyelash','eyebrow','眼','发','髮','辫','裙','衣','袖','饰','飾','尾','物理','武器','挂点','碰撞'}
local function compact(s)
 return (s:lower():gsub('[%s%p%d]+',''))
end
local function starts(s,tokens)
 for _,tok in ipairs(tokens) do
  if s:sub(1,#tok)==tok then return s:sub(#tok+1) end
 end
end
local function ends(s,tokens)
 for _,tok in ipairs(tokens) do
  if s:sub(-#tok)==tok then return s:sub(1,-#tok-1) end
 end
end
local function classify(name)
 local s=compact(name:match('([^:|]+)$') or name)
 local side=false
 for _=1,9 do
  if rank[s] then return rank[s],not side and center[s] or nil end
  local before,after=starts(s,sides),ends(s,sides)
  if rank[before] or rank[after] then return rank[before] or rank[after],nil end
  local t=starts(s,prefixes) or ends(s,{'joint','bone','jnt'}) or starts(s,mid) or ends(s,mid)
  if not t then
   t=before or after
   if not t then break end
   side=true
  end
  s=t
 end
end
local function accessory(v)
 -- Ignore prefab wrappers above the first identified torso joint. Exclude
 -- named props and dynamic chains even when a descendant is named "Hand".
 for i=1,128 do
  if not v then return false end
  local key=compact(v.name or '')
  for _,token in ipairs(exclude) do if key:find(token,1,true) then return true end end
  if i>1 and classify(v.name or '')==1 then return false end
  v=v.parent
 end
 return true -- a cyclic or excessive hierarchy cannot be validated
end
local function index(rig)
 local map={}
 for _,v in ipairs(rig.nodes) do
  local key=v.name
  if type(key)=='string' and key:find('%S') then
   if map[key]==nil then map[key]=v else map[key]=false end
  end
 end
 return map
end
local function correction(a,b)
 if a and b then
  local ok,localPose=pcall(O.relative,a,b)
  if ok then
   local q,s=localPose.q,localPose.s
   local rigid=true
   for i=1,3 do if math.abs(s[i]-1)>0.001 then rigid=false end end
   if rigid and q[1]^2+q[2]^2+q[3]^2>1e-10 then return q,false end
  end
 end
 return {0,0,0,1},true
end
local function parentFirst(a,b)
 if a.dst.depth~=b.dst.depth then return a.dst.depth<b.dst.depth end
 return a.dst.name<b.dst.name
end
function M.plan(src,dst)
 local sm,dm=index(src),index(dst)
 local result={pairs={},unique=0,both=0,corrected=0}
 local candidates={}
 for _,d in ipairs(dst.nodes) do
  local s=sm[d.name]
  if s and dm[d.name]==d then
   result.unique=result.unique+1
   if s.used==true and d.used==true then
    result.both=result.both+1
    local priority,root=classify(d.name)
    if priority and not accessory(s) and not accessory(d) then
     candidates[#candidates+1]={src=s,dst=d,priority=priority,root=root or 99}
    end
   end
  end
 end
 table.sort(candidates,function(a,b)
  if a.root~=b.root then return a.root<b.root end
  if a.priority~=b.priority then return a.priority<b.priority end
  return parentFirst(a,b)
 end)
 for i=1,math.min(90,#candidates) do
  local c=candidates[i]
  local q,identity=correction(c.src.bind,c.dst.bind)
  if not identity then result.corrected=result.corrected+1 end
  result.pairs[i]={src=c.src,dst=c.dst,correction=q,identity=identity,
     drivePosition=i==1 and c.root<99}
 end
 table.sort(result.pairs,parentFirst)
 return result
end
return M
