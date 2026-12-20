"""Exercise page rendering with synthetic page roots. No real UI path claims."""
from pathlib import Path
from _paths import report_path
import json, hashlib
here=Path(__file__).resolve().parent
env={'__file__':str(here/'Render.py')}
exec((here/'Render.py').read_text('utf8').split('cases="""',1)[0],env)
LuaRuntime,files=env['LuaRuntime'],env['files']
suite=env['suite'].split('local success=({',1)[0].replace('local source,test=...','local source,test,scenario=...')
suite=suite.replace("check(not pivot,'unexpected extra root');", """if pivot and pivot.gone then
    check(view.gone,'display survived anchor')
    pivot,view,constraint,sourceItem=nil,nil,nil,nil
   end
   check(not pivot,'unexpected extra root');""")
suite=suite.split("local function run(fn)",1)[0].replace('o.avatar=a','o.avatar=a;a.get_transform=root')
suite=suite.replace('function g.methods(o)',"""function g.methods(o)
 if o.kind=='Object' then return {{name='FindObjectsOfType',params={'System.Type'}}} end""")
suite=suite.replace("function g.invoke(o,m,sig,i,j,k)", """local displayed={}
function g.invoke(o,m,sig,i,j,k)
 if m=='FindObjectsOfType' then check(i.kind=='BiologyAvatar','unscoped scene query');return displayed end
 if m=='get_scene' then return nil end""")
suite+=r"""
local isteam=scenario=='team'
local paths={
 role={'pre_005','placeholder','pre_ui_timeline_asset_base','placeholder','Main'},
 team={'placeholder','point_hero_3','Points','Model','pre_formation_ui_default','pre_formation_ui_default','placeholder','DontDestroyOnLoad'},
 first={'placeholder','point_hero_1','Points','Model','pre_formation_ui_default'},
 second={'placeholder','point_hero_2','Points','Model','pre_formation_ui_default'},
 fake={'placeholder','point_hero_3','Points','Model','pre_formation_ui_default_fake'},
 wrongslot={'placeholder','point_hero_NPC','Points','Model','pre_formation_ui_default'},
 cutscene={'pre_005','placeholder','pre_ui_timeline_asset_base','placeholder','Cutscene'},
 generic={'UIHeroPreview'},
}
local path=paths[scenario] or paths.role
local parent
for j=#path,1,-1 do parent=node(path[j],'page',parent) end
if scenario=='world' then parent.get_name='AzurWorld'
elseif scenario=='trap' then parent.get_name='BuildingHero'
elseif scenario=='anonymous' then parent.get_name='NotIdentified'
elseif scenario=='teammate' then parent.get_parent=node('AzurWorld','other') end
base=rig('base',parent)
displayed={base.avatar}
model=rig('base',node('AzurWorld','world'))
if scenario=='current' then model=base end
if scenario=='wrong' then base.get_transform.get_name='other' end
if scenario=='many' then displayed[2]=rig('base',parent).avatar end
if scenario=='dorm' then base.get_transform.get_name=dressName..'(Clone)' end
if scenario=='already_hidden' then base.renderers[1].get_forceRenderingOff=true end
local t={world=8,session=session}
if scenario=='worldticket' then t.worldGid=base.GetInstanceID end
if scenario=='samepart' then t.worldRenderers={[base.renderers[1].GetInstanceID]=true} end
if scenario=='session' then t.session='999' end
if scenario=='otherworld' then world=9 end
local reject=({generic=true,wrongslot=true,fake=true,cutscene=true,trap=true,samepart=true,worldticket=true,world=true,current=true,many=true,wrong=true,dorm=true,session=true,otherworld=true,anonymous=true,teammate=true,already_hidden=true})[scenario]
local frame0=frame
for j=1,130 do
 frame=frame+1
 local requested=L.pageTick(ctx,t,1/60,j>2)
 if j==1 then assert(not requested,'first sighting suspended the world') end
 if j<=2 then assert(acquired==0,'page before suspension') end
 if reject then assert(not requested and acquired==0 and hideCount==0,'wrong page accepted')
 elseif scenario=='abort' and acquired==1 then break
 elseif hideCount==8 then break end
end
assert(#errors==0,table.concat(errors,','))
if not reject and scenario~='abort' then
 assert(acquired==1 and hideCount==8 and shownAfter and assigned==1,'no page display '..tostring(acquired)..' '..hideCount)
 for i=1,38 do frame=frame+1;assert(L.pageTick(ctx,t,1/60,true))end
 assert(constraint.item.get_sourceTransform==base.get_transform)
 if scenario=='switch' then base.get_transform.get_name='different'
 elseif scenario=='reparent' then base.get_transform.get_parent=node('Unknown','other')
 elseif scenario=='leaving' then base.get_activeInHierarchy=false
 elseif scenario=='change_session' then session='999'
 elseif scenario=='change_world' then world=19
 elseif scenario=='change_id' then base.avatar.GetInstanceID=88971 end
 if scenario=='layer' then base.renderers[1].get_gameObject.get_layer=13 end
 if scenario~='team' and scenario~='role' and scenario~='first' and scenario~='second' then
  frame=frame+1;L.pageTick(ctx,t,1/60,true)
  assert(disposed==1,'page not released after selection changed')
 end
elseif scenario=='abort' then assert(acquired==1 and hideCount==0) end
assert(L.closePages(ctx));assert(L.closePages(ctx))
assert(acquired==disposed)
for i,r in ipairs(base.renderers) do
 assert((not not r.get_forceRenderingOff)==(scenario=='already_hidden' and i==1))
end
if model~=base then for _,r in ipairs(model.renderers) do assert(not r.get_forceRenderingOff) end end
assert(#errors==0,table.concat(errors,','))
return {acquired=acquired,disposed=disposed,hidden=hideCount,frames=frame-frame0}
"""
out={}
for name in 'role team first second fake generic wrongslot cutscene layer trap worldticket samepart switch reparent leaving change_id change_session change_world abort wrong session otherworld world teammate many current anonymous dorm already_hidden'.split():
 vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 print('checking',name,flush=True)
 out[name]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),'fast_reload',name))
summary=dict(scope='Offline host, synthetic UI contexts and names. No claims of actual page identification.',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('Pages.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'page simulations passed')
