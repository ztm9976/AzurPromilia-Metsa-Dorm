"""Replay the measured UI signature, including wrong scene, slot order and count."""
from pathlib import Path
from _paths import report_path
import hashlib,json
here=Path(__file__).resolve().parent
env={'__file__':str(here/'Pages.py')}
exec((here/'Pages.py').read_text('utf8').split('out={}',1)[0],env)
LuaRuntime,files=env['LuaRuntime'],env['files']
suite=env['suite'].partition('local isteam=')[0]
suite=suite.replace('dress and 390 or 212,dress and 486 or 444',"""dress and 390 or (scenario=='extra' and 245 or 244),dress and 486 or (scenario=='more' and 347 or 346)""")
suite=suite.replace('   for b=1,m do',"""   if not dress then
    local amounts={97,129,10,26,26,2,6,50}
    if scenario=='more' then amounts[1]=98 end
    if scenario=='wrong' then amounts[3],amounts[4]=26,10 end
    m=amounts[#o.renderers+1]
   end
   for b=1,m do""")
suite+=r"""
local isworld=scenario=='world'
local chain=scenario=='team' and {'#','point_hero_3','Points','Model','pre_formation_ui_default'} or
 {baseName, '#','pre_ui_timelineAsset_Base','#','Main'}
local parent
for j=#chain,1,-1 do parent=node(chain[j],'page',parent)end
base=rig('base',isworld and node('AzurWorld','other') or parent)
if not isworld and scenario~='team' then
 base.avatar.get_transform=node(baseName,'base',base.get_transform)
end
displayed={base.avatar}
model=isworld and base or rig('base',node('AzurWorld','world'))
local t={world=8,session=session}
local accept=scenario=='team' or scenario=='role'
if isworld then
 S.fast=true;S.seen=session
 local task=coroutine.create(function()return L.apply(ctx,S)end)
 local ok,msg
 for i=1,200 do
  frame=frame+1
  ok,msg=coroutine.resume(task)
  if not ok or coroutine.status(task)=='dead' then break end
 end
 assert(not ok and string.find(msg,'规格不符') and S.sourceSlots==346 and S.sourceUsed==244,msg)
 assert(L.clear(ctx,S))
else
 local candidate=false
 for i=1,260 do
  frame=frame+1
  candidate=L.pageTick(ctx,t,1/60,i>2) or candidate
  if hideCount>0 then break end
 end
 assert(candidate,'did not try page')
 assert(L.closePages(ctx))
end
assert(acquired==(accept and 1 or 0) and acquired==disposed,'resources')
assert(hideCount==(accept and 8 or 0),'incorrect visibility')
for _,r in ipairs(base.renderers)do assert(not r.get_forceRenderingOff)end
assert(#errors==0,table.concat(errors,','))
return {accepted=accept,hidden=hideCount,acquired=acquired,disposed=disposed}
"""
out={}
for name in 'role team wrong more extra world'.split():
 vm=LuaRuntime(register_eval=False,register_builtins=False,max_memory=64*1024*1024)
 print(name,flush=True)
 out[name]=dict(vm.execute(suite,vm.table_from({k:v.decode('utf8') for k,v in files.items()}),'fast_reload',name))
summary=dict(scope='Offline high detail 244/346, configured parts, rejects world, changed counts and changed layout.',passed=len(out),results=out,sha256={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
report_path('Dense.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf8')
print(len(out),'signature simulations passed')
