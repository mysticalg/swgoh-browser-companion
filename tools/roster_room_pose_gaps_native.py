"""Read-only icall registration evidence for the weighted Talon Euler channel."""
from pathlib import Path
import sys,struct,json,hashlib
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];W=ROOT/'work/roster-room-pose-gaps'
sys.path.insert(0,str(ROOT/'work/cantina-mandalorian-grounded/python'))
import pefile,capstone
DLL=Path(r'C:\Program Files\EA Games\SWGoH\UnityPlayer.dll')
SHA='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'
def euler_original(degrees):
    from export_cantina_mandalorian_grounded import NativeMathOracle
    import unicorn as uc
    cpu=NativeMathOracle()
    for handle in list(cpu.uc._callbacks):cpu.uc.hook_del(handle)
    blocks=set();allowed=[(0xb37d0,0xb37f8),(0x58bec0,0x58c765),(0x1c2f380,0x1c2f900),(0x1c30750,0x1c30d00)]
    def audit(vm,address,size,_):
        rva=address-cpu.base
        if not any(lo<=rva<hi for lo,hi in allowed):raise RuntimeError('Euler native call left audited arithmetic: '+hex(rva))
        blocks.add(rva)
    cpu.uc.hook_add(uc.UC_HOOK_BLOCK,audit)
    f=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]
    radians=[f(v*f(3.141592653589793/180)) for v in degrees]
    source=cpu.allocate(16);dest=cpu.allocate(16);cpu.floats(source,radians);cpu.call(0xb37d0,source,dest)
    result=list(struct.unpack('<4f',cpu.uc.mem_read(dest,16)))
    return dict(degrees=degrees,radians=radians,quaternion=result,engineSha256=SHA,icall='UnityEngine.Quaternion::Internal_FromEulerRad_Injected',icallRva='0xB37D0',implementationRva='0x58BEC0',rotationOrder=4,method='Original installed icall, order 4; float32 degree-to-radian conversion; original Euler channels unchanged',blocks=[hex(v) for v in sorted(blocks)])
def inspect():
    data=DLL.read_bytes();assert hashlib.sha256(data).hexdigest()==SHA;pe=pefile.PE(data=data,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase;out=[];pos=0
    while True:
        at=data.find(b'FromEuler',pos)
        if at<0:break
        start=data.rfind(b'\0',0,at)+1;end=data.find(b'\0',at);name=data[start:end].decode('ascii',errors='replace');rva=pe.get_rva_from_offset(start);needle=struct.pack('<Q',base+rva);ptr=0;refs=[]
        while True:
            ptr=data.find(needle,ptr)
            if ptr<0:break
            refs.append(dict(offset=ptr,rva=hex(pe.get_rva_from_offset(ptr)),nearby=[hex(x-base) for x in struct.unpack_from('<5Q',data,ptr)]));ptr+=8
        for ref in refs:
            def is_name(offset):
                try:
                    ptr=struct.unpack_from('<Q',data,offset)[0]-base;off=pe.get_offset_from_rva(ptr);raw=data[off:off+160].split(b'\0')[0];return b'::' in raw and all(32<=b<127 for b in raw)
                except Exception:return False
            left=ref['offset'];right=left
            while is_name(left-8):left-=8
            while is_name(right+8):right+=8
            start_rva=pe.get_rva_from_offset(left);end_rva=pe.get_rva_from_offset(right);ref.update(tableStart=hex(start_rva),tableEnd=hex(end_rva),index=(ref['offset']-left)//8,count=(right-left)//8+1)
            code_refs=[]
            for section in pe.sections:
                if not section.Characteristics&0x20000000:continue
                raw=section.get_data()
                for i in range(len(raw)-7):
                    if raw[i] in [0x48,0x4c] and raw[i+1]==0x8d and raw[i+2]&0xc7==0x05:
                        address=section.VirtualAddress+i;target=address+7+struct.unpack_from('<i',raw,i+3)[0]
                        if start_rva<=target<=end_rva:code_refs.append(dict(rva=hex(address),target=hex(target),contextOffset=pe.get_offset_from_rva(address)))
            ref['codeReferences']=code_refs
        out.append(dict(name=name,rva=hex(rva),references=refs));pos=end+1
    ref=out[0]['references'][0];count=ref['count'];names=int(ref['tableStart'],16);functions=names-8-count*8;fp=struct.unpack_from('<'+'Q'*count,data,pe.get_offset_from_rva(functions));executable=lambda address:any(s.VirtualAddress<=address-base<s.VirtualAddress+s.Misc_VirtualSize and s.Characteristics&0x20000000 for s in pe.sections)
    if not all(executable(p) for p in fp):raise ValueError('Icall parallel function table evidence differs')
    if fp[ref['index']]-base!=0xb37d0:raise ValueError('Original Euler icall registration changed')
    excerpts=[];md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
    for label,rva,size in [('Euler icall',0xb37d0,0x28),('Euler implementation/order dispatch',0x58bec0,0x8a5)]:
        code=data[pe.get_offset_from_rva(rva):pe.get_offset_from_rva(rva)+size];excerpts.append(dict(label=label,rva=hex(rva),sha256=hashlib.sha256(code).hexdigest(),disassembly=[f'{i.address:#x} {i.mnemonic} {i.op_str}'.rstrip() for i in md.disasm(code,rva)]))
    proof=dict(engineSha256=SHA,registration=out,functionTableRva=hex(functions),functionCount=count,functionTableSha256=hashlib.sha256(struct.pack('<'+'Q'*count,*fp)).hexdigest(),selectedIcallRva='0xB37D0',excerpts=excerpts,actualWeightedChannel=euler_original([175.82200622558594,22.607986450195312,8.011993408203125]))
    target=ROOT/'assets/roster-room-pose-gaps/source/native-euler.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf8',newline='\n');print('Verified original Euler icall parallel registration, wrapper/order dispatch, bounded native execution')
if __name__=='__main__':
    inspect()
    print(json.dumps(euler_original([175.82200622558594,22.607986450195312,8.011993408203125]),indent=2))
