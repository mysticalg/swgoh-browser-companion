"""Pinned original-engine arithmetic classes, copied without foreign entrypoints.
See SOURCE_HELPERS for immutable source provenance. No foreign checkout writes.
"""
import hashlib,json,os,struct,sys
from pathlib import Path
ENGINE=Path('C:/Program Files/EA Games/SWGoH/UnityPlayer.dll')
ENGINE_HASH='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'
SOURCE_HELPERS=[{'commit': '4958ec83079fcf0995979e5b15b799c4ec595301', 'path': 'tools/export_cantina_mandalorian_grounded.py', 'sha256': '75c7667bc40dba992c090bc668af8d09102a812eca34c669ad737743fb5527c1'}, {'commit': '4958ec83079fcf0995979e5b15b799c4ec595301', 'path': 'tools/export_cantina_mandalorian_locomotion.py', 'sha256': '525d957601737734bf355322b5441c6593ed009728a8fb1c8d4c7e89dd935d7a'}]

class NativeMathOracle:
    """Offline x64 arithmetic oracle; never invokes Windows/native DLL code."""
    def __init__(self):
        # Dependencies are supplied by this isolated uv invocation.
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

class AnimatorCPU(NativeMathOracle):
    def __init__(self):
        super().__init__()
        import unicorn as uc
        # Replace this VM's old audit hook, not another process or old file.
        for handle in list(self.uc._callbacks):self.uc.hook_del(handle)
        self.blocks=set();self.goal_audits=[]
        allowed=[(0xbc0000,0xbe0000),(0xb7f000,0xb81000),(0x1c2934c,0x1c29600),
                 (0x360680,0x360b00),(0xbb1d10,0xbb26d5),(0xbb33c0,0xbb3981),(0xbb9130,0xbb92f7),(0xb5f810,0xb5f833)]
        def audit(vm,address,size,_):
            rva=address-self.base;self.last.append(rva);self.last=self.last[-12:];self.blocks.add(rva)
            if not any(a<=rva<b for a,b in allowed):raise RuntimeError('Unapproved Animator/math RVA '+hex(rva))
        self.uc.hook_add(uc.UC_HOOK_BLOCK,audit)
        def solver(vm,address,size,_):
            pose=vm.reg_read(self.reg.UC_X86_REG_RDX)
            self.goal_audits.append([dict(t=list(struct.unpack('<3f',vm.mem_read(pose+0x50+i*0x60,12))),q=list(struct.unpack('<4f',vm.mem_read(pose+0x60+i*0x60,16))),weights=list(struct.unpack('<2f',vm.mem_read(pose+0x80+i*0x60,8))),hint=list(struct.unpack('<3f',vm.mem_read(pose+0x90+i*0x60,12))),hintWeight=struct.unpack('<f',vm.mem_read(pose+0xa0+i*0x60,4))[0]) for i in range(4)])
        self.uc.hook_add(uc.UC_HOOK_CODE,solver,begin=self.base+0xbd6f10,end=self.base+0xbd6f10)
    def pointer(self,field,value):self.bytes(field,struct.pack('<Q',value))
    def context(self,a):
        self.avatar_data=a;h=a['m_Human']['data']
        self.h=h;self.human_pointer=self.human(h)
        self.avatar=self.allocate(0x100);self.relative(self.avatar+0x28,self.human_pointer)
        skeleton=a['m_AvatarSkeleton']['data'];sp=self.allocate(40)
        self.vector(sp,skeleton['m_Node'],8,lambda p,n:self.ints(p,[n['m_ParentId'],n['m_AxesId']]))
        ids=self.allocate(len(skeleton['m_ID'])*4);self.relative(sp+16,ids)
        for i,v in enumerate(skeleton['m_ID']):self.bytes(ids+i*4,struct.pack('<I',v))
        self.relative(self.avatar,sp)
        self.relative(self.avatar+8,self.pose(a['m_AvatarSkeletonPose']['data']['m_X']))
        self.relative(self.avatar+16,self.pose(a['m_DefaultPose']['data']['m_X']))
        self.vector(self.avatar+24,a['m_SkeletonNameIDArray'],4,lambda p,n:self.bytes(p,struct.pack('<I',n)))
        self.ints(self.avatar+0x30,[len(a['m_HumanSkeletonIndexArray'])]);mp=self.allocate(len(a['m_HumanSkeletonIndexArray'])*4);self.ints(mp,a['m_HumanSkeletonIndexArray']);self.relative(self.avatar+0x38,mp)
        self.settings=self.allocate(0x30);self.call(0xb5f810,self.settings)
        self.raw=self.allocate(0x600);self.blended=self.allocate(0x600);self.converted=self.allocate(0x600)
        self.pose_buffers=self.allocate(0x60)
        self.avatar_pose=self.pose(a['m_AvatarSkeletonPose']['data']['m_X']);self.pointer(self.pose_buffers+0x10,self.avatar_pose)
        for off,ptr in [(0x28,self.raw),(0x30,self.blended),(0x38,self.converted)]:self.pointer(self.pose_buffers+off,ptr)
        self.local=self.pose(h['m_SkeletonPose']['data']['m_X']);self.world=self.pose(h['m_SkeletonPose']['data']['m_X']);self.scratch=self.pose(h['m_SkeletonPose']['data']['m_X'])
        self.skeleton_buffers=self.allocate(0x50)
        for off,ptr in [(0,self.local),(8,self.world),(16,self.scratch)]:self.pointer(self.skeleton_buffers+off,ptr)
        self.parent=self.allocate(0xb0);self.identity=dict(t=dict(x=0,y=0,z=0),q=dict(x=0,y=0,z=0,w=1),s=dict(x=1,y=1,z=1))
        self.transform(self.parent,self.identity);self.transform(self.skeleton_buffers+32,self.identity)
        self.default_settings=self.uc.mem_read(self.settings,0x20).hex()
    def frame(self,sample,feet_ik=True,dt=1/120):
        # Original constructor defaults: stabilize/plant option byte 0x10=0,
        # clamp byte 0x15=1. State m_IKOnFeet supplies byte 0x13. Positive dt is
        # a caller timestep, not a fitted animation/contact parameter.
        self.floats(self.settings,[dt]);self.bytes(self.settings+0x13,bytes([int(feet_ik)]))
        for ptr in [self.raw,self.blended,self.converted]:
            self.call(0xbca5c0,ptr);self.transform(ptr,sample['body']);self.floats(ptr+0x2f0,sample['muscles'][:55])
            # Clip Goal curves are body-relative. The Animator buffer consumed
            # by BB33C0 is character-root-relative (before native human scaling).
            # This is the inverse of native BD53A0's goal serialization after
            # BCC280, not a floor or contact adjustment.
            def mul(a,b):
                x,y,z,w=a;X,Y,Z,W=b
                return [w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z]
            q=[sample['body']['q'][k] for k in 'xyzw'];length=sum(v*v for v in q)**.5;q=[v/length for v in q]
            for i,goal in enumerate(sample['goals']):
                if sample.get('goalsRootSpace'):
                    self.transform(ptr+0x50+i*0x60,goal);continue
                t=mul(mul(q,[*[goal['t'][k] for k in 'xyz'],0]),[-q[0],-q[1],-q[2],q[3]])[:3]
                t=[t[j]+sample['body']['t'][k] for j,k in enumerate('xyz')]
                gq=mul(q,[goal['q'][k] for k in 'xyzw'])
                self.transform(ptr+0x50+i*0x60,dict(t=dict(zip('xyz',t)),q=dict(zip('xyzw',gq)),s=dict(x=1,y=1,z=1)))
        audit_start=len(self.goal_audits)
        self.call(0xbb33c0,self.avatar,self.settings,self.pose_buffers,self.parent,self.skeleton_buffers,1)
        prepared=self.uc.mem_read(self.converted,0x1d0).hex()
        self.call(0xbb35a0,self.avatar,0,self.pose_buffers,self.parent,self.skeleton_buffers,1)
        # Execute the original full Avatar remap, not name-only humanoid binds.
        self.call(0xbb38f0,self.avatar,0,self.pose_buffers,self.parent,self.skeleton_buffers)
        return dict(time=sample['time'],avatar=self.read_pose(self.avatar_pose),prepared=prepared,goals=self.goal_audits[-1] if len(self.goal_audits)>audit_start else None)
