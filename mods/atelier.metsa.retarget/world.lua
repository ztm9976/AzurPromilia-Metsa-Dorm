-- SPDX-License-Identifier: AGPL-3.0-only
-- 2026-12-21. Local actor resolution adapted from Lazarites, Cabbird
-- SpecialDormOutfit/plugin.cpp (FindSources). No scene-wide name lookup.
local W={}
local E,I={}, {'System.Int32'}
local CT={'System.Type','System.Boolean'}
local BASE='pre_1_05_107002'
local NS='Lens.Gameplay.Managers.CostumeChangeManager'
local function call(g,obj,method)
 if not obj then return end
 local ok,value=pcall(g.invoke,obj,method,E)
 if ok then return value end
end
local function field(g,obj,key)
 if not obj then return end
 local ok,value=pcall(g.get,obj,key)
 if ok then return value end
end
local function name(g,x)
 local s=call(g,x,'get_name')
 if type(s)~='string' then return '' end
 return (s:gsub('%s*%(Clone%)%s*$',''):gsub('%s*%(Clone%)%s*$',''))
end
local function entity(g,handle)
 if not handle or call(g,handle,'IsValid')==false then return end
 return call(g,handle,'get_entity')
end
-- A team slot is not proof of control. Compare the managed Entity.data
-- reference, as in Cabbird's ShouldDisplay, not the avatar's entity ID.
local function controlled(g,slot,owner)
 local a,b=field(g,slot,'data'),field(g,owner,'data')
 if not a or not b then return false end
 if rawequal(a,b) then return true end
 local ok,same=pcall(function()
  return g.invoke(g.find('System','Object'),'ReferenceEquals',{'System.Object','System.Object'},a,b)
 end)
 return ok and same==true
end
local function foreign(g,model)
 local hero=name(g,model):match('^pre_%d+_%d+_(%d%d%d%d%d%d)')
 return hero and hero~='107002'
end
local function object(g,m)
 return call(g,call(g,m,'get_transform'),'get_gameObject')
end
-- The world avatar can be below another transform of the same name.
-- Never ascend into the parent entity, whose children can include mounts.
local function worldRoot(g,tr)
 if not tr then return end
 local parent=call(g,tr,'get_parent')
 if name(g,tr)==BASE and name(g,parent)==BASE then
  tr=parent
  parent=call(g,tr,'get_parent')
 end
 for i=1,10 do
  if not parent then return end
  local n=name(g,parent):lower()
  if n=='azurworld' then return tr end
  if n:find('metsaatelier') or n:find('dorm') or n:find('homeland') or
     n:find('timeline') or n:find('formation_ui') or n:find('point_hero') then return end
  parent=call(g,parent,'get_parent')
 end
end
-- Only local references from this tick are inspected. Keep no Unity object
-- between frames. Once covered, isVisible is false even for our own avatar.
local retry=0
function W.tick(dt) retry=math.max(0,retry-math.max(0,dt or 0)) end
function W.reset() retry=0 end
function W.resolve(g,hero,model,verify)
 -- Never let a stale player-unit or formation reference override a switch.
 local different=foreign(g,model)
 if different and call(g,object(g,model),'get_activeInHierarchy')~=false then
  error('当前主控是其他角色，未接管编队模型。',0)
 end
 if retry>0 then error('等待本机角色重新核对。',0) end
 local w=g.find('Lens.Gameplay.Modules.Azur','AzurWorld')
 local mgr=call(g,w,'get_playerMgr')
 local unit=call(g,mgr,'get_myPlayerUnit')
 local mine=call(g,mgr,'get_myPlayerData')
 local other=call(g,unit,'get_model')
 local rider=entity(g,call(g,field(g,mine,'mountData'),'GetRiderEntity'))
 local playerHero=entity(g,call(g,mine,'GetHeroEntity'))
 local owner=rider or playerHero or hero
 local active=call(g,owner,'get_model')
 if different then
  -- The old controller can stay parked after a formation refresh. Require
  -- the local hero and player unit to agree on the same live Metsa model.
  local id=call(g,object(g,active),'GetInstanceID')
  if not id or name(g,active)~=BASE or call(g,object(g,other),'GetInstanceID')~=id then
   error('旧主控已停用，等待本机玩家和英雄模型一致。',0)
  end
 end
 if foreign(g,active) then
  error('当前玩家英雄是其他角色，等待本机模型同步。',0)
 end
 local tp=g.reflection_type(g.find(NS,'BiologyAvatar'))
 local picked,seen,inspected=nil,{},{}
 local rejected,ambiguous=0,false
 local function accept(tr,av,route,allowParts)
  tr=worldRoot(g,tr)
  local go=call(g,tr,'get_gameObject')
  if not go or call(g,go,'get_activeInHierarchy')~=true then return end
  if not allowParts and name(g,tr)~=BASE and name(g,av)~=BASE then return end
  local id=call(g,go,'GetInstanceID')
  if not id or not av or call(g,av,'get_enabled')==false then return end
  local aid=call(g,av,'GetInstanceID')
  if not aid or seen[aid] then return end
  local ok,valid=pcall(verify,g,tr,av)
  if not ok or not valid then rejected=rejected+1;return end
  seen[aid]=true
  if picked then ambiguous=true;return end
  picked={tr=tr,id=id,route=route}
 end
 local function inspect(go,route,allowParts)
  if not go or call(g,go,'get_activeInHierarchy')~=true then return end
  local id=call(g,go,'GetInstanceID')
  if not id or inspected[id] then return end
  inspected[id]=true
  local ok,arr=pcall(g.invoke,go,'GetComponentsInChildren',CT,tp,true)
  local n=ok and call(g,arr,'get_Length')
  if type(n)~='number' then
   local found,av=pcall(g.invoke,go,'GetComponentInChildren',{'System.Type'},tp)
   if found and av then accept(call(g,av,'get_transform') or call(g,go,'get_transform'),av,route,allowParts) end
   return
  end
  if n>32 or n<0 then ambiguous=true;return end
  for j=0,n-1 do
   local av=g.invoke(arr,'GetValue',I,j)
   local tr=call(g,av,'get_transform')
   if tr and (allowParts or name(g,tr)==BASE or name(g,av)==BASE) then
    accept(tr,av,route,allowParts)
   end
  end
 end
 local function fromEntity(e,route,allowParts)
  if not e then return end
  local d=field(g,e,'data')
  local transform=call(g,d,'get_transform')
  inspect(call(g,transform,'get_gameObject'),route..'组件',allowParts)
  inspect(object(g,call(g,e,'get_model')),route..'模型',allowParts)
 end
 -- Accept a nonstandard wrapper name only on a controlled entity, rider,
 -- local unit or an explicitly identified formation slot. Exact part names,
 -- renderer counts and component identity remain mandatory in every case.
 if not different then
  inspect(object(g,model),'主控子组件',true)
  fromEntity(hero,'主控实体',true)
 end
 inspect(object(g,other),different and '本机玩家与英雄共同' or '本机玩家',true)
 if rider then fromEntity(rider,'本机骑手',true)
 else fromEntity(playerHero,'本机英雄',true) end
 if not picked and not ambiguous then
  local roster=field(g,mine,'formationHeroes')
  local values=call(g,roster,'get_Values')
  local it=call(g,values or roster,'GetEnumerator')
  if it then
   for i=1,17 do
    if call(g,it,'MoveNext')~=true then break end
    if i>16 then ambiguous=true;break end
    local row=call(g,it,'get_Current')
    if not values then row=call(g,row,'get_Value') end
    local create=field(g,row,'createData')
    if field(g,create,'heroConfigId')==107002 then
     local slot=entity(g,call(g,row,'GetHeroEntity'))
     if controlled(g,slot,owner) then fromEntity(slot,'本机编队',false) end
    end
   end
   call(g,it,'Dispose')
  end
 end
 if ambiguous then retry=.16;error('本机存在多个米砂实例，等待切换完成。',0) end
 if picked then return picked.tr,BASE,picked.id,picked.route end
 retry=.16
 local function label(m)
  if not m then return '无' end
  local n=name(g,m)
  if n==BASE then return '米砂' end
  if n=='' then return '无名称' end
  return n:match('^pre_%d_%d%d_%d%d%d%d%d%d$') and '其他角色' or '其他节点'
 end
 error(string.format('主控%s，玩家%s，原皮组件未通过 %d 个。',label(model),label(other),rejected),0)
end
return W
