"""Force the actual skeleton scan to miss the early handoff deadline."""
from pathlib import Path
from _paths import report_path
import json, hashlib
here=Path(__file__).resolve().parent
env={'__file__':str(here/'Combined.py')}
exec((here/'Combined.py').read_text('utf8').split('cases = """',1)[0],env)
files,vmtype=env['files'],env['LuaRuntime']
s=env['suite'].split("if scenario=='manual_key' then",1)[0]
s=s.replace("if o.owner=='base' and m=='get_isVisible' then return false end","if o.owner=='base' and m=='get_isVisible' then return not o.get_forceRenderingOff end")
s=s.replace("check(insideCover and not o.get_forceRenderingOff","check((insideCover or (restores==8 and shownAfter and frame>=shownAfter+1)) and not o.get_forceRenderingOff")
s=s.replace('L.apply=function(...)','local loading\nL.apply=function(...)\n loading=select(2,...)')
s+=r"""
for i=1,50 do
 nextTick()
 if loading and loading.step=='核对独立骨架' then break end
end
assert(loading and loading.step=='核对独立骨架' and loading.cover and restores==0)
frame=frame+1
host.on_tick(ctx,1.51)
assert(state=='scanning' and not loading.cover and loading.slow and restores==8)
restored()
if scenario=='late' then
 for i=1,38 do
  frame=frame+1;host.on_tick(ctx,1/60)
  if state=='active' then break end
  restored()
 end
 assert(state=='active' and shown() and hiddenWrites==16 and restores==8)
 return keyCancel()
elseif scenario=='timeout' then
 frame=frame+1;host.on_tick(ctx,3)
 assert(state=='blocked' and restores==8 and hiddenWrites==8)
 return finish()
else
 return keyCancel()
end
"""
out={}
for name in ['late','timeout','cancel']:
 vm=vmtype(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 data=vm.table_from({k:v.decode('utf8') for k,v in files.items()})
 out[name]=dict(vm.execute(s,data,'stop',name))
 print(name,out[name]['hidden'],out[name]['restored'])
summary=dict(scope='Offline host mock with 1.51 second scan delay',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('Slow.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
