-- SPDX-License-Identifier: AGPL-3.0-only
-- 2026-12-21. Metsa 12.2.0 with Cabbird SpecialDormOutfit by Lazarites.
-- Contact and patch corrections are limited to the independent display.
local L={}
local Contact,Patch,World,verifyWorld,Switches
local options,display,lastReport
if azml and azml.id=='atelier.metsa.retarget' then
 Switches=require('switches')
 Contact=require('contact')
 Patch=require('patchmesh')
 World=require('world')
end
function L.tickWorld(dt) if World then World.tick(dt) end end
-- One set of choices across the world, character page and formation page.
-- Keep the optional panel independent from the display and from the manager.
function L.initCompare(ctx)
 if not Switches then return end
 options,display,lastReport=Switches.init(ctx),nil,nil
end
function L.pollCompare(ctx,dt)
 if not Switches then return end
 display=nil
 options=Switches.poll(ctx,dt)
end
local function bits(c,p,i)
 return (c and '1' or '0')..(p and '1' or '0')..(i and '1' or '0')
end
local function applied(s)
 if not s then return '000' end
 return bits(s.collisionActive,s.labPatched,s.inertiaActive)
end
function L.publishCompare(ctx,phase)
 if not options or not ctx.write_state then return end
 local s=display
 local scene=not s and 'idle' or not s.page and 'world' or s.page.kind=='角色页' and 'character' or 'formation'
 local key=options.switch_id or ''
 if #key>64 or key:find('[^%w_%-]') then key='' end
 local data=string.format('{"version":"12.2.0","scene":"%s","requested":"%s","applied":"%s","mesh":"%s","phase":"%s","switch_id":"%s"}',
  scene,bits(options.collision,options.patch,options.inertia),applied(s),s and s.patchPhase or 'off',phase or 'ready',key)
 if data~=lastReport then
  lastReport=data
  local ok=pcall(ctx.write_state,'compare.json',data)
  if not ok then pcall(ctx.log,'对照面板暂未收到回执，游戏内快捷键仍可用。') end
 end
end

local EMPTY={}
local INT={'System.Int32'}
local STR={'System.String'}
local BASE='pre_1_05_107002'
local DORM='pre_1_05_107004'
local function requireThat(ok,msg) if not ok then error(msg,0) end;return ok end
local function number(n,cap)
 requireThat(type(n)=='number' and n>=0 and n%1==0 and n<=cap,'模型数量超出检查范围，未继续。')
 return n
end
local function safe(g,obj,method)
 if not obj then return nil end
 local ok,x=pcall(g.invoke,obj,method,EMPTY)
 if ok then return x end
end
local function current(g)
 local ok,em=pcall(g.find,'Lens.Gameplay.Modules.BigWorld','EntityManager')
 local handle=ok and safe(g,em,'get_ControllingHeroEntity')
 local entity=safe(g,handle,'get_entity')
 local m=safe(g,entity,'get_model')
 if not m and not World then
  local w=g.find('Lens.Gameplay.Modules.Azur','AzurWorld')
  local unit=safe(g,safe(g,w,'get_playerMgr'),'get_myPlayerUnit')
  m=safe(g,unit,'get_model')
 end
 local raw=safe(g,m,'get_name')
 local name=(type(raw)=='string' and raw or ''):gsub('%s*%(Clone%)%s*$','')
 local root=name==BASE and safe(g,m,'get_transform') or nil
 local go=safe(g,root,'get_gameObject')
 local active=safe(g,go,'get_activeInHierarchy')==true
 if World and (name~=BASE or not active) then
  return World.resolve(g,entity,m,verifyWorld)
 end
 requireThat(m,'无法读取当前操控模型，请进入大世界再检查。')
 requireThat(name==BASE,'当前操控模型未识别为米砂。请先切到米砂。')
 requireThat(root,'米砂的模型节点尚未加载。')
 requireThat(active,'当前米砂模型未处于显示状态。')
 local id=requireThat(safe(g,go,'GetInstanceID'),'未能核对米砂模型实例。')
 return root,name,id,'主控原皮'
end
-- Only a previously rendered, active room character. No creation, asset loading or model writes.
local function room(g)
 local ok,goType=pcall(g.find,'UnityEngine','GameObject')
 requireThat(ok and goType,'此版本的场景接口不可用。')
 local found,foundName,foundId
 local usable=false
 for _,suffix in ipairs({'(Clone)',' (Clone)',''}) do
  local target=DORM..suffix
  local looked,go=pcall(g.invoke,goType,'Find',STR,target)
  if looked then usable=true end
  if looked and go and safe(g,go,'get_activeInHierarchy')==true and safe(g,go,'get_name')==target then
   local id=safe(g,go,'GetInstanceID')
   requireThat(id and (not foundId or id==foundId),'存在多个睡衣对象，本次不记录。')
   found,foundName,foundId=go,target,id
  end
 end
 requireThat(usable,'场景不支持按目标名称核对。')
 requireThat(found,'未找到正在显示的专属睡衣。请让已穿睡衣的米砂留在宿舍画面。')
 local function guard()
  requireThat(safe(g,found,'get_activeInHierarchy')==true and safe(g,found,'GetInstanceID')==foundId and safe(g,found,'get_name')==foundName,'宿舍模型已经变化，本次结果已舍弃。')
  return requireThat(safe(g,found,'get_transform'),'宿舍模型尚未加载。'),DORM,foundId
 end
 local root,model,id=guard()
 return root,model,id,guard
end

local NS='Lens.Gameplay.Managers.CostumeChangeManager'
local BOOL={'System.Boolean'}
local slots={
 {base='1_05_cloth_014',want='1_05_cloth_020',n=5,original=3},
 {base='1_05_hair_008',want='1_05_hair_035',n=2,original=2},
 {base='1_05_head_012',want='1_05_head_032',n=3,original=3}}
local observed
local function component(g,root)
 local go=g.invoke(root,'get_gameObject',EMPTY)
 local tp=g.reflection_type(g.find(NS,'BiologyAvatar'))
 return requireThat(g.invoke(go,'GetComponentInChildren',{'System.Type'},tp),'当前米砂缺少可用的换装组件。')
end
local function field(g,x,k)
 return requireThat(g.get(x,k),'缺少装扮信息。')
end
local function list(g,o)
 local r={}
 for i=0,number(g.invoke(o,'get_Count',EMPTY),64)-1 do r[#r+1]=g.invoke(o,'get_Item',INT,i) end
 return r
end
local function parts(g,c)
 local map=field(g,field(g,field(g,c,'data'),'part'),'avatarPartMap')
 local p={}
 for _,v in ipairs(list(g,g.invoke(map,'get_luaList',EMPTY))) do
  local name=field(g,v,'partName')
  requireThat(not p[name],'存在重复的外观条目。')
  p[name]=v
 end
 return p
end
local function renderers(g,p)
 local r={}
 for _,rd in ipairs(list(g,field(g,p,'renderers'))) do
  local renderer=g.get(rd,'renderer')
  if renderer then r[#r+1]=renderer end
 end
 return r
end
local function read(g,p)
 if not p then return 0,0,0 end
 local r=renderers(g,p)
 local meshes,visible=0,0
 for _,o in ipairs(r) do
  if safe(g,o,'get_enabled') and safe(g,o,'get_sharedMesh') then
   meshes=meshes+1
   if safe(g,o,'get_isVisible') then visible=visible+1 end
  end
 end
 return #r,meshes,visible
end
local function receipt(g,m)
 local total,meshes,visible=0,0,0
 for _,s in ipairs(slots) do
  local n,a,b=read(g,m[s.want])
  if n>s.n then return 0,0,0 end
  total,meshes,visible=total+n,meshes+a,visible+b
 end
 return total,meshes,visible
end
local function original(g,m,preparing)
 local shown=0
 for _,s in ipairs(slots) do
  requireThat(m[s.base] and not m[s.want],'当前模型并非已核对的米砂原皮，未改动。')
  local n,a,b=read(g,m[s.base])
  requireThat(n==s.original and a==n,string.format('原皮 %s 现有 %d 个渲染器、%d 个启用网格、%d 个可见。',s.base,n,a,b))
  shown=shown+b
 end
 if not preparing then requireThat(shown>=1,'请让原皮米砂出现在镜头里。') end
 return shown
end
-- A wrapper is admissible only when its world avatar owns all three known
-- Metsa parts and the exact 3+2+3 enabled meshes. Recheck after each yield.
verifyWorld=function(g,tr,av)
 local resolved=component(g,tr)
 if safe(g,resolved,'GetInstanceID')~=safe(g,av,'GetInstanceID') then return false end
 local map=parts(g,av)
 original(g,map,true)
 for _,slot in ipairs(slots) do
  for _,r in ipairs(renderers(g,map[slot.base])) do
   if safe(g,safe(g,r,'get_gameObject'),'get_layer')==13 then return false end
  end
 end
 return true
end
local function fingerprint(g,root,id,avatar,map)
 local key={id,g.invoke(root,'GetInstanceID',EMPTY),g.invoke(avatar,'GetInstanceID',EMPTY)}
 for _,s in ipairs(slots) do
  for _,r in ipairs(renderers(g,map[s.base])) do
   key[#key+1]=requireThat(safe(g,r,'GetInstanceID'),'原皮组件变化中。')
   key[#key+1]=requireThat(safe(g,safe(g,r,'get_sharedMesh'),'GetInstanceID'),'原皮网格变化中。')
   requireThat(safe(g,r,'get_sharedMaterial'),'原皮材质准备中。')
  end
 end
 requireThat(#key==19,'原皮组件数量变化中。')
 return table.concat(key,'/')
end
local Mapping=require('mapping')
local Offset=require('offset')
local OBJ={'UnityEngine.Object'}
local TP={'UnityEngine.Transform','System.Boolean'}
local VEC={'UnityEngine.Vector3'}
local Q={'UnityEngine.Quaternion'}
local QQ={'UnityEngine.Quaternion','UnityEngine.Quaternion'}
local VQ={'UnityEngine.Vector3','UnityEngine.Quaternion'}
local CT={'System.Type','System.Boolean'}
local F='System.Single'
local FFFF={F,F,F,F}
local function missing(msg) error(msg,0) end
local function alive(g,x)
 if not x then return false end
 local ok,v=pcall(g.invoke,g.find('UnityEngine','Object'),'op_Implicit',OBJ,x)
 if ok and type(v)=='boolean' then return v end
 if safe(g,x,'GetInstanceID')~=nil then return true end
 return nil
end
local function world(g)
 local w=g.find('Lens.Gameplay.Modules.Azur','AzurWorld')
 return safe(g,safe(g,w,'get_Instance'),'get_CurWorldId')
end
-- This install remembers only the outfit selected after a verified local
-- fitting. A launch token is a fresh Lua object, never a saved command PID.
local autoToken,roomOnly
function L.saved(ctx)
 return ctx.setting('auto_outfit','')=='metsa_107004_11a'
end
local function activeSession(ctx)
 if autoToken then
  if roomOnly or L.saved(ctx) then return autoToken end
  return nil
 end
 return ctx.setting('session','')
end
L.activeSession=activeSession
function L.arm(ctx)
 if World then World.reset() end
 autoToken,roomOnly=nil,false
 if L.saved(ctx) then autoToken={} end
 return autoToken
end
function L.disarm() autoToken,roomOnly=nil,false end
function L.automaticWorld(ctx,key)
 if not autoToken or key~=autoToken or key~=activeSession(ctx) then return end
 local id=world(ctx.game)
 if type(id)=='number' and id>0 then return id end
end
local function resolveSource(g,S)
 if S.page then return S.page.resolve(g,S.page) end
 return current(g)
end
local function same(g,S)
 local ok,rt,_,id=pcall(resolveSource,g,S)
 return ok and (not S.world or S.world==world(g)) and id==S.id and safe(g,rt,'GetInstanceID')==S.tid and safe(g,S.avatar,'GetInstanceID')==S.aid
end
local function wait(ctx,S)
 coroutine.yield()
 if S.fast and activeSession(ctx)~=S.seen then error('本次确认已过期。',0) end
 if S.cover and S.cover.world~=world(ctx.game) then error('原场景已改变。',0) end
 if not same(ctx.game,S) then
  S.retryable=S.world and world(ctx.game)==S.world or false
  error('操控角色或场景发生变化，已停止。',0)
 end
 if S.anchor and alive(ctx.game,S.anchor)==false then
  S.retryable=S.world and world(ctx.game)==S.world or false
  error('切换场景后显示节点已释放。',0)
 end
end
local function budget(ctx,S)
 local stamp
 if S.fast then
  local ok,t=pcall(ctx.game.find,'UnityEngine','Time')
  if ok and t then
   for _,name in ipairs({'get_realtimeSinceStartupAsDouble','get_realtimeSinceStartup'}) do
    if type(safe(ctx.game,t,name))=='number' then stamp=function()return safe(ctx.game,t,name)end;break end
   end
  end
 end
 local limit=S.fast and (stamp and 896 or 512) or 95
 local spent,begin=0,stamp and stamp()
 return function(o,m,s,...)
  local elapsed=false
  if stamp and begin and spent>0 and spent%32==0 then
   local now=stamp()
   elapsed=not now or now<begin or now-begin>=.009
  end
  if spent>=limit or elapsed then
   wait(ctx,S)
   spent,begin=0,stamp and stamp()
  end
  spent=spent+1
  local ok,v=pcall(ctx.game.invoke,o,m,s or EMPTY,...)
  if not ok then S.last=m;missing('本机显示接口未就绪（'..m..'）。') end
  return v
 end
end
local function all(g,obj,t)
 return g.invoke(obj,'GetComponentsInChildren',CT,g.reflection_type(g.find('UnityEngine',t)),true)
end
local function each(g,arr,max,cb)
 local n=number(g.invoke(arr,'get_Length',EMPTY),max)
 for i=0,n-1 do
  local item=g.invoke(arr,'GetValue',INT,i)
  if item then cb(item,i) end
 end
end
local function verifyWorn(g,rt)
 local a=component(g,rt)
 local n,m,v=receipt(g,parts(g,a))
 return n==10 and m==10 and v>=1
end
-- A standalone hotkey can confirm only a currently visible, unique room
-- instance. No PID, configuration change or persistent receipt is needed.
function L.armWorn(ctx)
 local rt,_,_,guard=room(ctx.game)
 requireThat(verifyWorn(ctx.game,rt),'请等宿舍里已穿的米砂睡衣完全显示，再按 F7。')
 guard()
 autoToken,roomOnly={},true
 return autoToken
end
function L.record(ctx,S)
 local g=ctx.game
 local session=ctx.setting('session','')
 local ok,rt,_,_,guard=pcall(room,g)
 local live=false
 if ok then
  requireThat(verifyWorn(g,rt),'请等宿舍里已穿的米砂睡衣完全显示。')
  guard()
 else
  local controlled,currentRoot=pcall(current,g)
  live=controlled and verifyWorn(g,currentRoot)
  requireThat(live or (controlled and session~='' and (observed==session or ctx.setting('confirmed_session','')==session)),'请先让已穿专属睡衣的米砂留在宿舍画面里。')
 end
 if ok or live then
  pcall(ctx.write_state,'confirmed.json',string.format('{"session":"%s","wornParts":10}',session))
 end
 observed=session
 S.seen=session
 if live then return '已核对 10 个睡衣部件。请停止旧试穿，原皮恢复后启动跟随。' end
 return '已确认「胧夜弥纱」。请在大世界操控原皮米砂，启动跟随。'
end
local function hold(ctx,S)
 local g=ctx.game
 local function api(o,m,s,...)
  local ok,value=pcall(g.invoke,o,m,s or EMPTY,...)
  if not ok then error('当前资源接口不可用（'..m..'）。',0) end
  return value
 end
 local function ints(o,m,n,...)
  local allowed={['System.Int32']=true,['System.UInt32']=true,['System.Int64']=true,['System.UInt64']=true,['System.Byte']=true,['System.Int16']=true,['System.UInt16']=true}
  for _,info in ipairs(g.methods(o)) do
   if info.name==m and #info.params==n then
    local usable=true
    for _,v in ipairs(info.params) do if not allowed[v] then usable=false end end
    if usable then return api(o,m,info.params,...) end
   end
  end
  error('当前版本无法核实模型（'..m..'）。',0)
 end
 local row=ints(g.find('Azur.Gameplay.Table','TDUnitTable'),'GetData',1,105008)
 requireThat(row,'本机未提供这套服装的模型条目。')
 local path=ints(row,'GetModelPath',2,0,0)
 requireThat(type(path)=='string' and (path:lower():match('([^/\\]+)%.prefab$') or path:lower():match('([^/\\]+)$'))==DORM,'米砂专属睡衣的单位模型与实测不符。')
 local packages=api(g.find('YooAsset','YooAssets'),'GetAllPackages')
 local pkg
 for i=0,number(api(packages,'get_Count'),64)-1 do
  local p=api(packages,'get_Item',INT,i)
  if api(p,'CheckLocationValid',STR,path) and api(p,'IsNeedDownloadFromRemote',STR,path)==false then pkg=p;break end
 end
 requireThat(pkg,'目标外观没有可用的本地引用。')
 local tp=g.reflection_type(S.GO)
 -- Refuse acquisition unless the documented disposal path is present.
 local disposable=false
 for _,info in ipairs(g.methods(g.find('YooAsset','AssetHandle'))) do
  if info.name=='Dispose' and #info.params==0 and not info.static then disposable=true end
 end
 requireThat(disposable,'当前资源管理器缺少已验证的释放接口。')
 local sig
 for _,info in ipairs(g.methods(pkg)) do
  local p=info.params
  if info.name=='LoadAssetAsync' and #p==3 and p[1]=='System.String' and p[2]=='System.Type' and (p[3]=='YooAsset.LoadPriority' or p[3]=='LoadPriority' or p[3]=='System.UInt32') then sig=p;break end
 end
 requireThat(sig,'当前版本的本地外观接口不受支持。')
 S.handle=api(pkg,'LoadAssetAsync',sig,path,tp,0)
 requireThat(S.handle,'未能保留本地显示引用。')
 for j=1,1500 do
  if api(S.handle,'get_IsDone') then break end
  wait(ctx,S)
 end
 requireThat(api(S.handle,'get_IsDone'),'等待本地外观超时。')
 local obj=api(S.handle,'get_AssetObject')
 requireThat(obj,'本地外观暂未就绪。')
 requireThat((api(obj,'get_name') or ''):lower():gsub('%.prefab$','')==DORM,'本地外观名称与已穿米砂睡衣不一致。')
 return obj
end

local function collect(g,m,isDress)
 local r={}
 for _,s in ipairs(slots) do
  local p=requireThat(m[isDress and s.want or s.base],'显示部件尚未初始化。')
  for _,o in ipairs(renderers(g,p)) do
   local mesh=requireThat(safe(g,o,'get_sharedMesh'),'存在未加载网格。')
   r[#r+1]={group=s.n,r=o,id=g.invoke(o,'GetInstanceID',EMPTY),mesh=g.invoke(mesh,'GetInstanceID',EMPTY)}
  end
 end
 return r
end
local function rig(root,items,call,other)
 local top={id=call(root,'GetInstanceID'),name='.',t=root,depth=0}
 local q={top}
 local ids,nodes={},{}
 while #q>0 do
  local v=table.remove(q)
  requireThat(not ids[v.id] and v.depth<=80 and #nodes<1600,'模型层级异常。')
  requireThat(not other or not other[v.id],'检测到复用原皮骨骼，已拒绝启动。')
  ids[v.id]=v
  nodes[#nodes+1]=v
  local childCount=number(call(v.t,'get_childCount'),512)
  v.hasChild=childCount>0
  for i=0,childCount-1 do
   local t=call(v.t,'GetChild',INT,i)
   local n=call(t,'get_name')
   requireThat(type(n)=='string' and #n>0 and #n<180,'关节名称无效。')
   q[#q+1]={id=call(t,'GetInstanceID'),name=n,t=t,depth=v.depth+1,parent=v}
  end
 end
 local used,total,bound=0,0,0
 local layout={}
 for slot,p in ipairs(items) do
  local bs=call(p.r,'get_bones')
  local mesh=call(p.r,'get_sharedMesh')
  requireThat(mesh and call(mesh,'GetInstanceID')==p.mesh,'检查中外观资源发生变化。')
  local poses=call(mesh,'get_bindposes')
  local n=number(call(bs,'get_Length'),1024)
  requireThat(n>0 and call(poses,'get_Length')==n and total+n<=2048,'骨槽与绑定矩阵数量不一致。')
  total=total+n
  layout[slot]=n
  for i=0,n-1 do
   local t=requireThat(call(bs,'GetValue',INT,i),'存在空骨槽。')
   local v=requireThat(ids[call(t,'GetInstanceID')],'存在跨模型的骨槽。')
   if not v.slots then v.slots={} end;v.slots[slot]=true
   if not v.used then
    v.used=true;used=used+1
    local matrix=call(poses,'GetValue',INT,i)
    local text=call(matrix,'ToString',STR,'F7')
    local ok,b=pcall(Offset.parse,text)
    if ok then v.bind=b;bound=bound+1 end
   end
  end
 end
 requireThat(bound==used,'缺少可读的绑定姿势。')
 return {nodes=nodes,ids=ids,used=used,total=total,layout=table.concat(layout,',')}
end
-- The independent display is not a player or NPC. Never parent it under the live hero.
local function followRoot(g,S)
 local call=g.invoke
 local p=call(S.src,'get_position',EMPTY)
 local r=call(S.src,'get_rotation',EMPTY)
 call(S.pivot,'SetPositionAndRotation',VQ,p,r)
end
-- Work in the independent preview's local frames. Never change parent links.
-- The stocking rows all have the thigh as their parent, even near the ankle.
local VV={'UnityEngine.Vector3','UnityEngine.Vector3'}
local VF={'UnityEngine.Vector3',F}
local QV={'UnityEngine.Quaternion','UnityEngine.Vector3'}
local QQF={'UnityEngine.Quaternion','UnityEngine.Quaternion',F}
local function math3(g)
 local i=g.invoke
 local v,q=g.find('UnityEngine','Vector3'),g.find('UnityEngine','Quaternion')
 local m={}
 m.p=function(n)return i(n.t,'get_localPosition',EMPTY)end
 m.r=function(n)return i(n.t,'get_localRotation',EMPTY)end
 m.len=function(a)return i(a,'get_magnitude',EMPTY)end
 m.unit=function(a)return i(a,'get_normalized',EMPTY)end
 m.add=function(a,b)return i(v,'op_Addition',VV,a,b)end
 m.sub=function(a,b)return i(v,'op_Subtraction',VV,a,b)end
 m.scale=function(a,b)return i(v,'op_Multiply',VF,a,b)end
 m.dot=function(a,b)return i(v,'Dot',VV,a,b)end
 m.mul=function(a,b)return i(q,'op_Multiply',QQ,a,b)end
 m.turn=function(a,b)return i(q,'op_Multiply',QV,a,b)end
 m.inv=function(a)return i(q,'Inverse',Q,a)end
 m.slerp=function(a,b,t)return i(q,'Slerp',QQF,a,b,t)end
 m.neutral=g.new(q,FFFF,0,0,0,1)
 return m
end
-- Small offsets on the *inner layer of this display only*. Selection is
-- by the full set of renderer slots and by parent. Reject shared controls,
-- every structural node and every branch with descendants.
local function fitSupports(ctx,b,cloth)
 local m=cloth.math
 local hasChild={}
 for _,v in pairs(b) do if v and v.parent then hasChild[v.parent]=true end end
 local count,skipped,stats=0,0,{}
 local supports={}
 local function exclusive(v,parent)
  if not (v and parent and v.parent==parent and v.used and v.slots and v.slots[1]) then return false end
  for slot in pairs(v.slots) do if slot~=1 then return false end end
  if v.hasChild or hasChild[v] then return false end
  return true
 end
 for _,side in ipairs({'Left','Right'}) do
  local upper,knee,ankle=b[side..'UpLeg'],b[side..'Leg'],b[side..'Foot']
  local topAxis,lowAxis=m.unit(m.p(knee)),m.unit(m.p(ankle))
  local upperLen,lowLen=m.len(m.p(knee)),m.len(m.p(ankle))
  local twist=b[side..'UpLegTwist03']
  local adjust=b[side..'UpLegAdjust']
  local function recess(name,parent,axis,length,limit,ratio)
   local v=b[side..name]
   if not exclusive(v,parent) then skipped=skipped+1;return end
   local p=m.p(v)
   -- Rotation of the local parent is accounted for below. No longitudinal
   -- shortening, no scaling of the ankle, pelvis or leg transforms.
   local lateral=m.sub(p,m.scale(axis,m.dot(p,axis)))
   local radius=m.len(lateral)
   if radius<length*.025 or radius>length*.55 then skipped=skipped+1;return end
   local shift=math.min(length*limit,radius*ratio)
   local dest=m.sub(p,m.scale(lateral,shift/radius))
   supports[#supports+1]={v=v,p=dest}
   count=count+1
   stats[#stats+1]=string.format('%s%s %.4f',side:sub(1,1),name,shift)
  end
  recess('BackLegAssist',knee,lowAxis,lowLen,.040,.32)
  recess('BackBelowLegAssist',knee,lowAxis,lowLen,.022,.21)
  if twist and adjust and twist.parent==adjust and adjust.parent==upper then
   local localAxis=m.turn(m.inv(m.mul(m.r(adjust),m.r(twist))),topAxis)
   recess('BackAboveLegAssist',twist,localAxis,upperLen,.024,.22)
  end
  recess('SideUpLegAssist',upper,topAxis,upperLen,.014,.095)
  recess('BackUpLegAssist',upper,topAxis,upperLen,.014,.095)
 end
 cloth.supports=supports
 ctx.log(string.format('内层调整 %d 个，保护或跳过 %d 个。',count,skipped))
 if count>0 then ctx.log('内层偏移 '..table.concat(stats,' ')) end
end
local function prepareCloth(ctx,S,b)
 local m=math3(ctx.game)
 local cloth={math=m,sides={}}
 local count,panels,full,mixed=0,0,0,0
 local pads={Front=.034,Back=.0475,Side=.026,Down=.026}
 local clearance={Front=0,Back=0,Side=0,Down=0}
 local minPitch,rootShift=100,0
 local center=m.scale(m.add(m.p(b.LeftUpLeg),m.p(b.RightUpLeg)),.5)
 local up=m.unit(m.sub(m.p(b.LowerBack),center))
 for _,side in ipairs({'Left','Right'}) do
  local hip,leg,foot=b[side..'UpLeg'],b[side..'Leg'],b[side..'Foot']
  local root=m.p(leg)
  local calf=m.turn(m.r(leg),m.p(foot))
  local axis=m.unit(calf)
  local length=m.len(calf)
  local thigh=m.turn(m.r(hip),root)
  requireThat(length>.02 and length<5 and m.len(thigh)>.02,'膝踝参考长度异常。')
  local sideData={leg=leg,hip=hip,knee=root,groups={},panels={},scale=m.len(thigh),
   invK=m.inv(m.r(leg)),invH=m.inv(m.r(hip)),axis=m.unit(thigh)}
  cloth.sides[#cloth.sides+1]=sideData
  for _,row in ipairs({'Front','Back','Side','Down'}) do
   local prior,prevBand,prevRadius=-100,0,0
   for j=0,13 do
    local v=b[side..'Stocking'..row..string.format('%02d',j)]
    requireThat(v and v.used and v.parent==hip,'袜子控制点与本机记录不一致。')
    local offset=m.sub(m.p(v),root)
    local x=m.dot(offset,axis)/length
    requireThat(x>=prior-.1 and x>=-1.6 and x<=1.35,'袜子控制点次序异常。')
    if j==0 then requireThat(x<-.15,'未识别到袜口。') end
    if j==13 then requireThat(x>.65,'未识别到袜脚。') end
    -- Blend continuously over a wider knee span. Add clearance in the
    -- rest frame, then rotate the offset once. Avoid moving cuff and ankle.
    local u=math.max(0,math.min(1,(x+.245)/.49))
    -- Limit peak slope on the inside of a bend. Smooth, flat endpoints,
    -- a linear middle and no switching between discrete angles.
    local band
    if u<.20 then band=u*u/.32
    elseif u>.80 then band=1-(1-u)*(1-u)/.32
    else band=(u-.10)/.80 end
    local radial=m.sub(offset,m.scale(axis,x*length))
    local radius=m.len(radial)
    local falloff=math.max(0,math.min(1,(math.abs(x)-.046)/.222))
    if row=='Back' then falloff=math.max(0,math.min(1,(math.abs(x)-.085)/.20)) end
    local pad=length*pads[row]*(1-falloff*falloff*(3-2*falloff))
    if j<2 or j>=8 or radius<length*.01 then pad=0 end
    if pad>0 then
     offset=m.add(offset,m.scale(radial,pad/radius))
     clearance[row]=math.max(clearance[row],pad)
    end
    -- Lower bound for adjacent row spacing at 100 degrees, projected
    -- on the mean segment axis. A negative bound is diagnostic only.
    if j>0 then
     local half=math.abs(band-prevBand)*.872664626
     local pitch=(x-prior)*length*math.cos(half)-(radius+pad+prevRadius)*math.sin(half)
     minPitch=math.min(minPitch,pitch)
    end
    prior,prevBand,prevRadius=x,band,radius+pad
    count=count+1
    if band>0 or pad>0 then
     if band==1 then full=full+1 elseif band>0 then mixed=mixed+1 end
     local group=sideData.groups[band] or {}
     group[#group+1]={v=v,offset=offset,rest=m.r(v)}
     sideData.groups[band]=group
    end
   end
  end
  for _,letter in ipairs({'A','B','C'}) do
   local a=b[side..'ClothSkirt'..letter..'01']
   local tip=b[side..'ClothSkirt'..letter..'02']
   requireThat(a and tip and a.parent==b.Hips and tip.parent==a and (tip.used or (a.used and side=='Right' and letter=='B')),'裙摆关节层级不符。')
   local rotation=m.r(a)
   local p=m.p(tip)
   local ray=m.sub(m.add(m.p(a),m.turn(rotation,p)),center)
   local radial=m.sub(ray,m.scale(up,m.dot(ray,up)))
   requireThat(m.len(radial)>.001,'裙摆朝向无法识别。')
   local outer=m.unit(radial)
   local back=m.inv(rotation)
   local waist=m.p(a)
   local waistRay=m.sub(waist,center)
   local waistDir=m.sub(waistRay,m.scale(up,m.dot(waistRay,up)))
   if m.len(waistDir)<.001 then waistDir=outer else waistDir=m.unit(waistDir) end
   local clearanceRoot=sideData.scale*.0235
   local shift=m.scale(waistDir,clearanceRoot)
   rootShift=math.max(rootShift,clearanceRoot)
   sideData.panels[#sideData.panels+1]={v=tip,root=a,single=not tip.used,p=p,rest=m.r(tip),outer=outer,
    waist=m.add(waist,shift),compensate=m.turn(back,shift),
    localOut=m.turn(back,outer),localUp=m.turn(back,up),toHip=rotation,toPanel=back}
   panels=panels+1
  end
 end
 fitSupports(ctx,b,cloth)
 S.cloth=cloth
 ctx.log(string.format('膝圈局部余量 · 前 %.4f 后 %.4f 两侧 %.4f/%.4f，腰 %.4f，100 度投影间距下界 %.5f。',clearance.Front,clearance.Back,clearance.Side,clearance.Down,rootShift,minPitch))
 ctx.log(string.format('袜子控制点 %d，跟小腿 %d，膝盖过渡 %d，跟大腿 %d，裙摆分区 %d。',count,full,mixed,count-full-mixed,panels))
end
-- This entire function is the 2026-12-20 rig, including knee and ankle
-- transitions and all six skirt panels. Optional effects run after it.
local function driveCloth(g,S)
 local c=S.cloth
 local m=c.math
 for _,h in ipairs(c.supports) do
  g.invoke(h.v.t,'set_localPosition',VEC,h.p)
 end
 for _,s in ipairs(c.sides) do
  local bend=m.mul(m.r(s.leg),s.invK)
  if s.flex then s.flex(bend) end
  for band,group in pairs(s.groups) do
   local q=band==1 and bend or (band==0 and m.neutral or m.slerp(m.neutral,bend,band))
   for _,p in ipairs(group) do
    p.expected=m.add(s.knee,m.turn(q,p.offset))
    p.wanted=m.mul(q,p.rest)
    g.invoke(p.v.t,'set_localPosition',VEC,p.expected)
    g.invoke(p.v.t,'set_localRotation',Q,p.wanted)
   end
  end
  -- Taper the transition at zero so the hem starts moving smoothly.
  -- In pelvis space, only displace the fabric outward where a thigh enters
  -- the panel. Subtract the root clearance to avoid double-offsetting the hem.
  local swing=m.mul(m.r(s.hip),s.invH)
  local delta=m.sub(m.turn(swing,s.axis),s.axis)
  for _,p in ipairs(s.panels) do
   local w=math.max(0,math.min(1,m.dot(delta,p.outer)))
   if w<.10 then local t=w/.10;w=w*t*(2-t) end
   local out=m.scale(p.localOut,s.scale*(.036+.155*w))
   local lift=m.scale(p.localUp,s.scale*.048*w)
   g.invoke(p.root.t,'set_localPosition',VEC,p.waist)
   local aim=m.add(p.p,m.sub(m.add(out,lift),p.compensate))
   if p.single then
    -- Right B is skinned at its root only. Keep the adjusted attachment fixed.
    local q=g.invoke(S.quat,'FromToRotation',VV,p.p,aim)
    g.invoke(p.root.t,'set_localRotation',Q,m.mul(p.toHip,q))
   else
    local q=m.mul(m.mul(p.toPanel,m.slerp(m.neutral,swing,.34*w)),p.toHip)
    g.invoke(p.v.t,'set_localPosition',VEC,aim)
    g.invoke(p.v.t,'set_localRotation',Q,m.mul(q,p.rest))
   end
  end
 end
end
-- This positioning constraint lives on the disposable display only. Do not
-- register any callback or component on the actor. Unity supplies translation
-- once; the sampled pelvis offset is always expressed relative to that root.
local function syncPosition(ctx,S)
 local g=ctx.game
 local invoke=g.invoke
 S.step='核对独立位置约束'
 local sourceType=g.find('UnityEngine.Animations','ConstraintSource')
 local constraintType=g.find('UnityEngine.Animations','PositionConstraint')
 requireThat(sourceType and constraintType,'没有位置约束接口。')
 local ok,item=pcall(g.new,sourceType,EMPTY)
 if not ok or not item then
  S.step='准备位置参考'
  local arr=invoke(g.find('System','Array'),'CreateInstance',{'System.Type','System.Int32'},g.reflection_type(sourceType),1)
  item=invoke(arr,'GetValue',INT,0)
 end
 requireThat(item,'无法创建位置参考。')
 S.step='选择米砂原皮为位置参考'
 invoke(item,'set_sourceTransform',{'UnityEngine.Transform'},S.src)
 invoke(item,'set_weight',{F},1)
 S.step='临时支点添加位置约束'
 local c=invoke(S.anchor,'AddComponent',{'System.Type'},g.reflection_type(constraintType))
 requireThat(c,'本机无法创建位置约束。')
 S.constraint=c
 invoke(c,'set_constraintActive',BOOL,false)
 invoke(c,'set_weight',{F},1)
 local idx=invoke(c,'AddSource',{'UnityEngine.Animations.ConstraintSource'},item)
 requireThat(idx==0,'位置参考数量不符。')
 S.step='校准显示支点零偏移'
 local zero=g.new(g.find('UnityEngine','Vector3'),{F,F,F},0,0,0)
 invoke(c,'set_translationOffset',VEC,zero)
 invoke(c,'set_locked',BOOL,true)
 invoke(c,'set_constraintActive',BOOL,true)
 S.step='核对支点位置来源'
 requireThat(invoke(c,'get_sourceCount',EMPTY)==1 and invoke(c,'get_constraintActive',EMPTY),'显示支点未启用。')
 local copy=invoke(c,'GetSource',INT,0)
 local ref=invoke(copy,'get_sourceTransform',EMPTY)
 requireThat(ref and invoke(ref,'GetInstanceID',EMPTY)==S.tid and invoke(copy,'get_weight',EMPTY)>.999,'位置参考不一致。')
 ctx.log('独立支点位置约束已核对，来源 1 个，整身位移交给引擎。')
end
local function drive(g,S)
 local call=g.invoke
 local m=S.cloth.math
 local src=call(S.src,'get_position',EMPTY)
 local dest=call(S.pivot,'get_position',EMPTY)
 local diff=m.sub(dest,src)
 local lag=m.len(diff)
 S.maxLag=math.max(S.maxLag or 0,lag)
 if lag>.4 then S.outOfSync=(S.outOfSync or 0)+1 else S.outOfSync=0 end
 requireThat(S.outOfSync<5,'位置参考已失效。')
 if S.page then call(S.pivot,'set_localScale',VEC,call(S.src,'get_lossyScale',EMPTY)) end
 call(S.pivot,'set_rotation',Q,call(S.src,'get_rotation',EMPTY))
 for _,link in ipairs(S.links) do
  local r=call(link.src.t,'get_rotation',EMPTY)
  if link.q then r=call(S.quat,'op_Multiply',QQ,r,link.q) end
  if link.drivePosition then
   local hip=call(link.src.t,'get_position',EMPTY)
   call(link.dst.t,'SetPositionAndRotation',VQ,m.add(hip,diff),r)
  else
   call(link.dst.t,'set_rotation',Q,r)
  end
 end
 if S.contact then Contact.before(g,S) end
 driveCloth(g,S)
 S.collisionActive,S.inertiaActive=false,false
 if S.step=='跟随' and S.contact and S.options and (S.options.collision or S.options.inertia) then
  if Contact.drive(g,S,S.contactDt) then
   S.collisionActive,S.inertiaActive=S.options.collision,S.options.inertia
  end
 end
end
local function displayStatus(g,items)
 local present,vis,clothes=0,0,0
 for _,p in ipairs(items) do
  local r=p.r
  if safe(g,r,'get_enabled') and safe(g,safe(g,r,'get_sharedMesh'),'GetInstanceID')==p.mesh then
   present=present+1
   if safe(g,r,'get_isVisible') then vis=vis+1;if p.group==5 then clothes=clothes+1 end end
  end
 end
 return present,vis,clothes
end
local function note(S,v)
 if Contact then
  local mesh=S.patchPhase=='building' and '准备中' or S.patchPhase=='failed' and '未通过' or S.labPatched and '开' or '关'
  return string.format('基础跟随 · 裙摆碰撞%s · 补面%s · 惯性%s · 可见 %d/10。F8 还原。',S.collisionActive and '开' or '关',mesh,S.inertiaActive and '开' or '关',v)
 end
 return string.format('独立骨架 12 · %s同步 %d 个关节，睡衣可见 %d/10。按 F8 还原。',roomOnly and '本次跟随，' or autoToken and '自动跟随，' or '',#S.links,v)
end
local function initDisplay(ctx,S)
 local g=ctx.game
 local call=g.invoke
 S.step='创建空的显示支点'
 S.anchor=g.new(S.GO,STR,S.page and 'MetsaAtelierUiFollower' or 'MetsaAtelierFollower')
 call(S.anchor,'SetActive',BOOL,false)
 S.pivot=call(S.anchor,'get_transform',EMPTY)
 S.anchorId=call(S.anchor,'GetInstanceID',EMPTY)
 S.pivotId=call(S.pivot,'GetInstanceID',EMPTY)
 followRoot(g,S)
 call(S.pivot,'set_localScale',VEC,call(S.src,'get_lossyScale',EMPTY))
 S.step='建立游戏内的独立外观实例'
 local obj=requireThat(call(S.handle,'InstantiateSync',TP,S.pivot,false),'无法创建本地显示实例。')
 S.object=obj
 S.dst=call(obj,'get_transform',EMPTY)
 S.displayId=call(obj,'GetInstanceID',EMPTY)
 S.destId=call(S.dst,'GetInstanceID',EMPTY)
 requireThat(call(call(S.dst,'get_parent',EMPTY),'GetInstanceID',EMPTY)==call(S.pivot,'GetInstanceID',EMPTY),'独立外观未正确挂接。')
 requireThat(call(S.dst,'GetInstanceID',EMPTY)~=S.tid and call(obj,'GetInstanceID',EMPTY)~=S.id,'拒绝操作源模型。')
 call(obj,'set_name',STR,S.page and 'MetsaAtelierUiDisplay' or 'MetsaAtelierDisplay')
 S.step='隔离非显示组件'
 local disabled=0
 each(g,all(g,obj,'Collider'),128,function(c)call(c,'set_enabled',BOOL,false) end)
 requireThat(call(all(g,obj,'Rigidbody'),'get_Length',EMPTY)==0,'外观含有刚体，本次不启用。')
 each(g,all(g,obj,'Behaviour'),192,function(b)
  local name=call(call(b,'GetType',EMPTY),'get_Name',EMPTY)
  if name=='BiologyAvatar' then
   requireThat(not S.view,'重复的显示组件。');S.view=b
  else
   call(b,'set_enabled',BOOL,false)
   disabled=disabled+1
  end
 end)
 requireThat(S.view and call(S.view,'GetInstanceID',EMPTY)~=S.aid,'未取得独立的穿着组件。')
 local layer=call(call(S.base[1].r,'get_gameObject',EMPTY),'get_layer',EMPTY)
 call(S.anchor,'set_layer',INT,layer)
 call(obj,'set_layer',INT,layer)
 each(g,all(g,obj,'Renderer'),96,function(r)
  call(call(r,'get_gameObject',EMPTY),'set_layer',INT,layer)
  call(r,'set_forceRenderingOff',BOOL,true)
 end)
 S.step='初始化独立衣装'
 call(obj,'SetActive',BOOL,true)
 call(S.anchor,'SetActive',BOOL,true)
 wait(ctx,S)
 if not safe(g,S.view,'get_partModel') then call(S.view,'Init',EMPTY) end
 requireThat(safe(g,S.view,'get_partModel'),'衣装组件未能初始化。')
 S.step='选择试穿细节级别'
 call(S.view,'UsePreviewLodLevelByInt',{'System.Int32','System.Boolean'},0,true)
 local init=parts(g,S.view)
 for _,s in ipairs(slots) do requireThat(init[s.want],'专属睡衣组件未匹配。') end
 local _,count=receipt(g,init)
 if count<10 then call(S.view,'UpdateAllPart',BOOL,true) end
 local n,m=0,0
 for i=1,380 do
  wait(ctx,S)
  if (S.fast and i<=4) or i%4==0 then
   n,m=receipt(g,parts(g,S.view))
   if n==10 and m==10 then break end
  end
 end
 requireThat(n==10 and m==10,'独立睡衣只有 '..m..'/10 个网格就绪，原皮保留。')
 S.views=collect(g,parts(g,S.view),true)
 requireThat(#S.views==10,'睡衣显示不完整。')
 for _,p in ipairs(S.views) do
  call(call(p.r,'get_gameObject',EMPTY),'set_layer',INT,layer)
  call(p.r,'set_updateWhenOffscreen',BOOL,true)
  pcall(call,p.r,'set_allowOcclusionWhenDynamic',BOOL,false)
  call(p.r,'set_forceRenderingOff',BOOL,true)
 end
 ctx.log('独立模型就绪，禁用 '..disabled..' 个非显示行为。')
end
local function hideOriginal(ctx,S)
 local g=ctx.game
 local shown=0
 for _,p in ipairs(S.base) do
  requireThat(safe(g,p.r,'get_enabled') and safe(g,safe(g,p.r,'get_sharedMesh'),'GetInstanceID')==p.mesh,'原皮网格发生变化。')
  if g.invoke(p.r,'get_forceRenderingOff',EMPTY)==false then
   S.hidden[#S.hidden+1]=p
   g.invoke(p.r,'set_forceRenderingOff',BOOL,true)
   shown=shown+1
  end
 end
 requireThat(shown>0,'原皮处于隐藏状态，本次不启用。')
end
-- These are structural parents, often absent from Renderer.bones. Only allow
-- the four live-verified, unique and continuous paths on these two exact rigs.
local function limbs(ctx,mapping,source,target)
 local function unique(r)
  local t={}
  for _,v in ipairs(r.nodes) do
   if t[v.name]==nil then t[v.name]=v else t[v.name]=false end
  end
  return t
 end
 local a,b=unique(source),unique(target)
 local links=mapping.pairs
 local paired={}
 for _,v in ipairs(links) do paired[v.dst]=v.src end
 local added=0
 local function chain(names)
  local lastA,lastB
  for _,name in ipairs(names) do
   local src,dst=a[name],b[name]
   requireThat(src and dst and (not lastA or (src.parent==lastA and dst.parent==lastB)),'米砂动作层级不符，已停止。')
   if paired[dst] then
    requireThat(paired[dst]==src,'动作对应冲突。')
   else
    links[#links+1]={src=src,dst=dst,identity=true,bridge=true}
    paired[dst]=src
    added=added+1
   end
   lastA,lastB=src,dst
  end
 end
 for _,s in ipairs({'Left','Right'}) do
  chain({'Hips','LowerBack','Spine','Spine1',s..'Shoulder',s..'Arm',s..'ForeArm',s..'Hand'})
  chain({'Hips',s..'UpLeg',s..'Leg',s..'Foot'})
 end
 requireThat(paired[b.Hips]==a.Hips,'骨盆关联缺失。')
 table.sort(links,function(x,y)
  if x.dst.depth~=y.dst.depth then return x.dst.depth<y.dst.depth end
  return x.dst.name<y.dst.name
 end)
 ctx.log('连续动作链 4/4，补齐 '..added..' 个躯干和四肢关节。')
 return b
end
local function sample(ctx,S)
 local g=ctx.game
 local ok,angle,dist,moved=pcall(function()
  local worst,reach,change=0,0,0
  local vector=g.find('UnityEngine','Vector3')
  for _,v in ipairs(S.links) do
   local name=v.src.name
   if name:match('Hand$') or name:match('Foot$') then
    local x,y=g.invoke(v.src.t,'get_position',EMPTY),g.invoke(v.dst.t,'get_position',EMPTY)
    local d=g.invoke(vector,'Distance',{'UnityEngine.Vector3','UnityEngine.Vector3'},x,y)
    reach=math.max(reach,d)
   end
   if v.bridge or name:match('Hand$') or name:match('Foot$') then
    local r=g.invoke(v.src.t,'get_rotation',EMPTY)
    if v.baseline then
     change=math.max(change,g.invoke(S.quat,'Angle',QQ,v.baseline,r))
     v.baseline=nil
    elseif S.ticks==24 then v.baseline=r end
    if v.q then r=g.invoke(S.quat,'op_Multiply',QQ,r,v.q) end
    local delta=g.invoke(S.quat,'Angle',QQ,r,g.invoke(v.dst.t,'get_rotation',EMPTY))
    worst=math.max(worst,delta)
   end
  end
  return worst,reach,change
 end)
 if ok then ctx.log(string.format('关节检查 · 最大角差 %.3f 度，手脚末端最大间距 %.4f 个场景单位。',angle,dist))
 else ctx.log('当前版本不提供角差或距离读数。') end
 if ok and S.ticks==180 then ctx.log(string.format('两次采样间，源关节最大旋转变化 %.3f 度。',moved)) end
end
local function inventory(ctx,S,target)
 local g=ctx.game
 local seen,actual={},{}
 for _,p in ipairs(S.base) do seen[p.id]=true end
 local source=safe(g,S.src,'get_gameObject')
 each(g,all(g,source,'Renderer'),120,function(r)
  if not seen[safe(g,r,'GetInstanceID')] and safe(g,r,'get_enabled') and
     safe(g,r,'get_forceRenderingOff')==false and safe(g,safe(g,r,'get_gameObject'),'get_activeInHierarchy') then
   local mesh=safe(g,r,'get_sharedMesh')
   actual[#actual+1]=(safe(g,safe(g,r,'GetType'),'get_Name') or '?')..'/'..tostring(safe(g,mesh,'get_vertexCount') or 0)..'/'..tostring(safe(g,r,'get_isVisible'))
  end
 end)
 ctx.log('额外原皮渲染 '..#actual..' '..table.concat(actual,' '))
 local active={}
 each(g,all(g,S.object,'Behaviour'),192,function(b)
  if safe(g,b,'get_enabled') then active[#active+1]=safe(g,safe(g,b,'GetType'),'get_Name') or '?' end
 end)
 ctx.log('持续启用组件 '..table.concat(active,' '))
 for i=1,5 do
  local p=S.views[i]
  local mesh=safe(g,p.r,'get_sharedMesh')
  local stock,leg,body,skirt,details=0,0,0,0,{}
  for _,v in ipairs(target.nodes) do
   if v.slots and v.slots[i] then
    local n=v.name
    if n:find('Stocking') then stock=stock+1
    elseif n:find('Leg') then leg=leg+1
    elseif n:find('Skirt') then skirt=skirt+1
    else body=body+1 end
    if not n:match('^Right') and (i==2 or i==3 or n:find('Leg') or n:find('Skirt')) and not n:find('Stocking') then
     details[#details+1]=n:gsub('^Left','')
    end
   end
  end
  table.sort(details)
  ctx.log(string.format('衣物分层 %d 袜 %d 腿 %d 裙 %d 其他 %d 可读 %s',i,stock,leg,skirt,body,tostring(safe(g,mesh,'get_isReadable'))))
  for j=1,#details,12 do ctx.log('参与层 '..i..' '..table.concat(details,',',j,math.min(j+11,#details))) end
 end
end
local function checkCloth(ctx,S)
 local m=S.cloth.math
 local maxPos,maxRot,n=0,0,0
 for _,s in ipairs(S.cloth.sides) do
  for _,group in pairs(s.groups) do
   for _,p in ipairs(group) do
    if p.expected and p.v.name:find('Back') then
     maxPos=math.max(maxPos,m.len(m.sub(m.p(p.v),p.expected)))
     maxRot=math.max(maxRot,ctx.game.invoke(S.quat,'Angle',QQ,m.r(p.v),p.wanted))
     n=n+1
    end
   end
  end
 end
 local errorMax=0
 for _,h in ipairs(S.cloth.supports) do
  errorMax=math.max(errorMax,m.len(m.sub(m.p(h.v),h.p)))
 end
 ctx.log(string.format('内层复核 %d 个，帧间偏移 %.6f。',#S.cloth.supports,errorMax))
 ctx.log(string.format('后侧覆写检查 %d 个，帧间偏移 %.6f，角差 %.3f。',n,maxPos,maxRot))
end
-- Apply a local radius correction only through this disposable display's
-- inner renderer. No shared mesh, actor, garment or movement links are edited.
local function fitInside(ctx,S,rig,b)
 local g=ctx.game
 local invoke=g.invoke
 local v3=g.find('UnityEngine','Vector3')
 local function vec(x,y,z)return g.new(v3,{F,F,F},x,y,z) end
 local m=S.cloth.math
 local object=S.object
 local display=S.views[1]
 local render=display.r
 requireThat(display.group==5 and invoke(object,'GetInstanceID',EMPTY)~=S.id,'内层归属不明。')
 local function own()
  local tr=invoke(invoke(render,'get_gameObject',EMPTY),'get_transform',EMPTY)
  requireThat(rig.ids[invoke(tr,'GetInstanceID',EMPTY)] and invoke(render,'GetInstanceID',EMPTY)==display.id,'该网格不属于独立显示。')
  for _,p in ipairs(S.base) do requireThat(p.id~=display.id,'原皮网格引用冲突。') end
  for i=2,#S.views do requireThat(S.views[i].id~=display.id,'衣装网格重复。') end
 end
 own()
 local zero,up=vec(0,0,0),vec(0,1,0)
 local function child(name,parent)
  local node=g.new(S.GO,STR,name)
  local ok,t=pcall(function()
   local x=invoke(node,'get_transform',EMPTY)
   invoke(x,'SetParent',TP,parent,false)
   return x
  end)
  if not ok then
   pcall(invoke,S.objectType,'Destroy',OBJ,node)
   error('独立内层支点创建失败。',0)
  end
  return t
 end
 local arr=invoke(render,'get_bones',EMPTY)
 local n=number(invoke(arr,'get_Length',EMPTY),512)
 local plans={}
 local inner={Leg=.63,LegTwist01=.65,LegTwist02=.80,LegTwist03=.80,
  UpLegTwist03=.67,UpLegTwist02=.91,BackLegAssist=.61,FrontLegAssist=.84,
  BackAboveLegAssist=.66,FrontAboveLegAssist=.88,BackBelowLegAssist=.65,FrontBelowLegAssist=.88}
 local extra={Leg=.16,LegTwist01=.14,UpLegTwist03=.14,BackLegAssist=.17,FrontLegAssist=.11,
  BackAboveLegAssist=.16,FrontAboveLegAssist=.10,BackBelowLegAssist=.16,FrontBelowLegAssist=.10}
 local flex={Left={},Right={}}
 for _,side in ipairs({'Left','Right'}) do
  local h,k,f=b[side..'UpLeg'],b[side..'Leg'],b[side..'Foot']
  for nm,factor in pairs(inner) do
   local target=b[side..nm]
   if target and target.used and target.slots and target.slots[1] then
    local unique=true
    -- The ankle twist also drives the sock. Only redirect its inner array slot.
    for other in pairs(target.slots) do
     if other~=1 and not (other==2 and nm=='LegTwist03') then unique=false end
    end
    if unique then
     local upper=nm:find('UpLeg') or nm:find('Above')
     plans[target.id]={start=upper and h or k,finish=upper and k or f,factor=factor,side=side,nm=nm}
    end
   end
  end
 end
 local edits,expect={},{}
 S.innerIds,S.innerCount={},n
 local valid={Left=0,Right=0}
 for i=0,n-1 do
  local bone=invoke(arr,'GetValue',INT,i)
  local id=invoke(bone,'GetInstanceID',EMPTY)
  expect[i]=id
  local plan=plans[id]
  if plan then
   S.step='计算内层截面'
   local a=invoke(bone,'InverseTransformPoint',VEC,invoke(plan.start.t,'get_position',EMPTY))
   local endp=invoke(bone,'InverseTransformPoint',VEC,invoke(plan.finish.t,'get_position',EMPTY))
   local seg=m.sub(endp,a)
   local length=m.len(seg)
   requireThat(length>.02 and length<5,'内层参考点间距异常。')
   local axis=m.unit(seg)
   local center=m.sub(a,m.scale(axis,m.dot(a,axis)))
   requireThat(m.len(center)<.6*length,'内层截面偏离肢段。')
   local q=invoke(S.quat,'FromToRotation',VV,up,axis)
   local k=plan.factor
   edits[#edits+1]={i=i,t=bone,pos=m.scale(center,1-k),q=q,scale=vec(k,1,k),center=center,k=k,side=plan.side,extra=extra[plan.nm]}
   valid[plan.side]=valid[plan.side]+1
  end
 end
 requireThat(valid.Left>=1 and valid.Right>=1,'未定位独立内层的双膝。')
 S.step='建立内层局部支点'
 for _,d in ipairs(edits) do
  local axis=child('MetsaSleeveAxis',d.t)
  local tip=child('MetsaSleeveTip',axis)
  invoke(axis,'set_localPosition',VEC,d.pos)
  invoke(axis,'set_localRotation',Q,d.q)
  invoke(axis,'set_localScale',VEC,d.scale)
  invoke(tip,'set_localPosition',VEC,zero)
  invoke(tip,'set_localRotation',Q,m.inv(d.q))
  if d.extra then
   d.axis=axis
   local list=flex[d.side]
   list[#list+1]=d
  end
  expect[d.i]=invoke(tip,'GetInstanceID',EMPTY)
  S.innerIds[d.i]=expect[d.i]
  S.step='配置内层局部骨槽'
  invoke(arr,'SetValue',{'System.Object','System.Int32'},tip,d.i)
 end
 S.step='提交独立内层显示'
 own()
 invoke(render,'set_bones',{'UnityEngine.Transform[]'},arr)
 local check=invoke(render,'get_bones',EMPTY)
 requireThat(invoke(check,'get_Length',EMPTY)==n,'内层骨槽数改变。')
 for i=0,n-1 do
  local t=invoke(check,'GetValue',INT,i)
  requireThat(t and invoke(t,'GetInstanceID',EMPTY)==expect[i],'内层显示回读不一致。')
 end
 for i,side in ipairs({'Left','Right'}) do
  local list=flex[side]
  local prev=0
  local reported=false
  S.cloth.sides[i].flex=function(bend)
   local angle=invoke(S.quat,'Angle',QQ,m.neutral,bend)
   local u=math.max(0,math.min(1,(angle-12)/65))
   local w=u*u*(3-2*u)
   if math.abs(w-prev)<.003 and (w==prev or (w~=1 and w~=0)) then return end
   prev=w
   for _,d in ipairs(list) do
    local k=d.k-d.extra*w
    invoke(d.axis,'set_localPosition',VEC,m.scale(d.center,1-k))
    invoke(d.axis,'set_localScale',VEC,vec(k,1,k))
   end
   if not reported and angle>=42 then
    ctx.log(string.format('屈膝补偿 %s %.1f 度，系数 %.3f，独立支点 %d。',side,angle,w,#list))
    reported=true
   end
  end
 end
 ctx.log(string.format('独立内层径向校正 左 %d 右 %d，回读 %d/%d，轴长比例 1。',valid.Left,valid.Right,n,n))
end
local function qualified(g,views)
 local shown={[2]=0,[3]=0,[5]=0}
 local total=0
 for _,p in ipairs(views) do
  local r=p.r
  if safe(g,r,'GetInstanceID')~=p.id or not safe(g,r,'get_enabled') or
   safe(g,safe(g,r,'get_sharedMesh'),'GetInstanceID')~=p.mesh or
   not safe(g,r,'get_sharedMaterial') or safe(g,r,'get_forceRenderingOff')~=false or
   not safe(g,safe(g,r,'get_gameObject'),'get_activeInHierarchy') then return false end
  if safe(g,r,'get_isVisible') then shown[p.group]=shown[p.group]+1;total=total+1 end
 end
 return total>=7 and shown[5]>=2 and shown[2]>=1 and shown[3]>=2
end
local function matchesBase(g,S,map)
 if not same(g,S) or safe(g,component(g,S.src),'GetInstanceID')~=S.aid then return false end
 local fresh=collect(g,map,false)
 if #fresh~=8 then return false end
 for i,p in ipairs(fresh) do
  local old=S.base[i]
  if old.id~=p.id or old.mesh~=p.mesh or not safe(g,p.r,'get_enabled') or
     not safe(g,p.r,'get_sharedMaterial') then return false end
 end
 for _,s in ipairs(slots) do if map[s.want] then return false end end
 return true
end
local function repair(ctx,S)
 local g=ctx.game
 if #S.hidden~=8 or not qualified(g,S.views) or not matchesBase(g,S,parts(g,S.avatar)) or
    safe(g,S.constraint,'get_constraintActive')~=true or S.seen~=activeSession(ctx) then return false end
 if S.lastRepair and S.elapsed-S.lastRepair<2 then
  if S.repeats>=2 then return false end
 else S.repeats=0 end
 for i,p in ipairs(S.hidden) do
  if p~=S.base[i] or p.restored or safe(g,p.r,'GetInstanceID')~=p.id then return false end
 end
 local changed=0
 for _,p in ipairs(S.hidden) do
  if safe(g,p.r,'get_forceRenderingOff')==false then
   g.invoke(p.r,'set_forceRenderingOff',BOOL,true)
   changed=changed+1
  end
  if safe(g,p.r,'get_forceRenderingOff')~=true then return false end
 end
 S.lastRepair,S.repeats=S.elapsed,S.repeats+1
 ctx.log('同实例显隐已恢复 '..changed..' 个，保留独立骨架。')
 return true
end
-- A single confirmed local handle belongs to S. No global pool and no
-- cross-scene persistence flag. Never keep a display active while parked.
local function localAsset(g,h)
 if not h or safe(g,h,'get_IsValid')~=true or safe(g,h,'get_IsDone')~=true then return false end
 local name=safe(g,safe(g,h,'get_AssetObject'),'get_name')
 return type(name)=='string' and name:lower():gsub('%.prefab$','')==DORM
end
local function ownedDisplay(g,S)
 if not S.anchor or not S.object or not S.constraint or not S.cloth or not S.links or not S.innerIds
  or not S.views or #S.views~=10 or S.removing then return false end
 if alive(g,S.anchor)~=true or alive(g,S.object)~=true then return false end
 return safe(g,S.anchor,'GetInstanceID')==S.anchorId and safe(g,S.object,'GetInstanceID')==S.displayId and
  safe(g,safe(g,S.dst,'get_parent'),'GetInstanceID')==safe(g,S.pivot,'GetInstanceID')
end
local function stillBound(g,S,map)
 if not ownedDisplay(g,S) or not matchesBase(g,S,map) then return false end
 if safe(g,S.anchor,'get_activeSelf')~=false or safe(g,S.constraint,'get_sourceCount')~=1 or
    safe(g,S.constraint,'get_constraintActive')~=true then return false end
 local ref=g.invoke(S.constraint,'GetSource',INT,0)
 if safe(g,safe(g,ref,'get_sourceTransform'),'GetInstanceID')~=S.tid then return false end
 if safe(g,S.pivot,'GetInstanceID')~=S.pivotId or safe(g,S.dst,'GetInstanceID')~=S.destId then return false end
 for _,link in ipairs(S.links) do
  if safe(g,link.src.t,'GetInstanceID')~=link.src.id or safe(g,link.dst.t,'GetInstanceID')~=link.dst.id then return false end
 end
 local a=safe(g,S.views[1].r,'get_bones')
 if safe(g,a,'get_Length')~=S.innerCount then return false end
 for i,id in pairs(S.innerIds) do
  if safe(g,g.invoke(a,'GetValue',INT,i),'GetInstanceID')~=id then return false end
 end
 return true
end
local function wake(ctx,S)
 local g=ctx.game
 if not S.fast or not S.parked or not localAsset(g,S.handle) then return false end
 local rt,_,id=current(g)
 local av=component(g,rt)
 local map=parts(g,av)
 if S.identity~=fingerprint(g,rt,id,av,map) then return false end
 original(g,map,true)
 if not stillBound(g,S,map) then return false end
 local fresh=collect(g,map,false)
 local layer=safe(g,safe(g,fresh[1].r,'get_gameObject'),'get_layer')
 if layer==nil or safe(g,S.anchor,'get_layer')~=layer then return false end
 S.hidden,S.base={},fresh
 S.outOfSync,S.maxLag,S.watch,S.noWatch,S.noClothes=0,0,nil,nil,0
 S.repeats,S.lastRepair,S.retryable,S.suspended=0,nil,nil,nil
 -- The existing constraint remains the sole translation driver on wake.
 g.invoke(S.pivot,'set_localScale',VEC,g.invoke(rt,'get_lossyScale',EMPTY))
 for _,p in ipairs(S.views) do
  if safe(g,p.r,'GetInstanceID')~=p.id or safe(g,p.r,'get_forceRenderingOff')~=true then return false end
 end
 g.invoke(S.anchor,'SetActive',BOOL,true)
 local views=collect(g,parts(g,S.view),true)
 if #views~=10 or safe(g,S.constraint,'get_constraintActive')~=true then return false end
 for i,p in ipairs(views) do
  if p.id~=S.views[i].id or p.mesh~=S.views[i].mesh or not safe(g,p.r,'get_enabled') then return false end
 end
 S.parked=nil
 if S.contact then Contact.reset(S) end
 S.patchPhase,S.optionRevision=nil,nil
 S.contactDt=nil
 return true
end
-- The temporary mask is owned independently of the parked display. It must
-- survive a yield during replacement and be reachable by every cancellation.
local function restoreEntries(g,entries)
 local bad=false
 for _,p in ipairs(entries or {}) do
  local exists=alive(g,p.r)
  if not p.restored and (exists==nil or (exists and safe(g,p.r,'GetInstanceID')~=p.id)) then
   bad=true
  elseif not p.restored and exists then
   if safe(g,p.r,'get_forceRenderingOff')==false or
      (pcall(g.invoke,p.r,'set_forceRenderingOff',BOOL,false) and safe(g,p.r,'get_forceRenderingOff')==false) then
    p.restored=true
   else bad=true end
  end
 end
 return not bad
end
function L.uncover(ctx,S)
 local mask=S.cover
 if not mask then return true end
 if not restoreEntries(ctx.game,mask.entries) then return false end
 S.cover=nil
 pcall(ctx.log,'首帧隐藏已撤销，已检查 '..#mask.entries..' 个原皮部件。')
 return true
end
function L.cover(ctx,S,ticket,key)
 local g=ctx.game
 local w=world(g)
 if S.cover or (S.hidden and #S.hidden>0) or not S.seen or S.seen=='' or
    S.seen~=activeSession(ctx) or type(w)~='number' or w<=0 then return false end
 if ticket and (ticket.world~=w or ticket.session~=S.seen or type(key)~='string' or key=='') then return false end
 local rt,_,id=current(g)
 local av=component(g,rt)
 local map=parts(g,av)
 original(g,map,true)
 local identity=fingerprint(g,rt,id,av,map)
 if key and key~=identity then return false end
 local snapshot=collect(g,map,false)
 if #snapshot~=8 then return false end
 local ids={}
 for _,p in ipairs(snapshot) do
  if ids[p.id] or safe(g,p.r,'get_forceRenderingOff')~=false or
     not safe(g,p.r,'get_enabled') or not safe(g,p.r,'get_sharedMaterial') then return false end
  ids[p.id]=true
 end
 local mask={entries={},world=w,identity=identity,age=0,frames=0}
 S.cover=mask
 S.fast,S.identity=true,identity
 local ok=pcall(function()
  for i,p in ipairs(snapshot) do
   requireThat(safe(g,p.r,'GetInstanceID')==p.id and safe(g,p.r,'get_forceRenderingOff')==false and
    safe(g,safe(g,p.r,'get_sharedMesh'),'GetInstanceID')==p.mesh,'原皮组件变化中。')
   -- Register ownership before the call, including failures after a write.
   mask.entries[i]=p
   g.invoke(p.r,'set_forceRenderingOff',BOOL,true)
   requireThat(safe(g,p.r,'get_forceRenderingOff')==true,'原皮显隐回读失败。')
  end
 end)
 if not ok then L.uncover(ctx,S);return false end
 pcall(ctx.log,'首帧已隐藏原皮 8/8，开始准备独立显示。')
 return true
end
local function maskIntact(g,S)
 local c=S.cover
 if not c or c.world~=world(g) or #c.entries~=8 or c.identity~=S.identity or not S.base or #S.base~=8 then return false end
 for i,p in ipairs(c.entries) do
  if p.id~=S.base[i].id or p.mesh~=S.base[i].mesh or safe(g,p.r,'GetInstanceID')~=p.id or
    safe(g,p.r,'get_forceRenderingOff')~=true or safe(g,safe(g,p.r,'get_sharedMesh'),'GetInstanceID')~=p.mesh then return false end
 end
 return true
end
local function discardParked(ctx,S)
 -- A changed actor must get a fresh binding. Keep just the verified asset.
 local seen,identity,count,mask=S.seen,S.identity,S.fastFrames,S.cover
 S.suspended=nil
 for i=1,36 do
  local done,carry,status=L.clear(ctx,S,true,true)
  if done then
   for k in pairs(S) do
    if k~='cover' and k~='slow' and k~='baselineSlots' and k~='baselineUsed' then S[k]=nil end
   end
   if type(carry)=='table' then for k,v in pairs(carry) do S[k]=v end end
   S.seen,S.identity,S.fastFrames,S.fast,S.cover=seen,identity,count,true,mask
   return
  end
  requireThat(status=='pending','旧显示未释放。')
  coroutine.yield()
  requireThat(activeSession(ctx)==seen and world(ctx.game)==S.world,'原场景已改变。')
 end
 error('显示回收尚未完成。',0)
end
local function hideProbe(g,S,off)
 if not ownedDisplay(g,S) then return false end
 for _,p in ipairs(S.views) do
  if safe(g,p.r,'GetInstanceID')~=p.id or not pcall(g.invoke,p.r,'set_forceRenderingOff',BOOL,off)
    or safe(g,p.r,'get_forceRenderingOff')~=off then return false end
 end
 return true
end
function L.pauseProbe(ctx,S)
 if Patch then Patch.sync(ctx,S,false,false) end
 if not hideProbe(ctx.game,S,true) then return false end
 S.probeWait,S.probeFrames=0,0
 return true
end
local function reveal(ctx,S,target)
 local g=ctx.game
 S.step='验证跟随'
 drive(g,S)
 S.probeWait,S.probeFrames=nil,0
 if S.slow and S.baselineSlots then
  requireThat(L.pauseProbe(ctx,S),'不能确认后台显示归属。')
 else
  for _,p in ipairs(S.views) do g.invoke(p.r,'set_forceRenderingOff',BOOL,false) end
 end
 local stable,vis,peak=0,0,0
 local needed=S.fast and 2 or 4
 local retries=0
 for i=1,(S.baselineSlots and 720 or 105) do
  wait(ctx,S)
  drive(g,S)
  if S.baselineSlots and (S.slow or i%3==0) then
   local ok,unchanged=pcall(function()return matchesBase(g,S,parts(g,S.avatar)) end)
   if not ok or not unchanged then
    S.retryable=S.world==world(g)
    error('验证期间原皮部件发生变化，重新匹配。',0)
   end
  end
  if S.probeWait~=nil then
   stable=0
   if original(g,parts(g,S.avatar),true)>0 then S.probeWait=S.probeWait+1 else S.probeWait=0 end
   if S.probeWait>=(retries==0 and 2 or 9) then
    requireThat(hideProbe(g,S,false),'独立显示无法恢复。')
    S.probeWait,S.probeFrames=nil,0
   end
  else
  local n,v=displayStatus(g,S.views)
  peak=math.max(peak,v);vis=v
  local ok=n==10 and v>=7
  if S.fast and ok then
   ok=qualified(g,S.views) and (S.cover~=nil or original(g,parts(g,S.avatar),true)>0)
  end
  if ok then stable=stable+1 else stable=0 end
  if stable>=needed and (S.fast or v==10 or i>=25) then break end
  if S.slow and S.baselineSlots then
   S.probeFrames=S.probeFrames+1
   if not ok and (v>0 or S.probeFrames>=7) then
    requireThat(L.pauseProbe(ctx,S),'独立显示无法暂挂。')
    retries=retries+1
    if retries>=8 then S.retryable=false;error('当前镜头迟迟未能显示衣物，保留原皮。',0) end
   end
  end
  end
 end
 local counts={[5]=0,[2]=0,[3]=0}
 local detail={}
 for i,p in ipairs(S.views) do
  local r=p.r
  local go=safe(g,r,'get_gameObject')
  local hasMat=safe(g,r,'get_sharedMaterial')~=nil
  local show=safe(g,r,'get_isVisible')
  if show then counts[p.group]=counts[p.group]+1 end
  local mesh=safe(g,r,'get_sharedMesh')
  local active=safe(g,go,'get_activeInHierarchy')
  local layer=safe(g,go,'get_layer')
  local bs=safe(g,r,'get_bones')
  detail[#detail+1]=string.format('%d/%s/%s/%s/%s',safe(g,bs,'get_Length') or 0,layer or '?',active and 1 or 0,hasMat and 1 or 0,show and 1 or 0)
  requireThat(mesh and active and hasMat,'部件 '..i..' 的显示资源不完整。')
 end
 ctx.log('骨槽/层/活动/材质/可见 '..table.concat(detail,' '))
 requireThat(counts[5]>=2 and counts[2]>=1 and counts[3]>=2 and stable>=needed,'独立外观未稳定显示，可见峰值 '..peak..'/10，已保留原皮。')
 S.step='临时隐藏原皮'
 local map=parts(g,S.avatar)
 original(g,map,S.cover~=nil)
 requireThat(matchesBase(g,S,map),'原皮网格发生变化。')
 if S.cover then
  requireThat(maskIntact(g,S),'原皮网格发生变化。')
  local age=S.cover.age
  pcall(ctx.log,string.format('准备回调 %d，源检查 %d，目标检查 %d。',S.fastFrames or 0,S.sourceFrames or 0,S.targetFrames or 0))
  S.hidden,S.cover=S.base,nil
  pcall(ctx.log,string.format('首帧隐藏已交接，等待 %.3f 秒，独立显示 %d/10。',age,vis))
 else
  hideOriginal(ctx,S)
 end
 if target and not S.fast then
  local ok=pcall(inventory,ctx,S,target)
  if not ok then ctx.log('分层统计暂不可用。') end
 end
 if S.slow then pcall(ctx.log,'后台续穿已交接，原皮与睡衣均已复核。') end
 S.slow,S.proven,S.probeWait,S.probeFrames=nil,nil,nil,nil
 S.ticks,S.missing,S.vis,S.elapsed=0,0,vis,0
 S.step='跟随'
 return note(S,vis)
end
local function start(ctx,S)
 local g=ctx.game
 S.step='核对原皮'
 requireThat(S.seen and S.seen==activeSession(ctx),'请确认本次已穿的米砂睡衣。')
 if S.parked then
  local ok,ready=pcall(wake,ctx,S)
  if ok and ready then
   wait(ctx,S)
   ctx.log('常驻命中，复用睡衣实例和独立骨架。')
   return reveal(ctx,S,nil)
  end
  ctx.log('模型已替换，重新绑定独立骨架。')
  discardParked(ctx,S)
  S.step='核对原皮'
 end
 if S.cover and S.cover.world~=world(g) then error('原场景已改变。',0) end
 local rt,_,id=resolveSource(g,S)
 S.src,S.id,S.tid=rt,id,g.invoke(rt,'GetInstanceID',EMPTY)
 S.avatar=component(g,rt)
 S.aid=g.invoke(S.avatar,'GetInstanceID',EMPTY)
 local map=parts(g,S.avatar)
 for _,s in ipairs(slots) do requireThat(not map[s.want],'请先停止旧试穿，等待米砂原皮恢复。') end
 original(g,map,S.fast)
 if S.fast and S.identity then
  requireThat(S.identity==fingerprint(g,rt,id,S.avatar,map),'首次核对的模型实例已变更。')
 end
 S.hidden={}
 S.GO=g.find('UnityEngine','GameObject')
 S.objectType=g.find('UnityEngine','Object')
 S.quat=g.find('UnityEngine','Quaternion')
 S.base=collect(g,map,false)
 requireThat(#S.base==8,'原皮部件数量不符。')
 S.world=world(g)
 local call=budget(ctx,S)
 S.step='读取动作源'
 for _,p in ipairs(S.base) do requireThat(safe(g,p.r,'get_sharedMaterial'),'原皮缺少材质，请先刷新原皮。') end
 local source=rig(rt,S.base,call)
 if S.fast and not matchesBase(g,S,parts(g,S.avatar)) then error('检查中外观资源发生变化。',0) end
 S.sourceFrames=S.fastFrames
 S.sourceUsed,S.sourceSlots=source.used,source.total
 if S.baselineUsed and S.sourceUsed<S.baselineUsed then
  pcall(ctx.log,string.format('本轮动作源 %d 个关节，上次 %d 个。',source.used,S.baselineUsed))
 end
 -- The UI uses a denser skinning layout than the world. The exception
 -- applies only to a validated page source, never to a world or outfit rig.
 local highPage=S.page and (S.page.kind=='角色页' or S.page.kind=='编队页') and
  source.used==244 and source.total==346 and source.layout=='97,129,10,26,26,2,6,50'
 if S.page then
  pcall(ctx.log,string.format('米砂展示 %s 动作源 %d 个关节，%d 个骨槽，分布 %s。',S.page.kind,source.used,source.total,source.layout))
 end
 requireThat(highPage or (source.used>=150 and source.used<=235 and source.total>=200),
  string.format('原皮骨架与已核对的规格不符（关节 %d，骨槽 %d）。',source.used,source.total))
 S.step='核实已购睡衣的本地引用'
 if S.handle and localAsset(g,S.handle) then
  ctx.log('常驻命中，复用已确认的睡衣资源。')
 else
  if S.handle then
   local valid=safe(g,S.handle,'get_IsValid')
   requireThat(valid==false or pcall(g.invoke,S.handle,'Dispose',EMPTY),'旧资源引用无法释放。')
   S.handle=nil
  end
  hold(ctx,S)
  wait(ctx,S)
 end
 initDisplay(ctx,S)
 S.step='核对独立骨架'
 if S.fast then wait(ctx,S);call=budget(ctx,S) end
 local first=S.fastFrames or 0
 local target=rig(S.dst,S.views,call,source.ids)
 S.targetFrames=(S.fastFrames or 0)-first
 if S.fast then wait(ctx,S) end
 ctx.log(string.format('原皮关节 %d，目标关节 %d，目标骨槽 %d，交叉引用 0。',source.used,target.used,target.total))
 requireThat(target.used==390 and target.total==486,'目标骨架与此前宿舍记录不一致。')
 local mapping=Mapping.plan(source,target)
 local destination=limbs(ctx,mapping,source,target)
 S.step='核对袜子与裙摆'
 prepareCloth(ctx,S,destination)
 S.step='确认临时内层'
 fitInside(ctx,S,target,destination)
 if Contact then
  S.step='衣料测试'
  wait(ctx,S)
  local details
  -- Bind references must be sampled in rest pose. This only reads the
  -- independent skeleton. No patch vertices or GPU data are requested.
  S.options=options
  S.contact,details=Contact.prepare(ctx,S,destination,target)
  ctx.log('米砂对照 · '..(S.contact and '动作参考就绪 ' or '仅基础跟随 ')..tostring(details or ''))
  S.patchPhase,S.optionRevision,S.labPatched=nil,nil,false
 end
 local position=0
 local regions={}
 for _,v in ipairs(mapping.pairs) do
  if v.drivePosition then position=position+1;S.pelvis=v end
  local name=v.src.name:lower()
  for _,id in ipairs({'head','spine','pelvis','hip','thigh','calf','foot','shoulder','arm','hand','leg','knee','ankle','wrist'}) do
   if name:find(id,1,true) then regions[id]=(regions[id] or 0)+1; break end
  end
  if not v.identity then
   local q=v.correction
   v.q=g.new(S.quat,FFFF,q[1],q[2],q[3],q[4])
  end
 end
 local summary={}
 for k,n in pairs(regions) do summary[#summary+1]=k..' '..n end
 table.sort(summary);ctx.log('驱动分布 '..table.concat(summary,', '))
 S.links=mapping.pairs
 ctx.log(string.format('共同引用 %d，驱动 %d，旋转校正 %d，位置驱动 %d。',mapping.both,#S.links,mapping.corrected,position))
 requireThat(position==1 and mapping.both>=65 and #S.links>=18,'动作对应不足，已保留原皮。')
 syncPosition(ctx,S)
 return reveal(ctx,S,target)
end
function L.apply(ctx,S)
 local ok,msg=pcall(start,ctx,S)
 if ok then return msg end
 local text=tostring(msg)
 -- During streaming, the same actor can replace the eight source meshes
 -- after the actor itself becomes available. Retry only this precise case.
 if S.fast and ((S.step=='读取动作源' and text=='检查中外观资源发生变化。') or
   (S.step=='临时隐藏原皮' and text=='原皮网格发生变化。') or
   (S.step=='核对原皮' and (text=='首次核对的模型实例已变更。' or text=='原皮网格变化中。' or text=='原皮组件变化中。'))) then
  S.retryable=S.world and world(ctx.game)==S.world or false
 end
 local name=text:match('signature unavailable: ([%w_]+)') or text:match('Ambiguous.*: ([%w_]+)')
 if name then text='接口不匹配 '..name
 elseif #text>175 or text:find('[\r\n]') or text:find('%.lua:') then text='显示接口未就绪。' end
 ctx.log((S.step or '预览')..' '..text)
 error((S.step or '预览')..' · '..text,0)
end
function L.ticket(ctx,S)
 if type(S.world)=='number' and S.world>0 then
  local ids={}
  for _,item in ipairs(S.base or {}) do if item.id then ids[item.id]=true end end
  return {world=S.world,session=S.seen,worldGid=S.id,worldTid=S.tid,worldAid=S.aid,worldRenderers=ids,
   sourceSlots=math.max(S.sourceSlots or 0,S.baselineSlots or 0),
   sourceUsed=math.max(S.sourceUsed or 0,S.baselineUsed or 0)}
 end
end
local function lookupNote(ctx,t,msg)
 if not World or not msg or t.lastLookup==msg or (t.lookupCount or 0)>=24 then return end
 t.lastLookup,t.lookupCount=msg,(t.lookupCount or 0)+1
 pcall(ctx.log,'米砂大世界 · '..msg)
end
function L.canResume(ctx,t,cover)
 if activeSession(ctx)~=t.session then return 'different' end
 local g=ctx.game
 local id=world(g)
 if not id or id==0 then return false end
 if id~=t.world then return 'different' end
 local reason
 local ok,key,reduced,shown=pcall(function()
  local rt,_,model,route=current(g)
  local av=component(g,rt)
  local map=parts(g,av)
  local visible=original(g,map,true)>0
  if t.fromMenu and not visible then reason='原皮尚不可见。';return nil end
  local first=t.firstAuto and (not t.sourceSlots or t.sourceSlots<=0)
  if first and t.fromMenu then
   -- The parked world proxy is invisible. Layer numbers alone do not
   -- establish ownership; use the live hero and its actual render state.
   for _,p in ipairs(collect(g,map,false)) do
    if safe(g,p.r,'get_forceRenderingOff')~=false or
       not safe(g,p.r,'get_sharedMaterial') then reason='原皮被隐藏或材质还未就绪。';return nil end
   end
  end
  local key=fingerprint(g,rt,model,av,map)
  if World and route~='主控原皮' and not visible and
     not (cover and cover.world==id and cover.identity==key and #cover.entries==8) then
   reason='备用路径的米砂尚不可见。';return nil
  end
  if not first and (not t.sourceSlots or t.sourceSlots<=0) then
   if t.fromMenu and visible then t.fromMenu=nil end
   return key,false,visible
  end
  -- One scalar cache for this actor and mesh set. Never retain scene objects.
  if key~=t.checked then
   local total=0
   for _,slot in ipairs(slots) do
    for _,r in ipairs(renderers(g,map[slot.base])) do
     local n=number(safe(g,safe(g,r,'get_bones'),'get_Length'),1024)
     requireThat(n>0,'原皮骨槽尚未就绪。')
     total=total+n
    end
   end
   -- A level-of-detail change may replace a Mesh during get_bones.
   -- Do not issue a cover ticket for a mixed-generation snapshot.
   local live,_,actor=current(g)
   local componentNow=component(g,live)
   local now=parts(g,componentNow)
   original(g,now,true)
   requireThat(id==world(g) and t.session==activeSession(ctx) and
     fingerprint(g,live,actor,componentNow,now)==key,'骨槽统计中模型已更换。')
   if first and total<200 then reason='原皮骨槽不足 200。';return nil end
   lookupNote(ctx,t,string.format('通过%s识别，原皮 8/8，骨槽 %d。',route or '主控',total))
   t.checked,t.reduced=key,not first and total<t.sourceSlots
   if t.reduced then pcall(ctx.log,string.format('当前原皮骨槽 %d，上次 %d。',total,t.sourceSlots)) end
  end
  if t.fromMenu and visible then t.fromMenu=nil end
  return key,t.reduced,visible
 end)
 if not ok and type(key)=='string' and key~='等待本机角色重新核对。' then
  reason=(#key<180 and not key:find('[\r\n]') and not key:find('%.lua:')) and key or '原皮核对接口暂不可用。'
 end
 lookupNote(ctx,t,reason)
 return ok,key,reduced,shown
end
-- Aggregate only; neither world coordinates nor animation data leave the display.
local function watch(ctx,S,dt)
 local g=ctx.game
 local m=S.cloth.math
 local z=S.watch
 if not z then z={count=0,move=0,still=0,reverse=0,rewrites=0,walk=0,peak=0,gap=0,batches=0};S.watch=z end
 local position=g.invoke(S.src,'get_position',EMPTY)
 local hip=g.invoke(S.pelvis.src.t,'get_position',EMPTY)
 local previous=g.invoke(S.pelvis.dst.t,'get_position',EMPTY)
 local pivot=g.invoke(S.pivot,'get_position',EMPTY)
 if z.prevHip then
  local jump=m.len(m.sub(z.prevOffset,m.sub(previous,pivot)))
  if jump>.001 then z.rewrites=z.rewrites+1 end
  local dp=m.sub(position,z.prev)
  local length=m.len(dp)
  if length>5 then
   z.recheck=24
   ctx.log('检测到大幅位移，正在复核衣物跟随。')
  end
  local dq=m.sub(hip,z.prevHip)
  if length>.001 then
   if z.delta and m.dot(dp,z.delta)<-.65*length*z.length then z.reverse=z.reverse+1 end
   z.move=z.move+1;z.peak=math.max(z.peak,length)
  else z.still=z.still+1 end
  if z.hDelta and m.dot(dq,z.hDelta)<-.000015 then z.walk=z.walk+1 end
  z.hDelta=dq;z.delta=dp;z.length=length
 end
 z.prev=position;z.prevHip=hip;z.prevOffset=m.sub(hip,position)
 z.count=z.count+1; z.gap=math.max(z.gap,dt or 0)
 if z.count==120 then
  z.batches=z.batches+1
  if z.batches==1 or (z.move>5 and (not z.reported or z.batches>=z.reported+3)) then
   ctx.log(string.format('同步检查 120 次 · 位移 %d，静止 %d，反向 %d，髋反向 %d，目标重写 %d，最大步长 %.4f，最大间隔 %.3f，支点最大差 %.4f。',z.move,z.still,z.reverse,z.walk,z.rewrites,z.peak,z.gap,S.maxLag or 0))
   if z.move>5 then z.reported=z.batches end
  end
  S.maxLag=0
  z.count,z.move,z.still,z.reverse,z.rewrites,z.walk,z.peak,z.gap=0,0,0,0,0,0,0,0
 end
end
function L.check(ctx,S,dt)
 S.contactDt=dt
 local g=ctx.game
 if not same(g,S) then return false,'米砂已离开当前镜头。',true end
 if alive(g,S.anchor)==false or alive(g,S.object)==false then
  ctx.log('显示对象已被场景重建，暂挂并等待同一世界的米砂。')
  return false,'显示对象重建，等待续穿。',true
 end
 if S.ticks==22 or S.ticks==100 or S.ticks==400 then pcall(checkCloth,ctx,S) end
 if not S.noWatch then
  local ok=pcall(watch,ctx,S,dt)
  if not ok then S.noWatch=true;pcall(ctx.log,'已跳过不可用的移动统计。') end
 end
 local wasContact=S.contact~=nil
 local ok,err=pcall(drive,g,S)
 if not ok then
  if (S.outOfSync or 0)>=5 or alive(g,S.anchor)==false or alive(g,S.object)==false or not same(g,S) then
   ctx.log('位置或角色实例发生变化，暂挂并等待同一世界的米砂。')
   return false,'位置参考需要重建。',true
  end
  local line=tostring(err):match(':(%d+):') or '?'
  local method=tostring(err):match('signature unavailable: ([%w_]+)') or ''
  ctx.log('跟随接口未就绪，脚本行 '..line..' '..method)
  return false,'跟随中断，已停止试穿并尝试还原。'
 end
 S.ticks=S.ticks+1
 if wasContact and not S.contact then S.labUpdate=true end
 if options then
  display=S
  local was=S.patchPhase
  local visible,state,info=Patch.sync(ctx,S,options.patch,true)
  S.labPatched,S.patchPhase=visible,state
  if was~=state or S.optionRevision~=options.revision or S.labUpdate then
   S.optionRevision,S.labUpdate=options.revision,true
   local signature=bits(options.collision,options.patch,options.inertia)..'/'..applied(S)..'/'..state
   if S.lastCompare~=signature or S.ticks==1 then
    S.lastCompare=signature
    pcall(ctx.log,string.format('米砂对照 · %s · 碰撞/补面/惯性 请求%s 生效%s 补面 %s %s',
     S.page and S.page.kind or '大世界',bits(options.collision,options.patch,options.inertia),applied(S),state,info or ''))
   end
  end
 end
 if S.contact and (S.collisionActive or S.inertiaActive) and (S.ticks==24 or S.ticks==180 or S.ticks%600==0) then
  local c=S.contact
  pcall(ctx.log,string.format('衣料测试 · %s · 第 %d 帧，接触修正 %d，腰部补面 %s。惯性 %d 帧，当前 %.2f、峰值 %.2f 毫米，裙侧余量 %.2f 毫米。',S.page and S.page.kind or '大世界',
   S.ticks,c.contacts or 0,S.labPatched and '已接入' or '未接入',c.inertiaFrames or 0,c.inertiaNowMm or 0,c.inertiaPeakMm or 0,c.clearanceMm or 0))
 end
 S.elapsed=S.elapsed+(dt or .016)
 if S.watch and S.watch.recheck then
  S.watch.recheck=S.watch.recheck-1
  if S.watch.recheck<=0 then
   S.watch.recheck=nil
   local n,v,k=displayStatus(g,S.views)
   ctx.log(string.format('大幅位移后复查 · 就绪 %d/10，可见 %d/10，衣物 %d/5。',n,v,k))
   if n<10 or k==0 then return false,'正在重新关联衣物。',true end
  end
 end
 do
  for _,p in ipairs(S.hidden) do
   if safe(g,p.r,'get_forceRenderingOff')==false then
    local ok,fixed=pcall(repair,ctx,S)
    if not ok or not fixed then return false,'显隐状态需要重新核对。',true end
    break
   end
  end
 end
 if S.ticks%12~=0 then return true end
 if safe(g,S.constraint,'get_constraintActive')~=true then return false,'位置约束已中断，正在还原。',true end
 if S.ticks==24 or S.ticks==180 then sample(ctx,S) end
 local n,v,clothes=displayStatus(g,S.views)
 if n<10 then return false,'独立衣装已被重建，已暂停。',true end
 if S.ticks>=24 and n==10 and v>=7 and clothes>=2 then S.proven=true end
 if S.ticks==180 then ctx.log(string.format('第 180 帧 · 可见 %d/10，其中衣物 %d/5。',v,clothes)) end
 for _,p in ipairs(S.base) do
  if not safe(g,p.r,'get_enabled') or safe(g,safe(g,p.r,'get_sharedMesh'),'GetInstanceID')~=p.mesh or safe(g,p.r,'get_forceRenderingOff')==false then
   return false,'原皮模型状态变化，等待米砂出场。',true
  end
 end
 if S.ticks%36==0 then
  local m=parts(g,S.avatar)
  for _,s in ipairs(slots) do if m[s.want] then return false,'检测到旧试穿，已停止独立版。' end end
  local ok,unchanged=pcall(matchesBase,g,S,m)
  if not ok or not unchanged then return false,'原皮组件已更换。',true end
 end
 if clothes==0 and v>=3 then S.noClothes=(S.noClothes or 0)+1 else S.noClothes=0 end
 if S.noClothes>=5 then return false,'衣物持续不可见，已停止并还原。' end
 if v<5 then S.missing=S.missing+1 else S.missing=0 end
 if S.missing>=6 then return false,'外观离开镜头，已恢复原皮。',true end
 if S.vis~=v or S.labUpdate then S.vis,S.labUpdate=v,nil;return true,note(S,v) end
 return true
end
function L.clear(ctx,S,keep,replacing)
 local g=ctx.game
 if display==S then display=nil end
 if not replacing and not L.uncover(ctx,S) then return false,'早期隐藏的原皮正在恢复。','pending' end
 if not restoreEntries(g,S.hidden) then return false,'有原皮部件尚未恢复。','pending' end
 local shared=keep and S.seen and S.seen==activeSession(ctx) and localAsset(g,S.handle)
 if shared then
  local wid=world(g)
  shared=S.world and (not wid or wid==0 or wid==S.world)
 end
 if shared and S.suspended and S.step=='跟随' and ownedDisplay(g,S) then
  local ok,off=pcall(function()
   g.invoke(S.anchor,'SetActive',BOOL,false)
   if safe(g,S.anchor,'get_activeSelf')~=false then return false end
   for _,p in ipairs(S.views) do
    if safe(g,p.r,'GetInstanceID')~=p.id then return false end
    g.invoke(p.r,'set_forceRenderingOff',BOOL,true)
   end
   if Patch then Patch.sync(ctx,S,false,false) end
   if S.contact then Contact.reset(S) end
   return true
  end)
  if ok and off then
   S.suspended,S.parked,S.step=nil,true,'常驻待机'
   S.hidden={}
   pcall(ctx.log,'常驻待机，原皮已还原，独立显示已关闭。')
   return true,S
  end
 end
 if Patch then
  local ok,why,status=Patch.clear(ctx,S)
  if not ok then return false,why,status or 'pending' end
 end
 if S.anchor and alive(g,S.anchor)==nil then return false,'等待核实显示节点。','pending' end
 if S.anchor and alive(g,S.anchor) then
  pcall(g.invoke,S.anchor,'SetActive',BOOL,false)
  if not S.removing then
   if not pcall(g.invoke,S.objectType,'Destroy',OBJ,S.anchor) then return false,'等待清理显示节点。','pending' end
   S.removing=true
  end
  if alive(g,S.anchor)~=false then return false,'等待移除独立骨架。','pending' end
 end
 if shared then
  local carry={handle=S.handle,seen=S.seen,world=S.world}
  S.handle=nil
  pcall(ctx.log,'常驻待机，仅保留已确认的睡衣引用。')
  return true,carry
 end
 if S.handle then
  local valid=safe(g,S.handle,'get_IsValid')
  if valid~=false and not pcall(g.invoke,S.handle,'Dispose',EMPTY) then return false,'显示引用清理中。','pending' end
  S.handle=nil
  pcall(ctx.log,'已归还睡衣资源引用。')
 end
 if S.step then ctx.log('已清理独立预览，阶段 '..S.step..'，复核原皮 '..#(S.hidden or {})..' 个。') end
 return true
end
-- Only typed, active costume components. All identities and scene references
-- are frame-local except for the single verified preview selected for display.
local function pageSupported(g,c)
 if c.supported then return true end
 c.supported=false
 local ok,methods=pcall(function()return g.methods(g.find('UnityEngine','Object'))end)
 if ok and type(methods)=='table' then
  for _,info in ipairs(methods) do
   if info.name=='FindObjectsOfType' and info.params and info.params[1]=='System.Type' and
     (#info.params==1 or (#info.params==2 and info.params[2]=='System.Boolean')) then c.supported=true end
  end
 end
 return c.supported
end
local function pageName(g,tr)
 return (safe(g,tr,'get_name') or ''):gsub('%s*%(Clone%)%s*$','')
end
local observations,noteCount={},0
local function pageNote(ctx,line)
 if ctx and not observations[line] and noteCount<20 then
  observations[line]=true;noteCount=noteCount+1
  pcall(ctx.log,'米砂展示 '..line)
 end
end
-- Only recognize the two observed scene hierarchies. A UI timeline alone can
-- also be used for other presentations and is not sufficient evidence.
local function pageKind(g,root,ctx)
 local upper=safe(g,root,'get_parent')
 local path,raw={},{}
 local kind
 for i=1,12 do
  if not upper then break end
  local n=pageName(g,upper)
  local x=n:lower()
  if n=='AzurWorld' or n:match('^MetsaAtelier') or x:find('dorm') or x:find('bigworld') or x:find('homeland') then return end
  raw[i]=x
  local word=x:gsub('[^a-z]','')
  if #n>52 or n:find('[^a-zA-Z0-9_%.%-%(%) ]') or n:find('%d%d%d%d%d%d%d%d') then word='*' end
  path[i]=word:sub(1,38)
  upper=safe(g,upper,'get_parent')
 end
 if upper then return end
 local go=safe(g,root,'get_gameObject')
 local scene=safe(g,safe(g,go,'get_scene'),'get_name')
 if type(scene)=='string' then path[#path+1]=scene:lower():gsub('[^a-z]',''):sub(1,38) end
 for i=1,math.min(3,#raw) do
  if raw[i]:match('^point_hero_%d%d?$') and raw[i+1]=='points' and raw[i+2]=='model' and raw[i+3]=='pre_formation_ui_default' then
   kind='编队页'
  end
 end
 if #path==5 and path[1]=='pre' and path[3]=='preuitimelineassetbase' and path[5]=='main' then
  kind='角色页'
 end
 if ctx then pageNote(ctx,(kind or '未识别')..' 层'..tostring(safe(g,go,'get_layer') or '?')..' '..table.concat(path,'/')) end
 return kind
end
local function pageResolve(g,p)
 local tr=p.tr
 local go=safe(g,tr,'get_gameObject')
 requireThat(go and safe(g,go,'get_activeInHierarchy') and safe(g,go,'GetInstanceID')==p.gid and
  safe(g,tr,'GetInstanceID')==p.tid and pageName(g,tr)==BASE,'展示对象已离开。')
 requireThat(safe(g,safe(g,tr,'get_parent'),'GetInstanceID')==p.parent and pageKind(g,tr)==p.kind,'展示场景已改变。')
 requireThat(safe(g,go,'get_layer')==p.layer and (not p.first or safe(g,safe(g,p.first,'get_gameObject'),'get_layer')==p.layer),'界面角色已转入后台。')
 local av=component(g,tr)
 requireThat(safe(g,av,'GetInstanceID')==p.aid and safe(g,av,'get_enabled')~=false,'展示角色已变化。')
 local ok,rt,_,gid=pcall(current,g)
 requireThat(not ok or (gid~=p.gid and safe(g,rt,'GetInstanceID')~=p.tid and safe(g,component(g,rt),'GetInstanceID')~=p.aid),'拒绝接管大世界角色。')
 return tr,BASE,p.gid
end
local function pageCandidate(g,av,t,ctx)
 local tr=safe(g,av,'get_transform')
 if not tr then return end
 local named=false
 for i=1,3 do
  if not tr then return end
  local n=pageName(g,tr)
  if n==BASE then named=true;break end
  if n:match('^MetsaAtelier') then return end
  tr=safe(g,tr,'get_parent')
 end
 if not named then return end
 local parent=safe(g,tr,'get_parent')
 if parent and pageName(g,parent)==BASE then tr=parent;parent=safe(g,tr,'get_parent') end
 if not parent then return end
 local kind=pageKind(g,tr,ctx)
 if not kind then return end
 local key={tr=tr,kind=kind,resolve=pageResolve,tid=safe(g,tr,'GetInstanceID'),
  parent=safe(g,parent,'GetInstanceID'),aid=safe(g,av,'GetInstanceID'),gid=safe(g,safe(g,tr,'get_gameObject'),'GetInstanceID')}
 if not key.gid or not key.tid or not key.parent or not key.aid then return end
 key.layer=safe(g,safe(g,tr,'get_gameObject'),'get_layer')
 if key.layer==nil or key.layer==13 then return end
 if key.gid==t.worldGid or key.aid==t.worldAid or key.tid==t.worldTid then return end
 pageResolve(g,key)
 local map=parts(g,av)
 if original(g,map,true)<1 then return end
 key.key=fingerprint(g,tr,key.gid,av,map)
 for _,p in ipairs(collect(g,map,false)) do
  if safe(g,safe(g,p.r,'get_gameObject'),'get_layer')~=key.layer then return end
  if not key.first then key.first=p.r end
  if (t.worldRenderers and t.worldRenderers[p.id]) or safe(g,p.r,'get_forceRenderingOff')~=false then return end
 end
 return key
end
local function pageFind(g,t,ctx)
 local obj=g.find('UnityEngine','Object')
 local tp=g.reflection_type(g.find(NS,'BiologyAvatar'))
 local ok,arr=pcall(g.invoke,obj,'FindObjectsOfType',{'System.Type'},tp)
 if not ok or not arr then arr=g.invoke(obj,'FindObjectsOfType',CT,tp,false) end
 local chosen
 for i=0,number(safe(g,arr,'get_Length'),384)-1 do
  local av=g.invoke(arr,'GetValue',INT,i)
  local good,item=pcall(pageCandidate,g,av,t,ctx)
  if not good then pageNote(ctx,'展示部件暂未就绪。') end
  if good and item then
   if chosen and item.key~=chosen.key then pageNote(ctx,'有多个米砂展示模型，跳过。');return end
   chosen=item
  end
 end
 return chosen
end
-- An explicit apply after a reload may arrive while the user is still on
-- a page. Keep the hidden world model untouched and use the normal page
-- owner, double-check and cancellation path. No asset is acquired here.
function L.beginPage(ctx,S)
 if not S.seen or S.seen~=activeSession(ctx) then return end
 local g=ctx.game
 if not pageSupported(g,{}) then return end
 local w=world(g)
 if type(w)~='number' or w<=0 then return end
 local rt,_,gid=current(g)
 local av=component(g,rt)
 local map=parts(g,av)
 -- Unity disables the background world renderers on the character page.
 -- Do not require them to be enabled to identify and EXCLUDE them.
 for _,slot in ipairs(slots) do
  if not map[slot.base] or map[slot.want] then return end
  local n,_,shown=read(g,map[slot.base])
  if n~=slot.original or shown~=0 then return end
 end
 local t={world=w,session=S.seen,worldGid=gid,worldAid=safe(g,av,'GetInstanceID'),
  worldTid=safe(g,rt,'GetInstanceID'),worldRenderers={},fromMenu=true}
 if not t.worldAid or not t.worldTid then return end
 local base=collect(g,map,false)
 if #base~=8 then return end
 for _,p in ipairs(base) do
  if safe(g,safe(g,p.r,'get_gameObject'),'get_layer')~=13 or safe(g,p.r,'get_forceRenderingOff')~=false or safe(g,p.r,'get_isVisible')~=false then return end
  t.worldRenderers[p.id]=true
 end
 local candidate=pageFind(g,t,ctx)
 if not candidate or w~=world(g) then return end
 pcall(ctx.log,'米砂展示 从'..candidate.kind..'开始，保留后台米砂原有状态。')
 return t
end
-- Each preview owns an isolated lifecycle. The controller never reuses a
-- renderer or transform from the world or a previous selection.
local Page={delay=0,age=0,cool=0,attempt=0}
local function pageDrop(ctx)
 Page.job=nil
 if not Page.owner then return true end
 local ok,done=pcall(L.clear,ctx,Page.owner,false)
 if not ok or not done then Page.closing=true;return false end
 Page.owner,Page.closing,Page.live=nil,nil,nil
 Page.age=0
 return true
end
function L.closePages(ctx)
 Page.candidate,Page.retry,Page.stable=nil,nil,0
 Page.cool,Page.delay,Page.attempt=0,0,0
 return pageDrop(ctx)
end
local function pageAbort(ctx,why)
 local p=Page.owner and Page.owner.page
 if p then
  Page.retry=p.key
  Page.attempt=Page.attempt+1
  Page.cool=1
  pcall(ctx.log,'米砂展示 '..p.kind..' 暂停 '..tostring(why):sub(1,100))
 end
 pageDrop(ctx)
 Page.delay=0
end
function L.pageTick(ctx,t,dt,allowed)
 if Page.closing then pageDrop(ctx);return true end
 if not t or not t.session or activeSession(ctx)~=t.session then
  L.closePages(ctx);return false
 end
 local g=ctx.game
 if not Page.supported then
  Page.retryApi=(Page.retryApi or 0)-dt
  if Page.retryApi>0 then return false end
  if not pageSupported(g,Page) then
   Page.retryApi=10
   pageNote(ctx,'展示组件查找接口暂不可用。')
   return false
  end
  pageNote(ctx,'展示组件查找接口可用。')
 end
 local w=world(g)
 if w and w~=0 and t.world~=w then
  L.closePages(ctx);return false
 end
 if Page.owner then
  local s=Page.owner
  local valid,rt=pcall(s.page.resolve,g,s.page)
  if not valid or not rt or s.seen~=t.session then
   pcall(ctx.log,'米砂展示离开 '..s.page.kind)
   L.closePages(ctx)
   return true
  end
  if not allowed then return true end
  if Page.live then
   local ok,on,msg=pcall(L.check,ctx,s,dt)
   if not ok or on~=true then pageAbort(ctx,ok and msg or '模型已改变') end
  else
   Page.age=Page.age+dt
   if Page.age>6 then pageAbort(ctx,'显示超时');return true end
   local ok,msg=coroutine.resume(Page.job)
   if not ok then
    pageAbort(ctx,msg)
   elseif coroutine.status(Page.job)=='dead' then
    if type(msg)~='string' or not s.hidden or #s.hidden==0 then
     pageAbort(ctx,'缺少显示回执')
    else
     Page.job,Page.live,Page.attempt,Page.retry=nil,true,0,nil
     pcall(ctx.log,string.format('米砂展示成功 %s，动作 %d，原皮 %d，睡衣 %d/10，准备 %.3f 秒。',s.page.kind,#s.links,#s.hidden,s.vis,Page.age))
    end
   end
  end
  return true
 end
 Page.cool=math.max(0,Page.cool-dt)
 Page.delay=Page.delay-dt
 if Page.delay>0 then return Page.stable==2 or (Page.stable==1 and allowed==true) end
 Page.delay=.38
 local ok,p=pcall(pageFind,g,t,ctx)
 if not ok then Page.delay=3;pageNote(ctx,'查找未完成，稍后再试。') end
 if not ok or not p then
  Page.candidate,Page.stable=nil,0
  if ok then Page.attempt,Page.retry=0,nil end
  return false
 end
 if Page.candidate~=p.key then
  Page.candidate,Page.stable=p.key,1
  Page.delay=.05
  -- Keep an already parked world asleep during the second page check.
  -- A single sighting must never suspend an active world display.
  return allowed==true
 end
 if Page.retry==p.key and Page.attempt>=3 then Page.stable=0;return false end
 Page.stable=2
 if not allowed then Page.delay=0;return true end
 if Page.retry==p.key then
  if Page.cool>0 then return true end
 else Page.attempt=0 end
 local s={fast=true,page=p,seen=t.session,identity=p.key,hidden={}}
 Page.owner,Page.age,Page.live=s,0,false
 Page.job=coroutine.create(function()return L.apply(ctx,s)end)
 pcall(ctx.log,'米砂展示已确认 '..p.kind..'，独立准备。')
 return true
end
return L
