-- SPDX-License-Identifier: AGPL-3.0-only
-- Derived from Lazarites' SpecialDormOutfit MeshEdits and FacePlan, 2026,
-- CabbirdAP/Cabbird v1.6.1. See third_party/cabbird/SpecialDormOutfit/NOTICE.
-- This Lua adaptation renders only the additional waist faces on a disposable
-- child. Neither the original renderer nor any existing Mesh is a write target.
local P={}
local E,I,B,STR,OBJ={}, {'System.Int32'}, {'System.Boolean'}, {'System.String'}, {'UnityEngine.Object'}
local F='System.Single'
local FLOAT={F}
local FF,FFF,FFFF={F,F},{F,F,F},{F,F,F,F}
local SET={'System.Object','System.Int32'}
local NEW={'System.Type','System.Int32'}
local COPY={'System.Array','System.Int32','System.Array','System.Int32','System.Int32'}
local N,INDEX=1225,7092
local function need(ok,msg)
 if not ok then error(msg,0) end
 return ok
end

-- Keep ownership until Unity confirms the destruction of both new objects.
-- In particular, destroying a GameObject does not destroy its runtime Mesh.
local function dispose(g,a,key)
 local obj=a[key]
 if not obj then return true end
 local flag=key..'Sent'
 local live=g.invoke(a.objectType,'op_Implicit',OBJ,obj)
 if live==false then a[key]=nil;return true end
 if live~=true then return false end
 if not a[flag] then
  if key=='go' then g.invoke(obj,'SetActive',B,false) end
  g.invoke(a.objectType,'Destroy',OBJ,obj)
  a[flag]=true
 end
 if g.invoke(a.objectType,'op_Implicit',OBJ,obj)==false then
  a[key]=nil
  return true
 end
 return false
end

-- The builder yields only with temporary managed arrays. GPU references
-- have already been released, and the final allocation/commit never yields.
local function cancel(S)
 local job=S.patchWork
 if job then
  S.patchWork=nil
  if coroutine.close then pcall(coroutine.close,job.thread) end
 end
end
local function release(ctx,S)
 local a=S.patchmesh
 if not a then return true end
 a.closing=true
 local ok1,go=pcall(dispose,ctx.game,a,'go')
 local ok2,mesh=pcall(dispose,ctx.game,a,'mesh')
 if ok1 and go and ok2 and mesh then S.patchmesh=nil;return true end
 return false,'等待释放独立腰部补面。','pending'
end

function P.clear(ctx,S)
 cancel(S)
 S.patchFault,S.labPatched=nil,false
 return release(ctx,S)
end

function P.visible(g,S,on)
 if not on then cancel(S) end
 local a=S.patchmesh
 if not a or a.failed then return true end
 if a.closing or not a.ready then return false end
 local ok,v=pcall(function()
  local call=g.invoke
  if call(a.go,'GetInstanceID',E)~=a.goId then return false end
  if on then
   if call(call(a.transform,'get_parent',E),'GetInstanceID',E)~=a.parentId or
      call(call(a.r,'get_sharedMesh',E),'GetInstanceID',E)~=a.meshId or
      call(call(a.source,'get_sharedMesh',E),'GetInstanceID',E)~=a.originalId then return false end
  end
  if call(a.go,'get_activeSelf',E)==on then return true end
  call(a.go,'SetActive',B,on)
  return call(a.go,'get_activeSelf',E)==on
 end)
 if ok and v==true then a.shown=on;return true end
 return false
end

local function throttle(g,checkpoint)
 local clock
 local ok,tm=pcall(g.find,'UnityEngine','Time')
 if ok and tm then
  for _,prop in ipairs({'get_realtimeSinceStartupAsDouble','get_realtimeSinceStartup'}) do
   local have,t=pcall(g.invoke,tm,prop,E)
   if have and type(t)=='number' then clock=function() return g.invoke(tm,prop,E) end;break end
  end
 end
 local start=clock and clock()
 local used=0
 return function(cost)
  used=used+cost
  if used>=512 or (clock and used>=48 and clock()-start>=.007) then
   checkpoint()
   start=clock and clock()
   used=0
  end
 end
end

local function verify(g,S,live)
 local call=g.invoke
 local v=S.views and S.views[1]
 need(v and v.group==5 and S.dst and S.pivot and S.tid~=S.destId,'没有独立睡衣实例。')
 need(call(S.dst,'GetInstanceID',E)==S.destId and
      call(call(S.dst,'get_parent',E),'GetInstanceID',E)==S.pivotId and
      call(S.pivot,'GetInstanceID',E)==S.pivotId,'显示支点已改变。')
 for _,p in ipairs(S.base or {}) do need(v.id~=p.id,'显示实例与原皮重合。') end
 local r=v.r
 need(call(r,'GetInstanceID',E)==v.id and call(r,'get_name',E)=='mesh_cloth' and
      call(r,'get_forceRenderingOff',E)==(not live),'内层渲染器与补面不匹配。')
 local t=call(r,'get_transform',E)
 need(call(t,'IsChildOf',{'UnityEngine.Transform'},S.dst)==true,'内层不在独立显示实例中。')
 local mesh=call(r,'get_sharedMesh',E)
 need(call(mesh,'GetInstanceID',E)==v.mesh and call(mesh,'get_vertexCount',E)==14787 and
      call(mesh,'get_subMeshCount',E)==1 and call(mesh,'GetIndexCount',I,0)==68469 and
      call(mesh,'GetTopology',I,0)==0 and call(mesh,'GetBaseVertex',I,0)==0,
      '内层网格拓扑不符。')
 return r,t,mesh
end

local function readable(g,mesh,ids,charge)
 local rows={}
 for _,i in ipairs(ids) do rows[i]={} end
 for _,channel in ipairs({
   {'vertices','x','y','z'},{'normals','x','y','z'},
   {'tangents','x','y','z','w'},{'colors','r','g','b','a'}}) do
  local arr=g.invoke(mesh,'get_'..channel[1],E)
  need(g.invoke(arr,'get_Length',E)==14787,'内层缺少通道 '..channel[1])
  for _,i in ipairs(ids) do
   local value=g.invoke(arr,'GetValue',I,i)
   local row=rows[i]
   for j=2,#channel do row[#row+1]=g.get(value,channel[j]) end
   charge(#channel)
  end
 end
 return rows
end

local function indices(g,create,data)
 -- AzurLua cannot box a Lua integer for Array.SetValue(Object,Int32).
 -- Use a checked primitive copy between managed Byte[] and Int32[] only.
 local call=g.invoke
 local out=create('System','Int32',INDEX)
 local bytes=call(g.find('System','Convert'),'FromBase64String',STR,data.triangles)
 need(call(bytes,'get_Length',E)==INDEX*4,'补面索引数据长度不符。')
 call(g.find('System','Buffer'),'BlockCopy',COPY,bytes,0,out,0,INDEX*4)
 need(call(out,'GetValue',I,0)==83 and call(out,'GetValue',I,1)==0 and
      call(out,'GetValue',I,2)==247,'补面索引格式不符。')
 return out
end

-- Only the fresh boxed element of this new BoneWeight[] is ever modified.
-- Some builds omit accessors. Use the typed backing fields only if all eight
-- match and a subsequent array readback proves the copy was populated.
local function weightWriter(g,bw,first)
 local slots,weights={},{}
 for k=1,4 do slots[k]='set_boneIndex'..(k-1);weights[k]='set_weight'..(k-1) end
 local function setRow(row)
  for k=1,4 do
   g.invoke(bw,slots[k],I,row[15+k])
   g.invoke(bw,weights[k],FLOAT,row[19+k])
  end
 end
 local ok,err=pcall(setRow,first)
 if ok then return setRow end
 if not tostring(err):find('Method signature unavailable:',1,true) or
    not g.fields or not g.set or not g.get then error(err,0) end
 local fields={}
 for _,f in ipairs(g.fields(bw)) do if f.static==false then fields[f.name]=f.type end end
 for k=1,4 do
  slots[k]='m_BoneIndex'..(k-1);weights[k]='m_Weight'..(k-1)
  need(fields[slots[k]]=='System.Int32' and fields[weights[k]]==F,'骨权重字段布局不符。')
 end
 local function assign(row)
  for k=1,4 do
   g.set(bw,slots[k],row[15+k])
   g.set(bw,weights[k],row[19+k])
  end
 end
 local function verifyCopy(v,row)
  for k=1,4 do
   need(g.get(v,slots[k])==row[15+k] and
        math.abs(g.get(v,weights[k])-row[19+k])<1e-6,'骨权重值复制失败。')
  end
 end
 assign(first)
 return assign,verifyCopy
end

-- The upstream patch uses the first skinSamples UV for every vertex.
-- On the character page only, recess its lower interior in bind space.
-- No screen axes, camera distance, renderer scale or live bone pose enter
-- this calculation. The native seam, upper torso and skinning are unchanged.
local function waistProfile(g,data,anchors,bones,poses)
 local offset=require('offset')
 local slots={}
 for _,i in ipairs(data.bones) do
  local name=g.invoke(g.invoke(bones,'GetValue',I,i),'get_name',E)
  if name=='Hips' or name=='LowerBack' then
   need(not slots[name],'骨盆参考重复。')
   slots[name]=i
  end
 end
 local function origin(name)
  local matrix=g.invoke(poses,'GetValue',I,need(slots[name],'缺少腰部参考。'))
  return offset.origin(offset.parse(g.invoke(matrix,'ToString',STR,'F7')))
 end
 local hip,back=origin('Hips'),origin('LowerBack')
 local x,y,z=back[1]-hip[1],back[2]-hip[2],back[3]-hip[3]
 local length=math.sqrt(x*x+y*y+z*z)
 need(length>.015 and length<.36,'腰部绑定轴异常。')
 local rim={}
 for _,row in ipairs(data.rows) do
  if row[2]==0 and row[3]==0 and row[4]==0 then rim[#rim+1]=anchors[row[1]] end
 end
 need(#rim==84,'补面边界已变。')
 return {hip=hip,x=x/length,y=y/length,z=z/length,rim=rim,
         pelvis=slots.Hips,back=slots.LowerBack,adjusted=0,peak=0}
end
local function ease(t)
 if t<=0 then return 0 end
 if t>=1 then return 1 end
 return t*t*(3-2*t)
end
local function tuck(profile,row,x,y,z)
 if row[2]==0 and row[3]==0 and row[4]==0 then return x,y,z end
 local w=0
 for k=1,4 do
  local id=row[15+k]
  if id==profile.pelvis then w=w+row[19+k]
  elseif id==profile.back then w=w+.55*row[19+k] end
 end
 if w<=.09 then return x,y,z end
 local hip=profile.hip
 local dx,dy,dz=x-hip[1],y-hip[2],z-hip[3]
 local h=dx*profile.x+dy*profile.y+dz*profile.z
 local weight=ease((w-.09)/.40)*ease((.155-h)/.080)*ease((h+.175)/.065)
 if weight<=0 then return x,y,z end
 dx,dy,dz=dx-h*profile.x,dy-h*profile.y,dz-h*profile.z
 local radius=math.sqrt(dx*dx+dy*dy+dz*dz)
 if radius<.025 or radius>.30 then return x,y,z end
 -- Smoothly reach zero at all 84 zero-delta attachment vertices.
 local near=.026^2
 for _,p in ipairs(profile.rim) do
  local a,b,c=x-p[1],y-p[2],z-p[3]
  local d=a*a+b*b+c*c
  if d<near then near=d end
 end
 local depth=math.min(.010,radius*.105)*weight*ease(math.sqrt(near)/.026)
 if depth<1e-6 then return x,y,z end
 profile.adjusted=profile.adjusted+1
 profile.peak=math.max(profile.peak,depth)
 local fraction=depth/radius
 return x-fraction*dx,y-fraction*dy,z-fraction*dz
end

local function channels(g,data,anchors,charge,profile)
 local call=g.invoke
 local arr=g.find('System','Array')
 local function create(ns,name,n)
  return call(arr,'CreateInstance',NEW,g.reflection_type(g.find(ns,name)),n)
 end
 local function buffer(name) return create('UnityEngine',name,N) end
 local v3=g.find('UnityEngine','Vector3')
 local v4=g.find('UnityEngine','Vector4')
 local col=g.find('UnityEngine','Color')
 local c={triangles=indices(g,create,data),vertices=buffer('Vector3'),normals=buffer('Vector3'),
          tangents=buffer('Vector4'),colors=buffer('Color'),uv=buffer('Vector2'),weights=buffer('BoneWeight')}
 local uv=g.new(g.find('UnityEngine','Vector2'),FF,data.uv[1],data.uv[2])
 call(c.uv,'SetValue',SET,uv,0)
 local filled=1
 while filled<N do
  local n=math.min(filled,N-filled)
  call(arr,'Copy',COPY,c.uv,0,c.uv,filled,n)
  filled=filled+n
 end
 -- GetValue returns a boxed value type. SetValue copies it at each index.
 local bw=call(c.weights,'GetValue',I,0)
 local write,verifyCopy=weightWriter(g,bw,data.rows[1])
 for n,row in ipairs(data.rows) do
  local ref=anchors[row[1]]
  local i=n-1
  local x,y,z=ref[1]+row[2],ref[2]+row[3],ref[3]+row[4]
  if profile then x,y,z=tuck(profile,row,x,y,z) end
  call(c.vertices,'SetValue',SET,g.new(v3,FFF,x,y,z),i)
  call(c.normals,'SetValue',SET,g.new(v3,FFF,ref[4]+row[5],ref[5]+row[6],ref[6]+row[7]),i)
  call(c.tangents,'SetValue',SET,g.new(v4,FFFF,ref[7]+row[8],ref[8]+row[9],ref[9]+row[10],ref[10]+row[11]),i)
  call(c.colors,'SetValue',SET,g.new(col,FFFF,ref[11]+row[12],ref[12]+row[13],ref[13]+row[14],ref[14]+row[15]),i)
  if n>1 then write(row) end
  call(c.weights,'SetValue',SET,bw,i)
  if verifyCopy and (n==1 or n==N) then verifyCopy(call(c.weights,'GetValue',I,i),row) end
  charge(17)
 end
 return c
end

local function build(ctx,S,checkpoint,live)
 local g=ctx.game
 local call=g.invoke
 local r,parent,mesh=verify(g,S,live)
 local sourceId=call(mesh,'GetInstanceID',E)
 local parentId=call(parent,'GetInstanceID',E)
 local bones=call(r,'get_bones',E)
 local count=call(bones,'get_Length',E)
 local poses=call(mesh,'get_bindposes',E)
 need(count>=166 and count<=486 and call(poses,'get_Length',E)==count,'补面骨槽不足。')
 local data=require('patchmesh_data')
 need(#data.rows==N and #data.refs==187 and #data.bones==12,'补面规格不符。')
 local expected={}
 for _,i in ipairs(data.bones) do
  expected[i]=call(call(bones,'GetValue',I,i),'GetInstanceID',E)
 end
 local charge=throttle(g,checkpoint)
 local anchors,reason
 if call(mesh,'get_isReadable',E)==true then
  anchors=readable(g,mesh,data.refs,charge)
 else
  anchors,reason=require('gpu_read').anchors(ctx,S,mesh,data.refs,checkpoint)
 end
 need(anchors,reason or '内层顶点不可读。')
 for _,i in ipairs(data.refs) do
  local p=anchors[i]
  need(type(p)=='table' and #p==14,'补面参考点缺少通道。')
  for j=1,14 do
   need(type(p[j])=='number' and math.abs(p[j])<=(j<=3 and 10 or 2),'补面参考点超出范围。')
  end
 end
 local profile,info
 if S.page and S.page.kind=='角色页' then
  local ok,p=pcall(waistProfile,g,data,anchors,bones,poses)
  if ok then profile=p else info='腰部参考未通过，沿用原补面。' end
 end
 local c=channels(g,data,anchors,charge,profile)
 if profile then
  info=string.format('角色页内收 %d 点，最大 %.1f 毫米，锁定 84 个边界点。',profile.adjusted,profile.peak*1000)
 end
 -- No GameObject or Mesh has been created while yielding. Revalidate the
 -- source after the final yield, then commit with no intervening callbacks.
 local now,t,m=verify(g,S,live)
 need(call(now,'GetInstanceID',E)==call(r,'GetInstanceID',E) and
      call(t,'GetInstanceID',E)==parentId and call(m,'GetInstanceID',E)==sourceId,
      '准备补面时显示实例改变。')
 local current=call(now,'get_bones',E)
 need(call(current,'get_Length',E)==count,'准备补面时骨槽数量改变。')
 for i,id in pairs(expected) do
  need(call(call(current,'GetValue',I,i),'GetInstanceID',E)==id,'准备补面时骨骼改变。')
 end
 need(call(S.objectType,'op_Implicit',OBJ,S.anchor)==true,'无法核实独立显示支点。')
 local material=need(call(r,'get_sharedMaterial',E),'内层材质未就绪。')
 local root=need(call(r,'get_rootBone',E),'内层根骨未就绪。')
 local layer=call(call(r,'get_gameObject',E),'get_layer',E)
 local bounds=call(r,'get_localBounds',E)
 local a={objectType=S.objectType,parentId=parentId,source=r,originalId=sourceId,waistNote=info,
          expected=expected,sourceRendererId=S.views[1].id,destId=S.destId,shown=false}
 S.patchmesh=a
 local patch=g.new(g.find('UnityEngine','Mesh'),E)
 a.mesh=patch
 a.meshId=call(patch,'GetInstanceID',E)
 for _,list in ipairs({S.views,S.base or {}}) do
  for _,v in ipairs(list) do
   if a.meshId==v.mesh then a.mesh=nil;error('拒绝使用已存在网格。',0) end
  end
 end
 need(call(patch,'get_vertexCount',E)==0,'新补面网格非空。')
 call(patch,'set_name',STR,'MetsaWaistPatch')
 call(patch,'set_vertices',{'UnityEngine.Vector3[]'},c.vertices)
 call(patch,'set_normals',{'UnityEngine.Vector3[]'},c.normals)
 call(patch,'set_tangents',{'UnityEngine.Vector4[]'},c.tangents)
 call(patch,'set_colors',{'UnityEngine.Color[]'},c.colors)
 call(patch,'set_uv',{'UnityEngine.Vector2[]'},c.uv)
 call(patch,'set_uv2',{'UnityEngine.Vector2[]'},c.uv)
 call(patch,'set_bindposes',{'UnityEngine.Matrix4x4[]'},poses)
 call(patch,'set_boneWeights',{'UnityEngine.BoneWeight[]'},c.weights)
 call(patch,'set_triangles',{'System.Int32[]'},c.triangles)
 need(call(patch,'get_vertexCount',E)==N and call(patch,'get_subMeshCount',E)==1 and
      call(patch,'GetIndexCount',I,0)==INDEX and call(call(patch,'get_boneWeights',E),'get_Length',E)==N,
      '独立补面网格复核失败。')
 local go=g.new(S.GO,STR,'MetsaWaistPatch')
 a.go=go
 a.goId=call(go,'GetInstanceID',E)
 call(go,'SetActive',B,false)
 call(go,'set_layer',I,layer)
 a.transform=call(go,'get_transform',E)
 call(a.transform,'SetParent',{'UnityEngine.Transform','System.Boolean'},parent,false)
 local smr=call(go,'AddComponent',{'System.Type'},g.reflection_type(g.find('UnityEngine','SkinnedMeshRenderer')))
 local rendererId=call(smr,'GetInstanceID',E)
 need(call(call(smr,'get_gameObject',E),'GetInstanceID',E)==a.goId,'补面组件不属于新节点。')
 for _,list in ipairs({S.views,S.base or {}}) do
  for _,v in ipairs(list) do need(rendererId~=v.id,'补面组件与已有组件重复。') end
 end
 a.r=smr
 call(smr,'set_sharedMesh',{'UnityEngine.Mesh'},patch)
 call(smr,'set_rootBone',{'UnityEngine.Transform'},root)
 call(smr,'set_bones',{'UnityEngine.Transform[]'},current)
 call(smr,'set_sharedMaterial',{'UnityEngine.Material'},material)
 call(smr,'set_localBounds',{'UnityEngine.Bounds'},bounds)
 call(smr,'set_updateWhenOffscreen',B,true)
 local result=call(smr,'get_bones',E)
 need(call(call(smr,'get_sharedMesh',E),'GetInstanceID',E)==a.meshId and
      call(result,'get_Length',E)==count and call(go,'get_activeSelf',E)==false and
      call(call(a.transform,'get_parent',E),'GetInstanceID',E)==parentId,
      '补面绑定复核失败。')
 for i,id in pairs(expected) do
  need(call(call(result,'GetValue',I,i),'GetInstanceID',E)==id,'补面骨槽复核失败。')
 end
 a.ready=true
end

function P.apply(ctx,S,checkpoint)
 if S.patchmesh or S.patchWork then return false,'上一次补面尚未释放。' end
 local checking=false
 local function pause()
  checking=true
  checkpoint()
  checking=false
 end
 local ok,reason=pcall(build,ctx,S,pause)
 if ok then return true,'独立腰部补面已就绪（1225 顶点、2364 三角形）。'..(S.patchmesh.waistNote or '') end
 if checking then error(reason,0) end
 local a=S.patchmesh
 if a then
  a.failed=true
  if not P.clear(ctx,S) and ((a.mesh and not a.meshSent) or (a.go and not a.goSent)) then
   error('独立补面回收未完成。',0)
  end
 end
 return false,'已跳过腰部补面，保留原显示。'..tostring(reason):sub(1,180)
end

local function matches(g,S,a)
 local view=S.views and S.views[1]
 if not view or view.id~=a.sourceRendererId or view.mesh~=a.originalId or
    S.destId~=a.destId then return false end
 local r,t=verify(g,S,true)
 if g.invoke(t,'GetInstanceID',E)~=a.parentId then return false end
 local bs=g.invoke(r,'get_bones',E)
 for i,id in pairs(a.expected) do
  if g.invoke(g.invoke(bs,'GetValue',I,i),'GetInstanceID',E)~=id then return false end
 end
 return true
end

-- A failed attempt is latched until an explicit off/on transition. Do not
-- retry GPU acquisition every frame, or propagate a patch fault to the outfit.
local function sync(ctx,S,requested,allowBuild)
 local g,a=ctx.game,S.patchmesh
 if not requested then S.patchFault=nil end
 if a and (a.failed or a.closing) then
  cancel(S)
  if not release(ctx,S) then return false,'failed',S.patchFault or '补面回收中。' end
  a=nil
 end
 if not requested or not allowBuild or S.suspended or S.parked or S.removing then
  cancel(S)
  if a and a.shown then need(P.visible(g,S,false),'补面关闭失败。') end
  return false,requested and 'paused' or 'off'
 end
 if S.patchFault then return false,'failed',S.patchFault end
 if a and a.shown then
  if not S.ticks or S.ticks%12==0 then
   need(P.visible(g,S,true),'补面引用已改变。')
  end
  return true,'on',a.waistNote
 end
 local view=need(S.views and S.views[1],'尚未取得独立显示。')
 if g.invoke(view.r,'get_forceRenderingOff',E)==true then
  cancel(S)
  return false,'paused'
 end
 if not a then
  local job=S.patchWork
  if not job then
   job={dest=S.destId,anchor=S.anchorId,world=S.world,session=S.seen,page=S.page,
        renderer=view.id,mesh=view.mesh}
   job.thread=coroutine.create(function() build(ctx,S,coroutine.yield,true) end)
   S.patchWork=job
  end
  need(job.dest==S.destId and job.anchor==S.anchorId and job.world==S.world and
       job.session==S.seen and job.page==S.page and job.renderer==view.id and
       job.mesh==view.mesh,'补面准备期间显示对象发生变化。')
  local ok,err=coroutine.resume(job.thread)
  if not ok then error(err,0) end
  if coroutine.status(job.thread)~='dead' then return false,'building' end
  S.patchWork=nil
  a=need(S.patchmesh,'未完成补面准备。')
 end
 need(a.ready and matches(g,S,a),'补面与当前骨架不符。')
 need(P.visible(g,S,true),'补面激活失败。')
 return true,'on',a.waistNote
end

-- Call once per frame after pose synchronization. Passing false for either
-- flag never starts a build. A completed mesh stays hidden for instant reuse.
function P.sync(ctx,S,requested,allowBuild)
 local ok,on,phase,detail=pcall(sync,ctx,S,requested==true,allowBuild==true)
 if not ok then
  cancel(S)
  S.patchFault='腰部补面不可用，保留原显示。'..tostring(on):sub(1,180)
  release(ctx,S)
  on,phase,detail=false,'failed',S.patchFault
 end
 if (S.labPatched==true)~=on then S.labUpdate=true end
 S.labPatched=on
 return on,phase,detail
end
return P
