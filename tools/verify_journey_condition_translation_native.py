"""Check every protocol condition against original ConditionTypeEnumHelper.

Uses original checked Translate1054B90 code and switch table, local metadata
and a controlled logging callback. No game process or account operations.
"""
import ctypes as c
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
import capstone
import pefile


def main():
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    digest = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if sys.platform != 'win32' or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit('Original checked Windows x64 source required')
    private = Path(__file__).resolve().parents[3] / 'work' / 'analysis' / 'signatures' / 'DiffableCs'
    def enum(path):
        return {name: int(value) for name, value in re.findall(r'^\s*(\w+)\s*=\s*(\d+),', path.read_text(), re.M)}
    proto = enum(private / 'ProtoOutput' / 'Protos' / 'ConditionType.cs')
    native = enum(private / 'Assembly-CSharp' / 'ConditionTypeEnum.cs')
    normalized = {name.replace('_', ''): value for name, value in native.items()}
    normalized['DEALDAMAGE'] = native['DAMAGE']
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    start, end, table = 0x1054b90, 0x1054f85, 0x1054f88
    code = bytearray(pe.get_data(start, end-start))
    original_targets = struct.unpack('<105I', pe.get_data(table, 420))
    k = c.WinDLL('kernel32')
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x4000, 0x3000, 4)
    if not memory:
        raise OSError('Native verifier allocation failed')
    logs = []
    refs = []
    def hook(name):
        def callback(*args):
            if name == 'log':
                logs.append('undefined')
            return 0
        value = c.WINFUNCTYPE(c.c_uint64, *([c.c_void_p] * 5))(callback)
        refs.append(value)
        return c.cast(value, c.c_void_p).value
    metadata = c.create_string_buffer(0x200)
    struct.pack_into('<i', metadata, 0xe4, 1)
    hooks = {0x360fd0: (0x1000, hook('metadata')),
             0x35cec0: (0x1020, hook('cctor')),
             0x2c06490: (0x1040, hook('log'))}
    rip = {}
    try:
        for ins in cs.disasm(code, start):
            local = ins.address-start
            if ins.mnemonic == 'call' and ins.operands[0].type == capstone.CS_OP_IMM:
                target = ins.operands[0].imm
                assert target in hooks
                struct.pack_into('<i', code, local+ins.imm_offset, hooks[target][0]-local-ins.size)
            for op in ins.operands:
                if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                    target = ins.address+ins.size+op.mem.disp
                    if target == 0:  # Original module base for absolute-RVA switch.
                        destination = 0
                    else:
                        if target not in rip:
                            rip[target] = 0x2000+len(rip)*16
                            payload = 1 if op.size == 1 else c.addressof(metadata)
                            c.memmove(memory+rip[target], struct.pack('<Q', payload), 8)
                        destination = rip[target]
                    struct.pack_into('<i', code, local+ins.disp_offset, destination-local-ins.size)
                elif op.type == capstone.CS_OP_MEM and op.mem.disp == table:
                    struct.pack_into('<i', code, local+ins.disp_offset, 0x800)
        c.memmove(memory, bytes(code), len(code))
        mapped = [target-start for target in original_targets]
        assert all(0 <= target < len(code) for target in mapped)
        c.memmove(memory+0x800, struct.pack('<105I', *mapped), 420)
        for offset, address in hooks.values():
            thunk = b'\x48\xb8'+struct.pack('<Q', address)+b'\xff\xe0'
            c.memmove(memory+offset, thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x2000, 0x20, c.byref(old)):
            raise OSError('Native verifier protection failed')
        translate = c.WINFUNCTYPE(c.c_ubyte, c.c_int, c.c_void_p)(memory)
        rows = []
        for name, protocol in proto.items():
            actual = translate(protocol, None)
            assert actual == normalized[name], (name, protocol, actual, normalized[name])
            rows.append(dict(name=name, protocol=protocol, native=actual))
        assert not logs, logs
        # Enum holes and out-of-range requests take the original undefined/log
        # branch, not a convenient numeric-offset mapping.
        undefined = [-1, 0, 6, 81, 82, 106, 2147483647]
        assert all(translate(value, None) == native['UNDEFINED'] for value in undefined)
        assert len(logs) == len(undefined)
        recent_names = {'ENDOFROUND','STARTOFROUND','CRIT','RECEIVECRIT','KILL','ENEMYKILLED','ALLYKILLED','DEATH',
                        'STARTOFTURN','ENDOFTURN','PREEFFECTEVAL','RECEIVEPREEFFECTEVAL','POSTEFFECTEVAL',
                        'RECEIVEPOSTEFFECTEVAL','PREEVASIONEVAL','RECEIVEPREEVASIONEVAL','POSTEVASIONEVAL','RECEIVEPOSTEVASIONEVAL'}
        print(json.dumps(dict(protocolConditions=len(rows), undefinedInputs=len(undefined), mismatches=0,
            recentlyAuditedMappings=[row for row in rows if row['name'] in recent_names],
            sourceSha256=digest, gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
