"""All objects simulated, apply from an already open character screen."""
from pathlib import Path
from _paths import report_path
import json, hashlib
here=Path(__file__).resolve().parent
env={'__file__':str(here/'MenuRoundtrip.py')}
exec((here/'MenuRoundtrip.py').read_text('utf8').split('results={}',1)[0],env)
LuaRuntime,files=env['LuaRuntime'],env['files']
suite=env['suite'].partition('displayed={model.avatar}')[0]
suite=suite.replace("if m=='get_scene' and o.syntheticScene", """if m=='get_isVisible' and actors[o]==model and o.owner=='base' and o.get_gameObject.get_layer==13 then return false end
 if m=='get_scene' and o.syntheticScene""")
suite=suite.replace("check(not w.pivot.get_activeSelf and not w.asset.released,'world not parked')","check(not w.pivot and not w.asset,'created world under hidden page')")
suite+=r"""
local pg=actor(scenario=='team' and 'team' or 'role')
local function hidden(layer)
 for _,r in ipairs(model.renderers)do r.get_gameObject.get_layer=layer;r.get_enabled=layer~=13 end
end
hidden(13)
displayed={model.avatar,pg.avatar}
issue('apply')
untilTrue(function()return state=='waiting_world'end,40)
check(not owners[model.GetInstanceID].pivot and acquired==0,'premature display')
if scenario~='cancel' then
 untilTrue(function()return pg.renderers[1].get_forceRenderingOff end,110)
 for i=1,20 do tick();flags(pg,true);flags(model,false)end
 if scenario~='f8' then
  pg.get_activeInHierarchy=false
  displayed={model.avatar}
  for i=1,22 do tick();flags(pg,false);flags(model,false);check(acquired==1,'hidden world shown') end
  hidden(7)
  untilTrue(function()return state=='active' end,120)
  flags(model,true)
 end
end
key=true;untilTrue(function()return state=='ready' end,3)
flags(model,false);flags(pg,false)
check(host.on_stop(ctx) and hides==restores and acquired==disposed,'failed cleanup')
assert(#errors==0,table.concat(errors,','))
return {hides=hides,restores=restores,acquired=acquired,disposed=disposed}
"""
out={}
for name in 'high_role team high_f8 high_cancel'.split():
 vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 print(name,flush=True)
 out[name]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),'fast_reload',name))
summary=dict(scope='Synthetic apply with a pre-existing page, hidden world, F8 and return.',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('MenuStart.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'menu-start checks passed')
