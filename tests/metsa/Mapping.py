"""Synthetic Lua 5.4 retarget checks. Uses no client, model files or game configuration."""
from pathlib import Path
from _paths import MOD, report_path
import math, json, hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
from lupa.lua54 import LuaRuntime

files={key:(MOD / (key+'.lua')).read_bytes() for key in ('mapping','offset')}
vm=LuaRuntime(register_eval=False, register_builtins=False, max_memory=24*1024*1024)
module=vm.execute("""
local src=...
local env={math=math,type=type,select=select,error=error,tonumber=tonumber,
           table=table,ipairs=ipairs,pcall=pcall}
local function loadmod(name)return assert(load(src[name],'@'..name,'t',env))()end
local offset=loadmod('offset')
env.require=function(name)assert(name=='offset');return offset end
return loadmod('mapping')
""",vm.table_from({k:v.decode('utf8') for k,v in files.items()}))
eq=vm.eval('rawequal')
cases=[]
def check(name,predicate):
    assert predicate,name
    cases.append(name)

def node(name,depth=0,parent=None,bind=None,used=True):
    return vm.table(name=name,depth=depth,parent=parent,bind=bind,used=used,t=vm.table(name=name))

def rig(rows):
    a=vm.table()
    for i,x in enumerate(rows,1):
        a[i]=node(x) if isinstance(x,str) else x
        a[i].id=i
    return vm.table(nodes=a)

def plan(src,dst):
    return module.plan(rig(src),rig(dst))

def keys(result):
    return [result['pairs'][i].dst.name for i in range(1,len(result['pairs'])+1)]

def positions(result):
    return [result['pairs'][i].dst.name for i in range(1,len(result['pairs'])+1) if result['pairs'][i].drivePosition]

def mat(array):
    return vm.table_from(np.asarray(array,dtype=float).reshape(-1).tolist())

def comp(a,b):
    return plan([node('Spine',bind=a)],[node('Spine',bind=b)])

def Q(value):
    return np.array([value[i] for i in range(1,5)])

def rot(q):
    x,y,z,w=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

check("empty rigs",keys(plan([],[]))==[])
for n in ("Bip001 Pelvis","mixamorig:Hips","J_Bip_C_Hips","C_Hip_Jnt","骨盆"):
    r=plan([n],[n])
    check('central '+n,positions(r)==[n])
for n in ("Bip001 L Thigh","RightHip","Hip_R","UpperLeg_L","J_Bip_R_LowerArm","LegL",
          "CalfR","LeftHandThumb1","Bip001 Spine2","Bip01 L Finger01","Bip01 R Toe0","L Shoulder","LeftArm","右手腕","J_Bip_L_UpperArm","LowerArmL","LeftFoot","左小腿","左膝","Bip001 Neck"):
    r=plan([n],[n])
    check('rotational only '+n,keys(r)==[n] and not positions(r))
names=['Hip','Hips','Pelvis','Thigh_L']
check('prefer one central pelvis',positions(plan(names,names))==['Pelvis'])
check('no cross-side matching',keys(plan(['LeftThigh','L_UpperArm'],['RightThigh','R_UpperArm']))==[])
check('case sensitive names',keys(plan(['LeftArm'],['leftarm']))==[])
check('no approximate aliases',keys(plan(['Pelvis'],['Hip']))==[])
check('missing original skin reference',plan([node('Hip',used=False)],['Hip']).both==0)
check('missing target skin reference',plan(['Hip'],[node('Hip',used=False)]).both==0)
for a,b in [(['Spine','Spine'],['Spine']),(['Hip'],['Hip',node('Hip',used=False)]),(['Neck','Neck'],['Neck','Neck'])]:
    r=plan(a,b)
    check('ambiguous '+b[0]+' ignored',r.unique==r.both==len(keys(r))==0)
for name in ['Skirt_Thigh','Necklace','SleeveL','Hair','Tail','Head_Prop','Ribbon','Weapon_L','Coat_Arm','Breast','Unknown','Bip001 NeckNub','IK_LHand','SpringBone','左耳饰','长发','Armature']:
    r=plan([name],[name])
    check('decorative or unsupported '+name,r.unique==1 and r.both==1 and keys(r)==[])
check('hair parent blocks false hand match',keys(plan(['Hand'],[node('Hand',1,node('Hair01'))]))==[])
check('source prop blocks false arm match',keys(plan([node('Arm',1,node('Weapon'))],['Arm']))==[])
root=node('Bip001 Pelvis')
spine=node('Bip001 Spine1',1,root)
head=node('Bip001 Head',2,spine)
r=plan([head.name,spine.name,root.name],[head,root,spine])
check('target order by depth',keys(r)==[root.name,spine.name,head.name])
check('opaque reference preserved',eq(r['pairs'][1].dst,root) and eq(r['pairs'][2].dst.t,spine.t))
check('no mutation of node labels',head.name=='Bip001 Head' and eq(head.parent,spine))
names=['Finger'+str(i) for i in range(105)]+['Bip01 Pelvis','LeftHand','RightHand','Spine','LeftFoot','RightFoot']
r=plan(names,list(reversed(names)))
check('limit',r.both==111 and len(keys(r))==90)
check('core/limbs retained',set(names[-6:])<=set(keys(r)))
check('order invariant to traversal',keys(r)==keys(plan(names,names)))
I=np.eye(4)
z=I.copy();z[:2,:2]=[[0,-1],[1,0]]
mirror=I.copy();mirror[1,1]=-1
shear=I.copy();shear[0,1]=.9
scaled=I.copy();scaled[0,0]=1.01
translated=I.copy();translated[:3,3]=[1,2,-3]
for label,a,b in [('same',z,z),('missing src',None,z),('missing dst',I,None),('mirror',mirror,z),
                   ('scale',scaled,z),('shear',shear,z),('singular',np.zeros((4,4)),I),('translation',translated,I),
                   ('bad length',[1,2,3],I)]:
    result=comp(mat(a) if a is not None else None,mat(b) if b is not None else None)
    row=result['pairs'][1]
    check('identity '+label,row.identity and result.corrected==0 and np.array_equal(Q(row.correction),[0,0,0,1]))
for label,a,b,sign in [('src quarter turn',z,I,1),('dst quarter turn',I,z,-1)]:
    result=comp(mat(a),mat(b))
    row=result['pairs'][1]
    check(label,result.corrected==1 and not row.identity and np.allclose(Q(row.correction),[0,0,sign*math.sqrt(.5),math.sqrt(.5)]))
rng=np.random.default_rng(8149)
maximum=0
for i in range(64):
    a=I.copy()
    b=I.copy()
    a[:3,:3]=rot(rng.normal(size=4))
    b[:3,:3]=rot(rng.normal(size=4))
    a[:3,3]=rng.uniform(-1,1,3)
    b[:3,3]=rng.uniform(-1,1,3)
    curr=rot(rng.normal(size=4))
    row=comp(mat(a),mat(b))['pairs'][1]
    q=Q(row.correction)
    expected=curr@(a@np.linalg.inv(b))[:3,:3]
    error=np.max(np.abs(curr@rot(q)-expected))
    maximum=max(float(error),maximum)
    check('noncommuting world rotation '+str(i),abs(np.linalg.norm(q)-1)<1e-10 and error<1e-10)
report={'scope':'Offline Lua 5.4, fictional bones and NumPy transforms. No actual skeleton, skin weights or gameplay.',
        'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},'passed':len(cases),
        'max_random_rotation_error':maximum,'cases':cases}
report_path('Mapping.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
print('PASS',len(cases),'synthetic checks, max rotation error',maximum,'SHA256',report['sha256']['mapping'])
