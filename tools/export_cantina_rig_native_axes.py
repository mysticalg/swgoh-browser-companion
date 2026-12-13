"""Exact-target native Human axes export; installation/cache are read-only.

Only writes assets/cantina/rig-native-axes and work/cantina-rig-native-axes.
No native DLL is loaded: the optional oracle emulates fingerprinted arithmetic
on serialized Avatar/curve data in isolated memory, with no game/OS callbacks.
"""
from __future__ import annotations
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import subprocess
import struct
import sys

for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','UV_THREADPOOL_SIZE'):
    os.environ[key] = '1'
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT/'work/cantina-rig-native-axes'
OUT = ROOT/'assets/cantina/rig-native-axes'
MODELS = {
    'han': ('HANSOLO','assets/cantina/owned-poses-v2/han.glb','85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e'),
    'vader': ('VADER','assets/cantina/avatars/vader.glb','8a75cc76d67cd88d39c41977eb62ca976f58c4542740493e6acb643117f8ae8b'),
    'jediconsular': ('JEDIKNIGHTCONSULAR','assets/cantina/avatars/jediconsular.glb','cc847ab1f861a8313f3525dd08d97e2e90ee5a6bf0029bd4c154688f0540d2f6'),
    'luke_ep4': ('LUKESKYWALKER','assets/cantina/owned-poses-v2/luke_ep4.glb','933caef9d5674a698ed29003d049de78ab90283c2fa17f144ee6b9f6c80c1d59'),
}
AVATARS = {
    'han':'48a5373c2d67890bb7961bacde2a362bb0849574c75cd35a472186c2977a6bbd',
    'vader':'ec530b19a0e115dea90da7b104eff5e8830297de96152e98fb97bcb22d468ef5',
    'jediconsular':'6fb4494649a3b81f57866eb85e7885b0889258bb39a4f614c9d775145fbc55da',
    'luke_ep4':'b21057b20b6bbe3f5a30bb2137cb2e54ae2f5e09d4eda5c3af2132b527c69ff0',
}
COMMON = ('hmn_barpatron_walk','hmn_cantina_standingfidget_lookleft','hmn_cantina_standingfidget_shoulder')
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def tree_digest(tree): return hashlib.sha256(json.dumps(tree,sort_keys=True).encode()).hexdigest()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n',encoding='utf8')

def validate_inputs(inputs):
    if inputs.get('version')!=1 or set(inputs.get('rigs',{}))!=set(MODELS):raise ValueError('Exact bounded target set required')
    for key,row in inputs['rigs'].items():
        definition,model,expected=MODELS[key]
        if (row.get('definition'),row.get('model'),row.get('modelSha256'))!=(definition,model,expected) or digest(ROOT/model)!=expected:raise ValueError('Exact target model identity mismatch')
        if row.get('avatarSha256')!=AVATARS[key] or tree_digest(row['avatar'])!=AVATARS[key]:raise ValueError('Exact target native Avatar mismatch')
        if set(row.get('clips',{}))!={'idle','walk','lookleft','shoulder'}:raise ValueError('Missing bounded native clip')
        for kind,clip in row['clips'].items():
            if tree_digest(clip['clip'])!=clip.get('treeSha256'):raise ValueError('Original native clip tree mismatch')

def collect(models):
    # Imported tool functions have no export-at-import behavior.
    from extract_cantina_assets import DEFAULT_CACHE,load_bundle
    from export_native_idles import select_clip
    env,source,main_file=load_bundle(DEFAULT_CACHE,'env_home_screen_cantina_01_pre')
    common={}
    for obj in env.objects:
        if obj.type.name=='AnimationClip' and obj.read().m_Name in COMMON:
            name=obj.read().m_Name
            tree=obj.read_typetree()
            if name in common and common[name]['treeSha256']!=tree_digest(tree):raise ValueError('Ambiguous native clip revision')
            common[name]=dict(clip=tree,pathId=str(obj.path_id),assetsFile=obj.assets_file.name,treeSha256=tree_digest(tree))
    if set(common)!=set(COMMON):raise ValueError('Missing original Cantina clip')
    room=dict(bundle='env_home_screen_cantina_01_pre',sha256=digest(source))
    del env;gc.collect()
    result=dict(version=1,room=room,rigs={})
    for key in models:
        definition,model,expected=MODELS[key]
        if digest(ROOT/model)!=expected:raise ValueError('Existing exact served model drift: '+key)
        env,source,main_file=load_bundle(DEFAULT_CACHE,'char_'+key+'_pre')
        choices=[o for o in env.objects if o.type.name=='Animator' and o.assets_file.name==main_file and o.read().m_Avatar.m_PathID and o.read().m_GameObject.read().m_Name=='unit.char_'+key+'_pre']
        if len(choices)!=1:raise ValueError('Expected exact native Animator: '+key)
        actor=choices[0].read();avatar=actor.m_Avatar.read_typetree();idle=select_clip(actor);idle_tree=idle.read_typetree()
        human=avatar['m_Avatar']['m_Human']['data']
        if human['m_HasLeftHand'] or human['m_HasRightHand']:raise ValueError('Finger Human layout not admitted')
        clips={'idle':dict(clip=idle_tree,pathId=str(idle.m_PathID),treeSha256=tree_digest(idle_tree))}
        clips.update({kind:common[name] for kind,name in [('walk',COMMON[0]),('lookleft',COMMON[1]),('shoulder',COMMON[2])]})
        result['rigs'][key]=dict(definition=definition,model=model,modelSha256=expected,bundle='char_'+key+'_pre',bundleSha256=digest(source),animator='unit.char_'+key+'_pre',avatarPathId=str(actor.m_Avatar.m_PathID),avatarSha256=tree_digest(avatar),avatar=avatar,clips=clips)
        # Preserve exactly the source target metadata and clip trees, separately
        # from derived playback. No source-Avatar rest-rotation transfer exists.
        write(OUT/'source'/key/'avatar.json',avatar)
        for kind,row in clips.items():write(OUT/'source'/key/(kind+'-clip.json'),row['clip'])
        print('collected',key,flush=True)
        del env,actor,choices;gc.collect()
    write(WORK/'inputs.json',result)
    return result

# Shared native Human arithmetic adapter from the supplied grounded package.
# Layout/source-equivalent on the admitted no-finger exact Human Avatars only.
# No Mandalorian Animator/IK prepass, contact weights or assets are copied.
ENGINE=Path(r'C:\Program Files\EA Games\SWGoH\UnityPlayer.dll')
ENGINE_HASH='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'
class NativeMathOracle:
    """Offline x64 arithmetic oracle; never invokes Windows/native DLL code."""
    def __init__(self):
        sys.path.insert(0,str(WORK/'python'))
        import pefile
        import unicorn as uc
        from unicorn import x86_const as reg
        data=ENGINE.read_bytes()
        if hashlib.sha256(data).hexdigest()!=ENGINE_HASH:
            raise ValueError('Native engine fingerprint differs; source audit required')
        pe=pefile.PE(data=data,fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
        names={0xbcb700:'native anatomical mass points',0xbcbdd0:'native body basis',0xbd6450:'human pose to local skeleton',0xbd6f10:'native human IK',0xbd8790:'native twist distribution',0xbcc280:'native IK goal extraction'}
        self.methods=[]
        for entry in pe.DIRECTORY_ENTRY_EXCEPTION:
            start,end=entry.struct.BeginAddress,entry.struct.EndAddress
            if start in names:self.methods.append(dict(name=names[start],entryRva=hex(start),unwindFragmentEndRva=hex(end),entryFragmentSha256=hashlib.sha256(data[pe.get_offset_from_rva(start):pe.get_offset_from_rva(end)]).hexdigest()))
        self.base=pe.OPTIONAL_HEADER.ImageBase
        self.uc=uc.Uc(uc.UC_ARCH_X86,uc.UC_MODE_64);self.reg=reg
        self.uc.mem_map(self.base,(pe.OPTIONAL_HEADER.SizeOfImage+4095)&~4095,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        self.uc.mem_write(self.base,pe.get_memory_mapped_image())
        self.ram=0x10000000;self.uc.mem_map(self.ram,0x400000)
        self.next=self.ram+0x1000;self.stack=self.ram+0x3f0008;self.stop=self.ram+0x3ff000
        self.last=[]
        def instruction(emu,address,size,_):
            self.last.append(address-self.base);self.last=self.last[-10:]
            rva=address-self.base
            if not(any(low<=rva<high for low,high in [(0x300000,0x400000),(0xbc0000,0xbe0000),(0xb7f000,0xb81000),(0x1c2934c,0x1c29600)])):
                raise RuntimeError('Oracle left whitelisted animation/math ranges: '+hex(address-self.base))
        self.uc.hook_add(uc.UC_HOOK_BLOCK,instruction)
    def allocate(self,size):
        address=(self.next+15)&~15;self.next=address+size
        if self.next>=self.ram+0x300000:raise MemoryError('Bounded oracle input heap')
        return address
    def bytes(self,address,data):self.uc.mem_write(address,bytes(data))
    def ints(self,address,values):self.bytes(address,struct.pack('<'+'i'*len(values),*values))
    def floats(self,address,values):self.bytes(address,struct.pack('<'+'f'*len(values),*values))
    def relative(self,field,target):self.bytes(field,struct.pack('<q',target-field))
    def vector(self,field,values,stride,pack):
        self.ints(field,[len(values)]);target=self.allocate(len(values)*stride);self.relative(field+8,target)
        for i,v in enumerate(values):pack(target+i*stride,v)
        return target
    def transform(self,address,p):
        for k,offset,default in [('t',0,0),('q',16,0),('s',32,1)]:
            value=p.get(k,{});self.floats(address+offset,[value.get(c,1 if k=='q' and c=='w' else default) for c in 'xyzw'])
    def pose(self,transforms):
        p=self.allocate(16);self.vector(p,transforms,48,self.transform);return p
    def human(self,h):
        address=self.allocate(0x140);self.transform(address,h['m_RootX'])
        skeleton=h['m_Skeleton']['data'];sp=self.allocate(48);self.relative(address+48,sp)
        self.vector(sp,skeleton['m_Node'],8,lambda p,n:self.ints(p,[n['m_ParentId'],n['m_AxesId']]))
        ids=self.allocate(4*len(skeleton['m_ID']));self.relative(sp+16,ids)
        for i,n in enumerate(skeleton['m_ID']):self.bytes(ids+4*i,struct.pack('<I',n))
        def axes(p,a):
            for key,off in [('m_PreQ',0),('m_PostQ',16),('m_Sgn',32)]:self.floats(p+off,[a[key].get(c,0) for c in 'xyzw'])
            self.floats(p+48,[a['m_Limit']['m_Min'].get(c,0) for c in 'xyzw'])
            self.floats(p+64,[a['m_Limit']['m_Max'].get(c,0) for c in 'xyzw'])
            self.floats(p+80,[a['m_Length']]);self.ints(p+84,[a['m_Type']])
        self.vector(sp+24,skeleton['m_AxesArray'],96,axes)
        self.skeleton=sp
        self.relative(address+56,self.pose(h['m_SkeletonPose']['data']['m_X']))
        self.ints(address+80,h['m_HumanBoneIndex']);self.floats(address+180,h['m_HumanBoneMass'])
        self.floats(address+280,[h[k] for k in ['m_Scale','m_ArmTwist','m_ForeArmTwist','m_UpperLegTwist','m_LegTwist','m_ArmStretch','m_LegStretch','m_FeetSpacing']])
        if h['m_HasLeftHand'] or h['m_HasRightHand']:raise ValueError('This bounded oracle does not pack finger rigs')
        self.bytes(address+312,bytes([0,0,int(h['m_HasTDoF'])]));return address
    def call(self,rva,*args):
        self.last=[]
        for register in [self.reg.UC_X86_REG_RAX,self.reg.UC_X86_REG_RBX,self.reg.UC_X86_REG_RBP,self.reg.UC_X86_REG_RSI,self.reg.UC_X86_REG_RDI,self.reg.UC_X86_REG_R12,self.reg.UC_X86_REG_R13,self.reg.UC_X86_REG_R14,self.reg.UC_X86_REG_R15]:self.uc.reg_write(register,0)
        for i in range(16):self.uc.reg_write(getattr(self.reg,'UC_X86_REG_XMM'+str(i)),0)
        self.uc.reg_write(self.reg.UC_X86_REG_MXCSR,0x1f80)
        self.uc.reg_write(self.reg.UC_X86_REG_RSP,self.stack)
        self.bytes(self.stack,struct.pack('<Q',self.stop));self.bytes(self.stack+8,bytes(0x80))
        for i,arg in enumerate(args):
            if i<4:self.uc.reg_write([self.reg.UC_X86_REG_RCX,self.reg.UC_X86_REG_RDX,self.reg.UC_X86_REG_R8,self.reg.UC_X86_REG_R9][i],arg)
            else:self.bytes(self.stack+40+(i-4)*8,struct.pack('<Q',arg))
        try:self.uc.emu_start(self.base+rva,self.stop,count=2000000)
        except Exception as error:raise RuntimeError(str(error)+'; math RVAs '+str([hex(v) for v in self.last])+'; regs '+str({k:hex(self.uc.reg_read(getattr(self.reg,'UC_X86_REG_'+k))) for k in ['RCX','RDX','R8','R9','R15','RBP','RSP']})) from error
        if self.uc.reg_read(self.reg.UC_X86_REG_RIP)!=self.stop:raise RuntimeError('Oracle instruction limit')
    def read_pose(self,pose):
        n=struct.unpack('<i',self.uc.mem_read(pose,4))[0];rel=struct.unpack('<q',self.uc.mem_read(pose+8,8))[0]
        rows=[]
        for i in range(n):
            values=struct.unpack('<12f',self.uc.mem_read(pose+8+rel+i*48,48));rows.append(dict(t=dict(zip('xyz',values[:3])),q=dict(zip('xyzw',values[4:8])),s=dict(zip('xyz',values[8:11]))))
        return rows


def native_pose(inputs):
    sys.path.insert(0,str(WORK/'python'))
    decoded=json.loads((WORK/'decoded.json').read_text())
    all_results={}
    for key,row in inputs['rigs'].items():
        h=row['avatar']['m_Avatar']['m_Human']['data']
        if not supported_human(h):
            all_results[key]=dict(clips={},generic=True,reason='Exact target Avatar is Generic: no target Human muscle axes; only original direct-bone native idle is supported')
            continue
        oracle=NativeMathOracle();human=oracle.human(h)
        source_pose=oracle.allocate(0x600);output=oracle.allocate(0x600)
        world=oracle.pose(h['m_SkeletonPose']['data']['m_X']);local=oracle.pose(h['m_SkeletonPose']['data']['m_X']);scratch=oracle.pose(h['m_SkeletonPose']['data']['m_X']);parent=oracle.allocate(48)
        oracle.transform(parent,dict(t=dict(x=0,y=0,z=0),q=dict(x=0,y=0,z=0,w=1),s=dict(x=1,y=1,z=1)))
        clips={}
        for kind,clip in decoded['rigs'][key]['clips'].items():
            frames=[]
            for frame in clip['samples']:
                oracle.call(0xbca5c0,source_pose);oracle.call(0xbca5c0,output)
                oracle.transform(source_pose,frame['body']);oracle.floats(source_pose+0x2f0,frame['muscles'][:55])
                # No guessed foot weights/IK scheduling. This task corrects the
                # target axes and original body/reference math, not Animator IK.
                oracle.call(0xbd6450,human,source_pose,0,parent,output,local,world,1)
                oracle.call(0xbdceb0,oracle.skeleton,local,world)
                oracle.call(0xbdcb00,local,scratch);oracle.call(0xbd8790,human,local,scratch)
                oracle.call(0xbdceb0,oracle.skeleton,local,world)
                frames.append(dict(time=frame['time'],local=oracle.read_pose(local)))
            clips[kind]=dict(name=clip['name'],duration=clip['duration'],samples=frames)
            print('native target axes/body',key,kind,len(frames),flush=True)
        all_results[key]=dict(clips=clips,engineSha256=ENGINE_HASH,methods=oracle.methods)
    write(WORK/'native-poses.json',all_results)

def supported_human(h):
    nodes=h.get('m_Skeleton',{}).get('data',{}).get('m_Node',[])
    axes=h.get('m_Skeleton',{}).get('data',{}).get('m_AxesArray',[])
    ids=h.get('m_HumanBoneIndex',[])
    return bool(nodes and axes and len(ids)==25 and ids[0]>=0 and all(i<0 or i<len(nodes) for i in ids))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--reuse-inputs',action='store_true');args=p.parse_args()
    os.chdir(ROOT);WORK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    inputs=json.loads((WORK/'inputs.json').read_text()) if args.reuse_inputs else collect(MODELS)
    validate_inputs(inputs)
    subprocess.run(['node','tools/convert_cantina_rig_native_axes.mjs','--decode'],check=True,timeout=90)
    native_pose(inputs)
    subprocess.run(['node','tools/convert_cantina_rig_native_axes.mjs','--package'],check=True,timeout=180)

if __name__=='__main__':main()
