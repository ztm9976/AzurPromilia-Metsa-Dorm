"""Exercise suspension, reuse and final release against the Render fixture."""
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
suite+=r"""
assert(complete and assigned==1 and acquired==1 and disposed==0 and hideCount==8,message)
local total,first,loops=0,prepared,scenario=='cycle' and 10 or 1
local function restored()
 for _,p in ipairs(base.renderers) do assert(not p.get_forceRenderingOff,'base was not restored') end
end
for j=1,loops do
 local oldpivot,oldasset=pivot,asset
 local t=assert(L.ticket(ctx,S))
 S.suspended=true
 if scenario=='switch' then world=9 end
 if scenario=='session' then session='999' end
 if scenario=='destroyed' then pivot.gone=true;view.gone=true end
 if scenario=='cancel' then S.suspended=false end
 local ok,carry=L.clear(ctx,S,scenario~='cancel')
 assert(ok,'cannot suspend')
 restored()
 if scenario=='switch' or scenario=='session' or scenario=='cancel' then
  assert(carry==nil and disposed==1 and pivot.gone)
  return {acquired=acquired,disposed=disposed}
 end
 assert(carry and carry.handle==oldasset and disposed==0 and not shown(),'lost asset or left visible')
 if scenario~='destroyed' then assert(carry==S and S.parked and not pivot.get_activeSelf) end
 S=carry
 if scenario=='stop_parked' then break end
 if scenario=='destroy_after' then pivot.gone=true;view.gone=true end
 if scenario=='new_actor' then base=rig('base');model=base end
 if scenario=='lost_constraint' then constraint.get_constraintActive=false end
 if scenario=='corrupt' then S.innerIds[0]=-1000 end
 if scenario=='lost_mesh' then view.renderers[1].get_sharedMesh=obj('Mesh','view') end
 local allowed,key=L.canResume(ctx,t)
 assert(allowed and type(key)=='string')
 S.identity,S.fast,S.seen=key,true,session
 hideCount,firstHide,visibleAt,shownAfter,seen,sourceSeen=0,nil,nil,nil,{},{}
 local at=frame
 local ok,msg=run(L.apply)
 assert(#errors==0,table.concat(errors,','))
 assert(ok,msg)
 assert(hideCount==8 and acquired==1 and disposed==0 and S.handle==oldasset)
 local ticks=frame-at
 total=total+ticks
 if scenario=='cycle' or scenario=='warm' then
  assert(S.anchor==oldpivot and assigned==1 and ticks<first,'no warm reuse')
 else
  assert(S.anchor~=oldpivot and oldpivot.gone and assigned==2,'failed to rebuild')
 end
 for k=1,38 do frame=frame+1;assert(L.check(ctx,S,1/60)) end
end
assert(L.clear(ctx,S,false))
restored()
assert(pivot.gone and acquired==1 and disposed==1 and not shown())
assert(#errors==0,table.concat(errors,','))
return {acquired=acquired,disposed=disposed,loops=loops,initial=first,average=total/loops}
"""
out={}
for name in 'warm cycle destroyed destroy_after new_actor lost_constraint corrupt lost_mesh switch session stop_parked cancel'.split():
 vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 print('checking',name,flush=True)
 out[name]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),'fast_reload',name))
summary=dict(scope='Offline Lua mock, no client. Simulated 5 frame visibility delay.',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('Resident.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'resident simulations passed',out['cycle'])
