# SPDX-License-Identifier: AGPL-3.0-only
# Tests of the standalone adaptation of Lazarites' SpecialDormOutfit, v1.6.1.
"""Offline host mock. Reports go to build/tests."""
import base64
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import runpy

from lupa.lua54 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mods/atelier.metsa.retarget"
TOOL = runpy.run_path(str(ROOT / "tools/lab_mesh.py"))


def topology():
    assert TOOL["generate"]() == TOOL["TARGET"].read_bytes()
    source = json.loads(TOOL["SOURCE"].read_bytes())
    rows, refs, bones, _, indices = TOOL["compile_patch"](source)
    assert (len(rows), len(refs), len(bones)) == (1225, 187, 12)
    assert min(indices) == 0 and max(indices) == 1224 and len(indices) == 7092
    edges = Counter()
    for i in range(0, len(indices), 3):
        tri = indices[i:i+3]
        edges.update(tuple(sorted(pair)) for pair in zip(tri, tri[1:] + tri[:1]))
    boundary = {i for edge, count in edges.items() if count == 1 for i in edge}
    fixed = {i for i, row in enumerate(rows) if row[1:4] == [0, 0, 0]}
    assert boundary == fixed == set(range(84))
    tone = json.loads(TOOL["SOURCE"].with_name("misha-skin-tone.json").read_bytes())
    assert rows and tone["skinSamples"][0] == source["rules"][0]["edits"]["append"][0]["uv"][0]
    for case in ("wrong source", "invalid weight", "slot", "out of range",
                 "duplicate triangle", "degenerate", "bad uv", "nonfinite"):
        malformed = copy.deepcopy(source)
        rule = malformed["rules"][0]
        row = rule["edits"]["append"][0]
        tri = rule["keep"]["extra"]
        if case == "wrong source":
            row["source"] = 14787
        elif case == "invalid weight":
            row["weights"][0] = 0.1
        elif case == "slot":
            row["indices"][0] = 166
        elif case == "out of range":
            tri[0] = 14786
        elif case == "duplicate triangle":
            tri[:3] = tri[3:6]
        elif case == "degenerate":
            tri[0] = tri[1]
        elif case == "bad uv":
            row["uv"][1][0] = 1
        else:
            row["positionDelta"][1] = float("nan")
        try:
            TOOL["compile_patch"](malformed)
        except ValueError:
            continue
        raise AssertionError("accepted " + case)
    print("topology OK, 8 damaged inputs rejected")


SUITE = r"""
local P=modules.patchmesh
function require(name) return assert(modules[name],name) end
local function run(mode)
 local g,S={},{}
 local writes,frames,allocated,calls,gpu,disposed=0,0,{},0,0,0
 local fail=false
 local hot=mode:match('^hot_')
 local hidden=not hot
 local scene,removed=false,{}
 local R={id=11}
 local src={id=12,readOnly=true}
 local parent={id=13,readOnly=true}
 local pose={length=170}
 local bones={length=170}
 for i=0,169 do bones[i]={id=1000+i,readOnly=true} end
 local page=mode:match('^page_') or mode=='hot_page'
 local adjusted=page and (mode=='page_left' or mode=='page_right' or mode=='page_front' or mode=='page_rotated')
 local tilted=mode=='page_rotated'
 local hx,hy,hz=0,1,.26
 if mode=='page_right' then hx=.24 end
 if mode=='page_front' then hx,hz=.12,.20 end
 if mode=='page_high' then hy=.70 end
 if tilted then hx,hy=.12,.88 end
 local ax,ay=tilted and 1 or 0,tilted and 0 or 1
 if page or mode=='formation' then
  S.page={kind=page and '角色页' or '编队页'}
  bones[0].name='Hips'
  bones[1].name=mode=='page_unknown' and 'Missing' or 'LowerBack'
  local function bind(x,y,z)
   return {text=string.format('1 0 0 %.7f 0 1 0 %.7f 0 0 1 %.7f 0 0 0 1',-x,-y,-z)}
  end
  pose[0]=bind(hx,hy,hz)
  pose[1]=mode=='page_invalid' and pose[0] or bind(hx+ax*.13,hy+ay*.13,hz)
 end
 local root=bones[0]
 local material={id=25}
 local origin={id=14}
 local transform={id=15}
 local old=23
 S.anchor={id=16};S.objectType='Object';S.GO='GameObject'
 S.dst={id=17};S.destId=17;S.tid=5;S.pivot={id=18};S.pivotId=18
 S.views={{group=5,id=11,r=R,mesh=12}};S.base={{id=21,mesh=old}}
 local channel={
  vertices={x=.12,y=1,z=.31},normals={x=0,y=0,z=1},
  tangents={x=1,y=0,z=0,w=-1},colors={r=.13,g=.25,b=.7,a=1}}
 local function owner(k)
  local v={id=#allocated+100,kind=k,owned=true,live=true}
  allocated[#allocated+1]=v
  return v
 end
 function g.find(ns,n) return n end
 function g.reflection_type(t) return t end
 function g.get(v,n) return assert(v[n],n) end
 function g.fields(v)
  assert(v.bw)
  local members={}
  for i=0,3 do
   members[#members+1]={name='m_BoneIndex'..i,type='System.Int32',static=false}
   members[#members+1]={name='m_Weight'..i,type='System.Single',static=false}
  end
  if mode=='badfields' then members[8].static=true end
  return members
 end
 function g.set(v,n,x)
  if not v.bw then writes=writes+1;error('foreign field edit') end
  if mode~='ignored_field' then v[n]=x end
 end
 function g.new(k,sig,...)
  if k=='Mesh' or k=='GameObject' then
   assert(not scene)
   if mode=='bad_allocator' and k=='Mesh' then return src end
   return owner(k)
  end
  return {...}
 end
 function g.invoke(o,m,sig,...)
  calls=calls+1
  local p,q,r,s,t=...
  assert(type(sig)=='table' and #sig==select('#',...),m..': invalid signature')
  if m=='GetInstanceID' then return assert(o.id) end
  if m=='get_Length' then return assert(o.length) end
  if m=='get_parent' then
   if o==S.dst then return S.pivot end
   if o==transform then return scene and origin or parent end
  end
  if m=='IsChildOf' then return o==parent and p==S.dst and mode~='outside' end
  if m=='get_activeSelf' then return o.active end
  if m=='get_bindposes' then return pose end
  if m=='get_vertexCount' then
   if o==src then return mode=='layout' and 14786 or 14787 end
   return o.vertices and o.vertices.length or 0
  end
  if m=='get_subMeshCount' then return 1 end
  if m=='GetIndexCount' then return o==src and 68469 or o.triangles.length end
  if m=='GetTopology' or m=='GetBaseVertex' then return 0 end
  if m=='get_name' then return o.name or (mode=='wrong' and 'mesh_clothtrans' or 'mesh_cloth') end
  if m=='ToString' then assert(page and p=='F7');return o.text end
  if m=='get_sharedMesh' then return o==R and src or o.sharedMesh end
  if m=='get_forceRenderingOff' then return hidden end
  if m=='get_transform' then return o==R and parent or transform end
  if m=='get_bones' then return o==R and bones or o.bones end
  if m=='get_boneWeights' then return o.boneWeights end
  if m=='get_layer' then return 7 end
  if m=='get_rootBone' then return root end
  if m=='get_gameObject' then return o.go or origin end
  if m=='get_localBounds' then return 'bounds' end
  if m=='get_sharedMaterial' then return material end
  if m=='get_isReadable' then return mode=='cpu' end
  if m:sub(1,4)=='get_' and channel[m:sub(5)] then
   assert(mode=='cpu','read non-readable mesh')
   return {length=14787,channel=channel[m:sub(5)]}
  end
  if o=='Time' then return mode=='clock' and calls*.00005 or 0 end
  if o=='Object' then
   if m=='op_Implicit' then return p.live~=false end
   if m=='Destroy' then
    if not p.owned then writes=writes+1;error('foreign destroy') end
    if mode=='retry' and not fail then fail=true;error('busy') end
    assert(not removed[p],'double destroy')
    removed[p]=true
    if mode~='pending' and mode~='hot_pending' then p.live=false end
    return
   end
  end
  if o=='Array' then
   if m=='CreateInstance' then return {length=q,kind=p} end
   if m=='Copy' then
    assert(sig[1]=='System.Array' and sig[3]=='System.Array')
    for j=0,t-1 do r[s+j]=assert(p[q+j]) end
    return
   end
  end
  if m=='HasVertexAttribute' then return mode~='nogpu' end
  if m=='GetVertexAttributeDimension' then return p<2 and 3 or 4 end
  if m=='GetVertexAttributeFormat' or m=='GetVertexAttributeStream' then return 0 end
  if m=='GetVertexAttributeOffset' then return ({0,12,24,40})[p+1] end
  if m=='GetVertexBufferStride' or m=='get_stride' then return 56 end
  if m=='GetVertexBuffer' then gpu=gpu+1;return {gpu=true} end
  if m=='get_count' then return 14787 end
  if m=='GetData' then
   if mode=='gpu_error' or (mode=='hot_recover' and gpu==1) then error('unavailable') end
   local v=string.pack('<ffffffffffffff',.12,1,.31,0,0,1,1,0,0,-1,.13,.25,.7,1)
   p.bytes=v:rep(14787)
   return
  end
  if m=='Dispose' then assert(o.gpu);disposed=disposed+1;return end
  if o=='Convert' and m=='ToBase64String' then return encode(p.bytes:sub(q+1,q+r)) end
  if o=='Convert' and m=='FromBase64String' then
   local bytes=decode(p)
   return {bytes=bytes,length=#bytes}
  end
  if o=='Buffer' and m=='BlockCopy' then
   assert(r.length*4==t and t==p.length and q==0 and s==0)
   for i=0,r.length-1 do r[i]=string.unpack('<i4',p.bytes,1+i*4) end
   if mode=='byte_order' then r[0]=0 end
   return
  end
  if m=='GetValue' then
   if o.channel then return o.channel end
   if o.kind=='BoneWeight' and not o[p] then return {bw=true} end
   return assert(o[p],p)
  end
  if m=='SetValue' then
   assert(o~=bones and o~=pose and q>=0 and q<o.length)
   assert(type(p)=='table' and sig[1]=='System.Object')
   if p.bw then local w={};for k,v in pairs(p) do w[k]=v end;p=w end
   o[q]=p
   return
  end
  if m=='SetParent' then assert(o==transform and p==parent and q==false);return end
  if not (o.owned or o.bw) then writes=writes+1;error('foreign write '..m) end
  if m=='SetActive' then
   if mode=='hot_activation' and p then error('unavailable') end
   o.active=p;return
  end
  if m=='AddComponent' then
   assert(p=='SkinnedMeshRenderer' and o.kind=='GameObject' and not o.active)
   if mode=='component_error' or mode=='hot_component' then error('no component') end
   if mode=='foreign' then return R end
   return {owned=true,id=501,go=o}
  end
  if m:sub(1,4)=='set_' then
   if o.bw and (mode=='fields' or mode=='badfields' or mode=='ignored_field') then
    error('Method signature unavailable: '..m)
   end
   if m=='set_normals' and mode=='mesh_error' then error('unsupported') end
   if m=='set_bones' and mode=='bind_error' then o.bones={length=1};return end
   o[m:sub(5)]=p;return
  end
  error('unexpected '..m)
 end
 local ctx={game=g}
 if hot then
  local controller={sentinel=true}
  S.contact,S.ticks,S.seen,S.world,S.step=controller,0,'session',7,'跟随'
  local function step(on,allow,expect)
   S.ticks=S.ticks+1
   local visible,phase,detail=P.sync(ctx,S,on,allow)
   assert(disposed==gpu and writes==0 and S.contact==controller and S.step=='跟随')
   assert(S.labPatched==visible and visible==(phase=='on'))
   if expect then assert(phase==expect,phase..' expected '..expect..' '..tostring(detail)) end
   if phase=='building' then
    frames=frames+1
    assert(S.patchWork and not S.patchmesh and #allocated==0)
   end
   if phase=='on' then assert(S.patchmesh.go.active and not S.patchWork) end
   if phase=='failed' then assert(detail and not S.patchWork and not visible) end
   return phase
  end
  for i=1,35 do step(false,true,'off') end
  step(true,false,'paused')
  assert(calls==0 and gpu==0 and #allocated==0)
  hidden=true
  step(true,true,'paused')
  assert(gpu==0 and not S.patchWork)
  hidden=false
  if mode=='hot_recover' then
   step(true,true,'failed')
   for i=1,50 do step(true,true,'failed') end
   assert(gpu==1 and not S.patchmesh)
   step(false,false,'off')
  end
  for i=1,3 do step(true,true,'building') end
  if mode=='hot_stop' then
   assert(P.clear(ctx,S) and P.clear(ctx,S) and not S.patchWork and #allocated==0)
   return frames
  elseif mode=='hot_cancel' or mode=='hot_pause' or mode=='hot_hide' then
   if mode=='hot_pause' then
    S.suspended=true
    step(true,true,'paused')
    S.suspended=nil
   elseif mode=='hot_hide' then
    assert(P.visible(g,S,false))
    hidden=true
    step(true,true,'paused')
    hidden=false
   else
    step(false,true,'off')
   end
   assert(not S.patchWork and not S.patchmesh and gpu==1)
   step(true,true,'building')
   assert(gpu==2)
  elseif mode=='hot_world' or mode=='hot_session' then
   if mode=='hot_world' then S.world=15 else S.seen='another' end
   step(true,true,'failed')
   assert(not S.patchWork and not S.patchmesh and gpu==1 and #allocated==0)
   assert(P.clear(ctx,S))
   return frames
  end
  local phase
  for i=1,150 do
   phase=step(true,true)
   if phase~='building' then break end
  end
  if mode=='hot_component' or mode=='hot_activation' then
   assert(phase=='failed' and #allocated==2 and gpu==1)
   for i=1,30 do step(true,true,'failed') end
   assert(not S.patchmesh and gpu==1)
  else
   assert(phase=='on' and #allocated==2,phase)
   local a=S.patchmesh
   if mode=='hot_page' then assert(a.waistNote:find('角色页内收')) end
   local before=gpu
   step(false,true,'off')
   assert(a.go.active==false)
   for i=1,15 do step(false,true,'off') end
   if mode=='hot_rebind' then
    bones[165]={id=9999}
    step(true,true,'failed')
    assert(not S.patchmesh)
   else
    step(true,true,'on')
    assert(S.patchmesh==a and a.go.active)
    step(true,false,'paused')
    assert(not a.go.active)
    step(true,true,'on')
    S.parked=true
    step(true,true,'paused')
    assert(not a.go.active)
    S.parked=nil
    step(true,true,'on')
    assert(a.go.active and S.patchmesh==a)
   end
   assert(gpu==before and #allocated==2)
   if mode=='hot_pending' then
    local done,why,flag=P.clear(ctx,S)
    assert(not done and why and flag=='pending' and not a.go.active)
    assert(not P.clear(ctx,S))
    for _,v in ipairs(allocated) do v.live=false end
   end
  end
  assert(P.clear(ctx,S) and P.clear(ctx,S))
  assert(not S.patchmesh and not S.patchWork and not S.labPatched and writes==0)
  for _,v in ipairs(allocated) do assert(removed[v] and not v.live) end
  return frames
 end
 local function checkpoint()
  assert(#allocated==0 and gpu==disposed,'resources held across yield')
  frames=frames+1
  if mode=='cancel' and frames==2 then error('cancelled') end
  if mode=='swap' and frames==4 then bones[165]={id=992} end
  if mode=='change' and frames==4 then src.id=99 end
 end
 if mode=='source' then S.base[1].id=11 end
 assert(P.visible(g,S,false) and P.clear(ctx,S))
 local ok,done,msg=pcall(P.apply,ctx,S,checkpoint)
 assert(gpu==disposed and writes==0)
 if mode=='cancel' then
  assert(not ok and done:find('cancelled') and #allocated==0 and not S.patchmesh)
  return frames
 end
 assert(ok,tostring(done))
 if page or mode=='formation' or mode=='cpu' or mode=='gpu' or mode=='clock' or mode=='pending' or mode=='retry' or mode=='fields' then
  assert(done,msg)
  assert(#allocated==2 and frames>=35 and frames<260)
  local a=S.patchmesh
  assert(a.ready and not a.go.active and a.r.rootBone==root and a.r.bones==bones)
  assert(a.r.sharedMaterial==material and a.r.sharedMesh==a.mesh and a.go.layer==7)
  assert(a.mesh.bindposes==pose and a.mesh.uv==a.mesh.uv2)
  local data=modules.patchmesh_data
  local changed,peak=0,0
  for i=0,1224 do
   local v=data.rows[i+1]
   local w=a.mesh.boneWeights[i]
   local q=a.mesh.vertices[i]
   local x,y,z=.12+v[2],1+v[3],.31+v[4]
   local dx,dy,dz=x-q[1],y-q[2],z-q[3]
   local distance=math.sqrt(dx*dx+dy*dy+dz*dz)
   local weight=0
   for k=1,4 do
    if v[15+k]==0 then weight=weight+v[19+k]
    elseif v[15+k]==1 then weight=weight+.55*v[19+k] end
   end
   if not adjusted or i<84 or weight<=.09 then assert(distance<1e-6) end
   if distance>1e-6 then
    assert(distance<=.010001 and math.abs(dx*ax+dy*ay)<1e-6)
    local radial=math.sqrt(((x-hx)*ay)^2+((y-hy)*ax)^2+(z-hz)^2)
    local retract=math.sqrt(((q[1]-hx)*ay)^2+((q[2]-hy)*ax)^2+(q[3]-hz)^2)
    assert(math.abs(radial-retract-distance)<1e-6 and distance<=radial*.105+1e-6)
    changed=changed+1
    peak=math.max(distance,peak)
   end
   assert(math.abs(a.mesh.normals[i][3]-1-v[7])<1e-6)
   assert(math.abs(a.mesh.tangents[i][4]+1-v[11])<1e-6)
   assert(math.abs(a.mesh.colors[i][2]-.25-v[13])<1e-6)
   for j=0,3 do
    assert((w['boneIndex'..j] or w['m_BoneIndex'..j])==v[16+j])
    assert((w['weight'..j] or w['m_Weight'..j])==v[20+j])
   end
   assert(a.mesh.uv[i][2]==data.uv[2])
  end
  if adjusted then
   assert(changed>200 and peak>.008 and a.waistNote and msg:find('角色页内收'))
  elseif page then
   assert(changed==0 and a.waistNote)
  else assert(changed==0 and a.waistNote==nil) end
  assert(P.visible(g,S,true) and a.go.active and P.visible(g,S,false) and not a.go.active)
  assert(P.visible(g,S,true) and not P.apply(ctx,S,checkpoint))
  scene=true
  assert(not P.visible(g,S,true))
  if mode=='pending' or mode=='retry' then
   local done,why,status=P.clear(ctx,S)
   assert(not done and status=='pending' and why and S.patchmesh)
   if mode=='pending' then
    assert(not P.clear(ctx,S) and not a.go.active)
    for _,v in ipairs(allocated) do v.live=false end
   end
  end
 else
  assert(not done and msg,mode)
  if mode=='mesh_error' then assert(#allocated==1)
  elseif mode=='bind_error' or mode=='component_error' or mode=='foreign' then assert(#allocated==2)
  else assert(#allocated==0) end
 end
 assert(P.clear(ctx,S) and P.clear(ctx,S) and S.patchmesh==nil)
 for _,v in ipairs(allocated) do assert(removed[v] and not v.live) end
 assert(writes==0)
 return frames
end
return run
"""


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    topology()
    lua = LuaRuntime(encoding=None, register_eval=False, register_builtins=False)
    lua.globals().modules = lua.table()
    hashes = {}
    for mod in ("patchmesh_data", "gpu_read", "patchmesh", "offset"):
        raw = (MOD / f"{mod}.lua").read_bytes()
        hashes[mod] = hashlib.sha256(raw).hexdigest()
        lua.globals().modules[mod.encode()] = lua.execute(raw)
    lua.globals().encode = base64.b64encode
    lua.globals().decode = base64.b64decode
    run = lua.execute(SUITE.encode())
    cases = ("gpu cpu clock pending retry cancel swap change wrong layout outside "
             "source nogpu gpu_error byte_order bad_allocator mesh_error component_error bind_error "
             "foreign fields badfields ignored_field page_left page_right page_front page_rotated "
             "page_unknown page_invalid page_high formation hot_cache hot_stop hot_cancel "
             "hot_pause hot_hide hot_world hot_session hot_recover hot_component hot_activation "
             "hot_rebind hot_pending hot_page")
    results = {}
    for mode in cases.split():
        try:
            n = run(mode.encode())
        except Exception as exc:
            raise RuntimeError(f"failed: {mode}") from exc
        print(f"{mode}: OK ({n} checkpoints)")
        results[mode] = n
    report = {"scope": "Synthetic Lua 5.4 bridge only. No Unity timing or in-game verification.",
              "status": "passed", "source_sha256": hashes, "invalid_inputs_rejected": 8,
              "topology": {"vertices": 1225, "triangles": 2364, "boundary_edges": 84,
                           "fixed_boundary_vertices": 84, "skin_uv_verified": True,
                           "same_direction_pairs_preserved": 14},
              "cases": len(results), "simulated_checkpoints": results}
    out = ROOT / "build/tests/lab_mesh.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(len(cases.split()), "runtime cases passed, synthetic only")


if __name__ == "__main__":
    main()
