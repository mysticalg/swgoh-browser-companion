"""Isolated original current-survivability/shield getters; no game process IO."""
import ctypes as c
import hashlib,json,random,struct,sys
from pathlib import Path
from types import SimpleNamespace
import capstone,pefile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_damage import f32
from journey_shields import Shield,i32
from journey_target_rules import current_survivability


def main():
    if sys.platform!='win32':raise SystemExit('Windows x64 is required')
    source=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    if hashlib.sha256(source.read_bytes()).hexdigest()!='be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':
        raise SystemExit('Native build differs; original bytes were not executed')
    pe=pefile.PE(str(source),fast_load=True)
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.VirtualAlloc.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.c_uint];kernel.VirtualAlloc.restype=c.c_void_p
    kernel.VirtualProtect.argtypes=[c.c_void_p,c.c_size_t,c.c_uint,c.POINTER(c.c_uint)]
    kernel.VirtualFree.argtypes=[c.c_void_p,c.c_size_t,c.c_uint]
    mem=kernel.VirtualAlloc(None,4096,0x3000,4)
    if not mem:raise OSError('Isolated native getter allocation failed')
    unit=c.create_string_buffer(0x220);pool=c.create_string_buffer(0x40)
    struct.pack_into('<Q',unit,0x78,c.addressof(pool));struct.pack_into('<Q',pool,0x18,c.addressof(unit))
    state={};errors=[]
    @c.WINFUNCTYPE(c.c_float,c.c_void_p,c.c_ubyte,c.c_bool,c.c_void_p)
    def stat(address,id,bypass,method):
        if address!=c.addressof(unit) or id not in (1,25):errors.append('unexpected stat query');return 0
        return state['health_max' if id==1 else 'shield_max']
    @c.WINFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p)
    def bonus(address,method):
        if address!=c.addressof(pool):errors.append('unexpected bonus owner')
        return state['bonus']
    @c.WINFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p)
    def maximum_bonus(address,method):
        if address!=c.addressof(pool):errors.append('unexpected maximum bonus owner')
        return state['bonus_max']
    callbacks=[stat,bonus,maximum_bonus]
    try:
        blob=bytearray(4096);targets={0x1c3dbe0:mem+0x100}
        for rva,callback,offset in ((0x1c3ee20,stat,0x500),(0x1d7bba0,bonus,0x520),(0x1d7bf40,maximum_bonus,0x540)):
            address=c.cast(callback,c.c_void_p).value
            blob[offset:offset+12]=b'\x48\xb8'+struct.pack('<Q',address)+b'\xff\xe0';targets[rva]=mem+offset
        md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);md.detail=True
        for rva,size,offset in ((0x1c3dcb0,0x51,0),(0x1c3dbe0,0x99,0x100)):
            code=bytearray(pe.get_data(rva,size))
            for ins in md.disasm(code,rva):
                if ins.mnemonic=='call':
                    target=ins.operands[0].imm
                    if target==0x355a40:
                        # Null-pointer exception path is outside this harness;
                        # every test supplies both valid local structures.
                        continue
                    if target not in targets:raise AssertionError('Unknown original getter callee')
                    at=ins.address-rva
                    struct.pack_into('<i',code,at+ins.imm_offset,targets[target]-(mem+offset+at+ins.size))
                if any(op.type==capstone.x86.X86_OP_MEM and op.mem.base==capstone.x86.X86_REG_RIP for op in ins.operands):
                    raise AssertionError('Unexpected original RIP-relative getter data')
            blob[offset:offset+size]=code
        c.memmove(mem,bytes(blob),len(blob));old=c.c_uint()
        if not kernel.VirtualProtect(mem,4096,0x20,c.byref(old)):raise OSError('Local getter protection failed')
        getter=c.WINFUNCTYPE(c.c_int,c.c_void_p,c.c_void_p)(mem)
        rng=random.Random(804332);count=0
        for _ in range(10000):
            health=rng.randrange(-1000,2000000001);permanent=rng.randrange(-1000,2000000001)
            state['health_max']=f32(rng.choice((1,.9999,10000,rng.randrange(1,2000000001),2147483648)))
            state['shield_max']=f32(rng.choice((0,500,rng.randrange(0,2000000001),2147483648)))
            shields=[];effects=[];state['bonus']=state['bonus_max']=0
            for index in range(rng.randrange(4)):
                maximum=rng.randrange(0,2000000001);amount=rng.randrange(maximum+1)
                tracker=SimpleNamespace(kind=18);effects.append(tracker);shields.append(Shield(tracker,amount,maximum))
                state['bonus']=i32(state['bonus']+amount);state['bonus_max']=i32(state['bonus_max']+maximum)
            model=SimpleNamespace(health=health,protection=permanent,bonus_shields=shields,effects=effects,
                stat=lambda id:state['health_max' if id==1 else 'shield_max'])
            struct.pack_into('<i',unit,0xc0,health);struct.pack_into('<i',pool,0x20,permanent)
            expected=current_survivability(model);actual=getter(c.addressof(unit),None)
            if errors or actual!=expected:raise AssertionError({'native':actual,'model':expected,'errors':errors})
            count+=1
        print(json.dumps(dict(cases=count,mismatches=0,gameProcessAccess=False,
            scope='Original current-survivability and shield clamp/overflow getters; stat and bonus-sum callees are controlled hooks, not whole targeting/combat parity')))
    finally:
        kernel.VirtualFree(mem,0,0x8000);pe.close()


if __name__=='__main__':main()
