"""SPDX-License-Identifier: AGPL-3.0-only. Local-actor routing, synthetic, no game."""
from lab_integrate import R, execute_case, scenario_code
import json

HOST = r"""
 local case=scenario:match('^route_(.+)')
 local worldRoot=node('AzurWorld','world')
 local parent=node('PlayerRoot','world',worldRoot)
 local host=parent.get_gameObject
 local dummy=node('ControllerPlaceholder','world',worldRoot).get_gameObject
 local function prep(actor)
  actor.get_transform.get_parent=parent
  actor.avatar.get_transform=actor.get_transform
  actor.components.BiologyAvatar={actor.avatar}
 end
 prep(base)
 dummy.components={BiologyAvatar={}}
 host.components={BiologyAvatar={base.avatar}}
 local function handle(obj)
  return {entity={data=obj and {get_transform=obj.get_transform},obj=obj}}
 end
 local h=handle(nil)
 local mine,unit={},{}
 local rows,it={},{}
 local roster={get_Values=rows}
 local frameCalls=0
 local alt=base
 if case=='wrapper' then dummy.components.BiologyAvatar={base.avatar};alt=nil end
 if case=='alias' then base.get_name='Visual';base.get_transform.get_name='Visual' end
 if case=='entity' then h=handle(host);alt=nil end
 if case=='hero' then mine.GetHeroEntity=handle(base);alt=nil end
 if case=='rider' then mine.mountData={GetRiderEntity=handle(host)};alt=nil end
 if case=='roster' or case=='foreign' or case=='teammate' then
  mine.formationHeroes=roster
  rows[1]={createData={heroConfigId=(case=='foreign') and 999999 or 107002},GetHeroEntity=handle(base)}
  h.entity.data={}
  rows[1].GetHeroEntity.entity.data=case=='teammate' and {} or h.entity.data
  alt=nil
 end
 if case=='stale' then dummy.get_name='pre_1_07_101029_p1(Clone)' end
 if case=='parked' or case=='unconfirmed' then
  dummy.get_name='pre_1_07_101029_p1(Clone)'
  dummy.get_activeInHierarchy=false
  if case=='parked' then mine.GetHeroEntity=handle(base) end
 end
 if case=='no_entity' then h.entity=nil end
 if case=='invalid' then mine.GetHeroEntity=handle(base);mine.GetHeroEntity.invalid=true;alt=nil end
 if case=='duplicate' then
  local second=rig('base',parent);prep(second)
  mine.GetHeroEntity=handle(second)
 end
 if case=='misnamed' then base.avatar.data.part.avatarPartMap.get_luaList[1].partName='other' end
 if case=='disabled' then base.get_activeInHierarchy=false end
 if case=='hidden' then sourceShown=false end
 if case=='background' then base.renderers[1].get_gameObject.get_layer=13 end
 if case=='ui' then parent.get_name='pre_formation_ui_default' end
 if case=='dorm' then parent.get_name='DormRoot' end
 if case=='orphan' then parent.get_parent=nil end
 local oldInvoke=guarded.invoke
 guarded.invoke=function(o,m,...)
  if m=='get_ControllingHeroEntity' then return h end
  if m=='get_entity' then return o.entity end
  if m=='IsValid' then return not o.invalid end
  if m=='get_myPlayerData' then return mine end
  if m=='get_myPlayerUnit' then return unit end
  if m=='get_model' then
   if o==unit then return alt end
   if o==h.entity then return dummy end
   return o.obj
  end
  if m=='ReferenceEquals' then return rawequal(select(2,...),select(3,...)) end
  if m=='get_transform' and not o.kind then return o.get_transform end
  if m=='GetHeroEntity' then return o.GetHeroEntity end
  if m=='GetRiderEntity' then return o.GetRiderEntity end
  if m=='GetComponentsInChildren' and select(2,...).kind=='BiologyAvatar' then
   frameCalls=frameCalls+1
   return o.components.BiologyAvatar
  end
  if m=='get_Values' then return o.get_Values end
  if m=='GetEnumerator' then it.n=0;return it end
  if o==it and m=='MoveNext' then it.n=it.n+1;return it.n<=#rows end
  if o==it and m=='get_Current' then return rows[it.n] end
  if o==it and m=='Dispose' then return end
  return oldInvoke(o,m,...)
 end
 if case=='switch' then
  while not coverFrame and frame<180 do tick() end
  check(coverFrame and hiddenWrites==8,'no cover before switch')
  dummy.get_name='pre_1_07_101029 (Clone)'
  frames(30)
  allFlags(base,false,'stale player unit')
  check(applyCalls==0 and restores==8,'switch lost original')
  return
 end
 local good={unit=true,alias=true,wrapper=true,entity=true,hero=true,rider=true,roster=true,no_entity=true,parked=true}
 if not good[case] then
  waiting()
  allFlags(base,false,'unverified')
  check(table.concat(log,'/'):find('米砂大世界',1,true),'missing diagnostic')
  return
 end
 activate()
 allFlags(base,true,'after cover')
 check(loadCount==0 and tickCount>0 and showCount==0,'expected skirt motion without waist patch')
 check(table.concat(log,'/'):find('原皮 8/8',1,true),'missing role receipt')
 cancel()
 return
"""

def run():
    marker=' if loaderOff then\n  dormant(180)'
    code=scenario_code()
    assert code.count(marker)==1
    code=code.replace(marker, ' do\n'+HOST+' end\n'+marker)
    reports={}
    for case in ('unit','alias','wrapper','entity','hero','rider','roster',
                 'no_entity','parked','unconfirmed','switch','teammate','stale','foreign','duplicate','invalid','misnamed','disabled','hidden',
                 'background','ui','dorm','orphan'):
        try:
            result=execute_case(code,'route_'+case)
            if result['active']:
                assert result['simulationTicks']>0 and result['baselineTicks']>0
                assert result['builds']==result['cleans']==result['patchAttempts']==0
            else:
                assert result['simulationTicks']==result['patchAttempts']==0
            reports[case]=result
        except Exception as e:
            raise RuntimeError(case) from e
    out=R/'build/tests/lab_world.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(reports,indent=2),encoding='utf8')
    print('PASS 9 world routes through apply, follow and restore, 13 rejected scenes and 1 switch mid-cover.')

if __name__=='__main__':
    run()
