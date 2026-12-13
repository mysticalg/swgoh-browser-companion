"""Read-only native pipeline math lookup; outputs only this milestone's paths."""
from pathlib import Path
import sys,struct,hashlib,json,math
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-pose-remaining15';OUT=ROOT/'assets/roster-room-pose-remaining15'
sys.path.insert(0,str(ROOT/'work/cantina-mandalorian-grounded/python'))
import pefile,capstone
DLL=Path(r'C:\Program Files\EA Games\SWGoH\UnityPlayer.dll');ENGINE_SHA='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'
def image():
    data=DLL.read_bytes()
    if hashlib.sha256(data).hexdigest()!=ENGINE_SHA:raise ValueError('Installed engine fingerprint differs')
    pe=pefile.PE(data=data,fast_load=True);return data,pe
def registered(data,pe):
    base=pe.OPTIONAL_HEADER.ImageBase;names=0x1d2c470;functions=0x1d24840;count=3973;rows=[]
    for i in range(count):
        ptr=struct.unpack_from('<Q',data,pe.get_offset_from_rva(names)+i*8)[0]-base;at=pe.get_offset_from_rva(ptr);name=data[at:data.index(b'\0',at)].decode();fn=struct.unpack_from('<Q',data,pe.get_offset_from_rva(functions)+i*8)[0]-base;rows.append(dict(name=name,rva=fn,index=i))
    return rows
def disasm(data,pe,rva,size):
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);off=pe.get_offset_from_rva(rva);return [f'{i.address:#x} {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(data[off:off+size],rva)]
def callers(data,pe,target):
    rows=[]
    for sec in pe.sections:
        if not sec.Characteristics&0x20000000:continue
        raw=sec.get_data();at=0
        while True:
            at=raw.find(b'\xe8',at)
            if at<0 or at+5>len(raw):break
            rva=sec.VirtualAddress+at
            if rva+5+struct.unpack_from('<i',raw,at+1)[0]==target:rows.append(rva)
            at+=1
    return rows
def inspect():
    data,pe=image();rows=registered(data,pe);selected=[r for r in rows if any(s in r['name'] for s in ['Matrix4x4::TRS','Transform::set_localRotation','TransformStreamHandle::SetLocalRotation','Transform::SetLocalPositionAndRotation','TransformAccess::SetLocalRotation','AnimationStream::'])];result=[]
    for r in selected:result.append({**r,'assembly':disasm(data,pe,r['rva'],160)})
    targets={hex(r):disasm(data,pe,r-50,100) for r in callers(data,pe,0x58bec0)}
    WORK.mkdir(parents=True,exist_ok=True);(WORK/'native-index.json').write_text(json.dumps(dict(icalls=result,eulerCallers=targets),indent=2)+'\n',encoding='utf8');print(json.dumps([(r['name'],hex(r['rva'])) for r in selected],indent=2));print('Euler direct callers',[hex(v) for v in callers(data,pe,0x58bec0)])
def f(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def bits(values):return struct.pack('<'+'f'*len(values),*values).hex()
def shuffle(v,mask):return [v[(mask>>(i*2))&3] for i in range(4)]
def add(a,b):return [f(x+y) for x,y in zip(a,b)]
def mul(a,b):return [f(x*y) for x,y in zip(a,b)]
def normalization_port(q,epsilon):
    q=[f(v) for v in q];square=mul(q,q);pair=add(shuffle(square,0x39),square);norm=add(shuffle(pair,0x4e),pair)
    return [f(q[i]/f(math.sqrt(norm[i]))) if norm[i]>epsilon else (1. if i==3 else 0.) for i in range(4)]
def matrix_port(t,q,s,c):
    # Original SIMD leaf 5959A..596C5; four-wide intermediates round per op.
    q=[f(v) for v in q];s=[f(v) for v in s];x1=c['x10'];x2=shuffle(q,0x71);x3=shuffle(q,0xdb);x0=shuffle(q,0xaa);x7=shuffle(q,0x8e);x5=shuffle(q,0xaa);x6=shuffle(q,0x55);x4=mul(shuffle(q,0),c['xMultiply']);x1=mul(x1,x0);x0=mul(shuffle(q,0),c['x13']);x5=mul(x5,c['x14']);x6=mul(x6,c['x11']);x0=mul(x0,x2);x5=mul(x5,x3);x6=mul(x6,x2);x5=add(x5,x0);x1=mul(x1,x7);x0=mul(shuffle(q,0x55),c['yMultiply']);x6=add(x6,x1);x4=mul(x4,x7);x5=add(x5,c['x12']);x0=mul(x0,x3);x6=add(x6,c['x9']);col1=mul([s[1]]*4,x5);x4=add(x4,x0);col0=mul([s[0]]*4,x6);x4=add(x4,c['x15']);col2=mul([s[2]]*4,x4)
    return col0[:3]+[0.]+col1[:3]+[0.]+col2[:3]+[0.]+[f(v) for v in t]+[1.]
class NativePipeline:
    def __init__(self):
        from export_cantina_mandalorian_grounded import NativeMathOracle
        import unicorn as uc
        self.cpu=NativeMathOracle();c=self.cpu
        for handle in list(c.uc._callbacks):c.uc.hook_del(handle)
        self.blocks=set();self.allowed=[(0x5a2f0,0x5a41b),(0xcfb10,0xcfb3b),(0xcfbc0,0xcfc60),(0x59580,0x598b0),(0xb2b60,0xb2ba6),(0x5798e0,0x579996),(0x58cb00,0x58cc42),(0xb3726f,0xb372b5),(0xb37d0,0xb37f8),(0x58bec0,0x58c765),(0x1c2f380,0x1c2f900),(0x1c30750,0x1c30d00)]
        def audit(vm,address,size,_):
            rva=address-c.base
            if not any(lo<=rva<hi for lo,hi in self.allowed):raise RuntimeError('Native source math left audited ranges '+hex(rva))
            self.blocks.add(rva)
        c.uc.hook_add(uc.UC_HOOK_BLOCK,audit)
        self.hierarchy=c.allocate(0x100);self.local=c.allocate(48);self.parents=c.allocate(4);self.handle=c.allocate(16);self.input=c.allocate(48);self.output=c.allocate(64);self.raw_output=c.allocate(64);self.frame=c.allocate(0x300)
        def ptr(field,value):c.bytes(field,struct.pack('<Q',value))
        ptr(self.hierarchy+0x18,self.local);ptr(self.hierarchy+0x20,self.parents);c.ints(self.parents,[-1]);ptr(self.handle,self.hierarchy);c.ints(self.handle+8,[0,0])
        for offset,width,value in [(0x28,4,1),(0x48,8,0),(0x50,8,0),(0x70,4,0)]:
            p=c.allocate(width);ptr(self.hierarchy+offset,p);c.bytes(p,int(value).to_bytes(width,'little'))
        data,pe=image();self.constants={}
        for label,rva in {'x9':0x595a3+0x1f41e8d,'x10':0x595b1+0x1f424bf,'x11':0x595c3+0x1f425bd,'x12':0x595d4+0x1f41f3c,'x13':0x595e3+0x1f424ad,'x14':0x595f9+0x1f424a7,'x15':0x59607+0x1f423d9,'xMultiply':0x5964d+0x1f42543,'yMultiply':0x59687+0x1f424e9}.items():self.constants[label]=list(struct.unpack_from('<4f',data,pe.get_offset_from_rva(rva)))
        self.epsilon=struct.unpack_from('<f',data,pe.get_offset_from_rva(0x5a303+0x1f420ad))[0]
        self.degrees_rva=0xb36d56+0x1463b42;self.degrees_constant=struct.unpack_from('<f',data,pe.get_offset_from_rva(self.degrees_rva))[0]
    def trs(self,t,q,s):
        c=self.cpu;self.blocks.clear();c.floats(self.local,[*t,0,0,0,0,1,*s,0]);c.floats(self.input,[*t,0,*q,*s,0]);c.call(0xcfb10,self.handle,self.input+16);unit=list(struct.unpack('<4f',c.uc.mem_read(self.local+16,16)));c.call(0xcfbc0,self.handle,self.output);matrix=list(struct.unpack('<16f',c.uc.mem_read(self.output,64)))
        c.call(0xb2b60,self.input,self.input+16,self.input+32,self.raw_output);raw_matrix=list(struct.unpack('<16f',c.uc.mem_read(self.raw_output,64)))
        if bits(unit)!=bits(normalization_port(q,self.epsilon)):raise ValueError('Original SSE normalization port differs')
        if bits(matrix)!=bits(matrix_port(t,unit,s,self.constants)):raise ValueError('Original SIMD matrix port differs')
        return dict(rawPosition=t,rawQuaternion=q,rawScale=s,rawQuaternionNorm=math.hypot(*q),nativeStoredQuaternion=unit,nativeLocalMatrix=matrix,rawTrsConstructorMatrix=raw_matrix,normalization='Original hierarchy setter 5A2F0, including four-lane float32 sum/sqrt/divide and native epsilon mask',matrixMethod='Original TransformAccess.GetLocalToWorldMatrix CFBC0 -> SIMD 59580 on one private source-local node (parent=-1)',sourceSpace='Original Unity local bone TRS, before exporter N and whole-actor handedness conversion',blocks=[hex(v) for v in sorted(self.blocks)])
    def euler(self,degrees):
        # Execute original sampled-curve conversion leaf, not a Python Euler formula.
        c=self.cpu;self.blocks.clear();c.floats(self.frame+0x50,degrees);c.uc.reg_write(c.reg.UC_X86_REG_RBP,self.frame);c.uc.reg_write(c.reg.UC_X86_REG_RSP,c.stack);c.uc.reg_write(c.reg.UC_X86_REG_XMM10,int.from_bytes(struct.pack('<f',self.degrees_constant),'little'));c.uc.reg_write(c.reg.UC_X86_REG_MXCSR,0x1f80)
        c.uc.emu_start(c.base+0xb3726f,c.base+0xb372b5,count=200000)
        if c.uc.reg_read(c.reg.UC_X86_REG_RIP)!=c.base+0xb372b5:raise ValueError('Bounded original Euler leaf did not reach end')
        q=list(struct.unpack('<4f',c.uc.mem_read(self.frame+0xf0,16)));radians=list(struct.unpack('<3f',c.uc.mem_read(self.frame+0x60,12)))
        curve_blocks=[hex(v) for v in sorted(self.blocks)];c.floats(self.input,radians);c.call(0xb37d0,self.input,self.output);icall=list(struct.unpack('<4f',c.uc.mem_read(self.output,16)))
        if bits(q)!=bits(icall):raise ValueError('bda-proven original Euler icall disagrees with native sampled-curve leaf')
        return dict(degrees=degrees,radians=radians,quaternion=q,rotationOrder=4,units='Original sampled Euler degrees, multiplied by original engine float32 constant',degreesToRadiansConstant=self.degrees_constant,constantRva=hex(self.degrees_rva),sampledCurveLeaf='B3726F..B372B5 (rotation attribute branch 4); explicit MOV R8D,4 before 58BEC0',bdaIcallAgreementBitExact=True,blocks=curve_blocks)
def export_proof():
    from export_roster_room_source_evidence import write,sha
    cpu=NativePipeline();data,pe=image();methods=[]
    for name,rva,size in [('Animation pose write to normalized rotation',0xb62230,0x1c9),('Animation generic TRS write',0xb4de70,0xfb),('Animation attribute dispatch 2/quaternion or 4/Euler',0xb36d70,0x20),('Animation Euler conversion',0xb3721a,0x9b),('Original animation degrees constant initialization',0xb36d35,0x3b),('Hierarchy quaternion setter',0x5a2f0,0x12b),('SIMD hierarchy matrix',0x59580,0x330),('TransformAccess setter',0xcfb10,0x2b),('TransformAccess matrix',0xcfbc0,0xa0),('Raw TRS icall',0xb2b60,0x46),('Raw TRS constructor',0x5798e0,0xb6),('Raw quaternion to matrix',0x58cb00,0x142)]:
        off=pe.get_offset_from_rva(rva);methods.append(dict(name=name,rva=hex(rva),size=size,sha256=sha(data[off:off+size]),assembly=disasm(data,pe,rva,size)))
    adversarial=[]
    for q in [[0,0,0,0],[1e-20,0,0,0],[2,0,0,0],[.2,-.3,.4,.5],[-.2,.3,-.4,-.5],[1,1,1,1],[.001,.002,.003,.004],[7,-9,13,-17]]:
        adversarial.append(cpu.trs([.125,-.75,1.25],q,[.75,1.25,2.5]))
    write(OUT/'source/native-math.json',dict(engineSha256=ENGINE_SHA,methods=methods,constants=cpu.constants,epsilon=cpu.epsilon,degreesConstant=cpu.degrees_constant,adversarialPurpose='Native arithmetic validation only, not character/pose inputs; zero/tiny native identity fallback is not used for any scoped character',adversarial=adversarial,registration=[r for r in registered(data,pe) if r['rva'] in [0xcfb10,0xcfbc0,0xb2b60,0xb37d0]],reuseBdaEulerProof=dict(file='assets/roster-room-pose-gaps/source/native-euler.json',sha256=sha((ROOT/'assets/roster-room-pose-gaps/source/native-euler.json').read_bytes())),boundary='Actual animation write calls 5A2F0 (B623D9 / B4DF09), shared with registered TransformAccess setter; local matrix consumer CFBC0->59580. Raw TRS icall alone does NOT normalize. No complete Animator/render-world parity claimed.'))
def smoke():
    cpu=NativePipeline();q=[-.45854610204696655,.5183097124099731,-.4912700653076172,.5248540639877319];print(json.dumps(cpu.trs([.1,.2,.3],q,[1,1,1]),indent=2));print(cpu.euler([-19.092477798461914,-9.356627464294434,30.329769134521484]))
if __name__=='__main__':export_proof()
