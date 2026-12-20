"""Exercise short-lived successful reentry followed by a lighter replacement, using synthetic data."""
from pathlib import Path
from _paths import MOD, report_path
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
files['main']=(MOD / 'main.lua').read_bytes()
suite=suite.split("local function run(fn)",1)[0].replace('local function rig(owner,parent)','local light,holdBack=false,false\nlocal function rig(owner,parent)')
suite=suite.replace('or 212,dress and 486 or 444','or (light and 151 or 210),dress and 486 or (light and 276 or 444)')
suite=suite.replace('function g.invoke(o,m,sig,i,j,k)',"""local hidden,restored=0,0
function g.invoke(o,m,sig,i,j,k)
 if o.owner=='base' and m=='set_forceRenderingOff' then
  check(o.kind=='SkinnedMeshRenderer' and original[o],'foreign source')
  if i then
   check(not o.get_forceRenderingOff,'duplicate ownership')
   hidden=hidden+1
  else
   check(o.get_forceRenderingOff,'not hidden')
   restored=restored+1
  end
  o.get_forceRenderingOff=i
  return
 end
 if o.owner=='view' and m=='get_isVisible' and holdBack then return false end""")
suite+=r"""
local host=env.require('main')
local cfg={session=session}
local state,nonce,note
local ready,key,count=true,false,0
local cached,small,background=false,false,false
ctx.world_ready=function()return ready end
ctx.key_down=function()return key end
ctx.setting=function(k,d)return cfg[k] or d end
ctx.report=function(p,n)state=p;nonce=n:match('^%[([a-f0-9]+)%]');note=n end
ctx.log=function(s)
 if s:find('复用睡衣实例') then cached=true end
 if s:find('骨槽暂少') then small=true end
 if s:find('已恢复原皮，保留睡衣') then background=true end
end
local function issue(a)
 count=count+1
 cfg.action=a;cfg.revision=string.format('%032x',count);cfg.nonce=nonce
end
local function tick()
 frame=frame+1
 host.on_tick(ctx,1/40)
 assert(#errors==0,table.concat(errors,','))
end
local function untilState(p,n)
 for k=1,n do
  tick()
  if state==p then return k end
  if state=='blocked' and p~='blocked' then break end
 end
 error(p..' expected, got '..state..' '..note)
end
local function allFlags(actor,b)
 for _,r in ipairs(actor.renderers)do assert(r.get_forceRenderingOff==b,'bad ownership')end
end
host.on_start(ctx)
room=rig('room')
issue('record');untilState('captured',30)
room=nil;base=rig('base');model=base
issue('apply');untilState('active',65)
allFlags(base,true)
assert(acquired==1 and assigned==1)
ready=false;untilState('waiting_world',1);allFlags(base,false)
ready=true;untilState('active',15);allFlags(base,true)
assert(cached and assigned==1)
local first=base
light=true;base=rig('base');model=base
untilState('waiting_world',1);allFlags(first,false)
local beta=base
tick()
assert(small and state=='waiting_world')
allFlags(base,true)
local length=({early=18,late=70,steady=104,abort=70,world=70,vanish=68})[scenario]
for j=1,length do
 tick()
 if j==59 then allFlags(base,true) end
 if j==60 then
  allFlags(base,false)
  assert(background and acquired==1 and disposed==0)
 end
end
if scenario=='world' then
 world=17;untilState('ready',3)
elseif scenario=='abort' then
 key=true;untilState('ready',1)
else
 if scenario~='steady' then
  if scenario=='vanish' then pivot.gone=true;view.gone=true end
  light=false;base=rig('base');model=base;tick()
  allFlags(beta,false)
 end
 untilState('active',90)
 allFlags(base,true)
 assert(assigned==2 and acquired==1 and disposed==0)
 key=true;untilState('ready',1)
end
allFlags(beta,false);allFlags(first,false);allFlags(base,false)
assert(acquired==1 and disposed==1 and hidden==restored and host.on_stop(ctx))
return {small=small,cached=cached,background=background,hidden=hidden,restored=restored,disposed=disposed,acquired=acquired}
"""
out={}
for name in 'early late steady abort world vanish'.split():
 vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
 print('checking',name,flush=True)
 out[name]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),'fast_reload',name))
summary=dict(scope='Offline host, synthetic 210/151 weighted joints and 444/276 slots. No game assets.',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('Transfer.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'transfer simulations passed',out['late'])
