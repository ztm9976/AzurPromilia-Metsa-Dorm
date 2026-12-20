"""Offline early-cover lifecycle. Extract the isolated scene without executing Render.py."""
from pathlib import Path
from _paths import MOD, report_path
import ast
import hashlib
import json

here = Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

files = {k: (MOD / (k + '.lua')).read_bytes() for k in ('look', 'mapping', 'offset')}
fixture = (here / 'Render.py').read_bytes()
scene = next(ast.literal_eval(stmt.value) for stmt in ast.parse(fixture).body
             if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)
             and stmt.targets[0].id == 'suite')
setup, marker, _ = scene.partition('room=nil;base=rig(\'base\');model=base')
assert marker, 'Render fixture needs updating'
suite = setup + marker + r"""
local ticket={world=world,session=session}
local begin=frame
local phase='probe'
local initial,owned,restored={},{},{}
local released,reads,misses=0,0,0
local attempts,silent,retry=0,false,false
local invoke=g.invoke
if test=='pre_hidden' then base.renderers[4].get_forceRenderingOff=true end
for _,r in ipairs(base.renderers)do initial[r]=r.get_forceRenderingOff end

-- All source renderers are outside the camera on entry. Only the dedicated
-- source-flag path changes here: all other mock operations use Render's guards.
function g.invoke(o,m,sig,...)
 if o.owner=='base' and m=='get_isVisible' then reads=reads+1;return false end
 if o.owner=='base' and m=='set_forceRenderingOff' then
  local flag=...
  check(initial[o]~=nil and not initial[o],'wrote foreign or already-hidden renderer')
  check(type(flag)=='boolean' and sig[1]=='System.Boolean','wrong flag signature')
  if flag then
   check(phase=='cover' and frame==begin,'initial cover was delayed or repeated')
   check(not owned[o] and not o.get_forceRenderingOff,'duplicate cover write')
   attempts=attempts+1
   if attempts==3 and test=='write_throw' then error('synthetic setter error') end
   if attempts==3 and test=='write_ignored' then silent=true;return end
   owned[o]=true;o.get_forceRenderingOff=true;hideCount=hideCount+1
   firstHide=firstHide or frame
   if attempts==3 and test=='write_then_throw' then error('synthetic error after mutation') end
  else
   check(owned[o] and not restored[o],'restored unmodified or already-restored flag')
   if (test=='restore_retry' or test=='active_restore_retry') and not retry then
    retry=true;error('temporary restore error')
   end
   released=released+1;restored[o]=true;o.get_forceRenderingOff=false
  end
  return
 end
 return invoke(o,m,sig,...)
end
local allowed,identity=L.canResume(ctx,ticket)
assert(allowed==true and type(identity)=='string' and #identity>0,'missing canResume identity')
S.seen=ticket.session
if test=='wrong_session' then session='999' end
if test=='wrong_world' then world=9 end
if test=='wrong_identity' then identity=identity..'/stale' end
if test=='replacement_before' then model=rig('base') end
if test=='mesh_before' then base.renderers[8].get_sharedMesh=obj('Mesh','base') end
if test=='disabled_before' then base.renderers[8].get_enabled=false end
phase='cover'
local called,covered,note=pcall(L.cover,ctx,S,ticket,identity)
if not called then note=covered;covered=false end
assert(frame==begin and acquired==0 and not view and not pivot,'cover yielded or created a display')
local rejected=({wrong_session=true,wrong_world=true,wrong_identity=true,replacement_before=true,
 mesh_before=true,disabled_before=true,write_throw=true,write_ignored=true,write_then_throw=true,
 pre_hidden=true})[test]
if rejected then
 assert(covered~=true,'cover accepted invalid state')
 if test:match('^write_') then
  assert(attempts==3 and hideCount==(test=='write_then_throw' and 3 or 2),'partial write not reached')
  if test=='write_ignored' then assert(silent) end
 else assert(attempts==0,'failed preflight wrote to source') end
else
 assert(covered==true and S.fast and S.cover and hideCount==8 and firstHide==begin, 'no same-frame cover: '..tostring(note))
 for r in pairs(initial) do assert(r.get_forceRenderingOff,'initial cover incomplete') end
end
local applied,cancelled=false,false
local skip=test=='cancel_before' or test=='restore_retry'
if covered and not skip then
 phase='apply';S.fast=true;S.identity=identity
 if test=='session_before_apply' then session='999' end
 if test=='world_before_apply' then world=9 end
 local co=coroutine.create(function()return L.apply(ctx,S)end)
 for n=1,1300 do
  frame=frame+1
  local ok,msg=coroutine.resume(co)
  if not ok or coroutine.status(co)=='dead' then
   applied=ok;note=msg;break
  end
  for r in pairs(initial) do if not r.get_forceRenderingOff then misses=misses+1 end end
  if (test=='cancel_loading' and asset and not view) or (test=='cancel_view' and view)
   or (test=='cancel_first_draw' and shownAfter) then cancelled=true;break end
  if test=='fast_model_change' and visibleAt and model==base then model=rig('base') end
  if test=='fast_world_change' and visibleAt then world=9 end
  if test=='fast_session_lost' and shownAfter then session='999' end
  if test=='mesh_during' and shownAfter then base.renderers[1].get_sharedMesh=obj('Mesh','base') end
 end
 assert(cancelled or coroutine.status(co)=='dead','unbounded application')
 assert(misses==0,'source became visible before handover')
 local expect=test=='fast_reload' or test=='fast_sparse' or test=='active_restore_retry'
 assert(applied==expect,'unexpected apply result '..tostring(note))
 if applied then
  assert(type(note)=='string' and S.cover==nil and #S.hidden==8,'cover did not transfer to active display')
  assert(shownAfter and frame>=shownAfter+1 and not next(sourceSeen),'premature or base-dependent reveal')
  local unique={}
  for _,p in ipairs(S.hidden) do
   assert(owned[p.r] and p.r.get_forceRenderingOff and not unique[p.r],'wrong hidden renderer')
   unique[p.r]=true
  end
  if test=='fast_sparse' then assert(S.vis==7) end
  for i=1,12 do assert(L.check(ctx,S,1/60)) end
 elseif test:match('^cancel_') then assert(cancelled,'did not reach cancellation point')
 elseif test=='remote' or test=='session_before_apply' then assert(acquired==0)
 elseif test=='fast_culled' then assert(visibleAt and not shownAfter)
 elseif test=='fast_session_lost' or test=='mesh_during' then assert(shownAfter)
 elseif test=='fast_model_change' or test=='fast_world_change' then assert(visibleAt) end
end
phase='clear'
local ok,why,status=L.clear(ctx,S,false)
if test=='restore_retry' or test=='active_restore_retry' then
 assert(retry and not ok and status=='pending','interrupted restore was treated as complete')
 ok,why=L.clear(ctx,S,false)
end
assert(ok,why)
assert(L.clear(ctx,S,false)==true,'repeated cleanup failed')
for r,flag in pairs(initial) do
 assert(r.get_forceRenderingOff==flag,'did not restore original visibility')
 if owned[r] then assert(restored[r],'missing restore') end
end
for r,bones in pairs(original) do
 if r.owner=='base' then
  assert(r.get_forceRenderingOff==(initial[r] or false),'changed unrelated source')
  for i,t in ipairs(bones) do assert(t==r.get_bones[i],'source bone changed') end
 end
end
assert(acquired==disposed and (not pivot or pivot.gone) and (not view or view.gone),'leaked display or handle')
assert(released==hideCount and #errors==0,table.concat(errors,','))
return {covered=covered==true,active=applied,hidden=hideCount,restored=released,elapsed=frame-begin,
 firstHide=firstHide and firstHide-begin,firstVisible=shownAfter and shownAfter-begin,
 acquired=acquired,disposed=disposed,restoreRetried=retry,cancelled=cancelled or test=='cancel_before',
 baseVisible=false,sourceVisibilityReads=reads,uncoveredDuringApply=misses}
"""
cases = """fast_reload fast_sparse cancel_before cancel_loading cancel_view cancel_first_draw
wrong_session wrong_world wrong_identity replacement_before mesh_before disabled_before pre_hidden
write_throw write_then_throw write_ignored restore_retry active_restore_retry
session_before_apply world_before_apply fast_world_change fast_model_change fast_session_lost mesh_during
remote wrong_asset invalid_source fast_culled fast_no_head""".split()
results, errors = {}, {}
for case in cases:
    vm = LuaRuntime(register_eval=False, register_builtins=False, max_memory=64*1024*1024)
    try:
        results[case] = dict(vm.execute(suite, vm.table_from({k: v.decode('utf8') for k, v in files.items()}), case))
    except Exception as exc:
        errors[case] = str(exc)
        print('FAIL', case, exc)
if errors:
    raise AssertionError(f'{len(errors)}/{len(cases)} failed: {list(errors)}')
report = {'scope': 'Synthetic first-frame cover tests only. Tick zero is the first accepted resume probe.',
          'passed': len(results), 'results': results, 'fixture_sha256': hashlib.sha256(fixture).hexdigest(),
          'sha256': {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
report_path('Early.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf8')
print(f'{len(results)} first-frame cover scenarios passed.')
