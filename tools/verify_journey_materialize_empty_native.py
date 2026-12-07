"""Execute original Materialize entry/restore with null visual owner/state.

Controlled local FSM owner getter and Finish observer. No Unity/game process,
real renderer manipulation, network access or battle-result submission.
"""
import ctypes as c
import hashlib
import json
import random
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
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    methods = {0x1392c40: (0xd95, 0), 0x13939e0: (0x6f9, 0x2000)}
    external = set()
    for start, (size, offset) in methods.items():
        for i in cs.disasm(pe.get_data(start, size), start):
            if i.mnemonic in ('call', 'jmp') and i.operands[0].type == capstone.CS_OP_IMM:
                target = i.operands[0].imm
                if not start <= target < start + size and target not in methods:
                    external.add(target)
    k = c.WinDLL('kernel32')
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x20000, 0x3000, 4)
    if not memory:
        raise OSError('Native verifier allocation failed')
    refs, failures, finished = [], [], []
    action = c.create_string_buffer(0xc0)
    target = c.create_string_buffer(0x30)
    owner = c.create_string_buffer(0x30)
    fsm = c.create_string_buffer(0x180)
    metadata = c.create_string_buffer(0x200)
    refs.extend((action, target, owner, fsm, metadata))
    struct.pack_into('<i', metadata, 0xe4, 1)
    struct.pack_into('<Q', action, 0x30, c.addressof(fsm))
    struct.pack_into('<Q', action, 0x50, c.addressof(target))
    struct.pack_into('<Q', action, 0x80, c.addressof(target))
    current = {}
    def make_callback(target):
        def callback(*args):
            if target in (0x360fd0, 0x35cec0):
                return 0
            if target == 0x3d6d6c0:
                return c.addressof(owner) if current['owner_present'] else 0
            if target == 0x3d88050:
                finished.append(struct.unpack_from('<i', action, 0xa0)[0])
                return 0
            failures.append(hex(target))
            return 0
        result = c.WINFUNCTYPE(c.c_uint64, *([c.c_void_p] * 5))(callback)
        refs.append(result)
        return c.cast(result, c.c_void_p).value
    hook = {target: 0x4000 + 0x20*i for i, target in enumerate(sorted(external))}
    rip = {}
    try:
        for start, (size, offset) in methods.items():
            code = bytearray(pe.get_data(start, size))
            for i in cs.disasm(code, start):
                local = offset + i.address - start
                if i.mnemonic in ('call', 'jmp') and i.operands[0].type == capstone.CS_OP_IMM:
                    target = i.operands[0].imm
                    if not start <= target < start + size:
                        dest = methods[target][1] if target in methods else hook[target]
                        struct.pack_into('<i', code, i.address-start+i.imm_offset, dest-local-i.size)
                for op in i.operands:
                    if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                        target = i.address + i.size + op.mem.disp
                        if target not in rip:
                            rip[target] = 0x10000 + 16*len(rip)
                            payload = 1 if op.size == 1 else c.addressof(metadata)
                            c.memmove(memory+rip[target], struct.pack('<Q', payload), 8)
                        struct.pack_into('<i', code, i.address-start+i.disp_offset, rip[target]-local-i.size)
            c.memmove(memory+offset, bytes(code), len(code))
        for target, offset in hook.items():
            thunk = b'\x48\xb8' + struct.pack('<Q', make_callback(target)) + b'\xff\xe0'
            c.memmove(memory+offset, thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x8000, 0x20, c.byref(old)):
            raise OSError('Native verifier protection failed')
        entry = c.WINFUNCTYPE(None, c.c_void_p)(memory)
        rng = random.Random(41920)
        for case in range(10000):
            current['owner_present'] = bool(case & 1)
            struct.pack_into('<i', action, 0xa0, rng.randint(-2147483648, 2147483647))
            finished.clear()
            entry(c.addressof(action))
            assert not failures, failures
            assert finished == [0], (case, finished)
            assert struct.unpack_from('<Q', action, 0x90)[0] == 0
            assert struct.unpack_from('<Q', action, 0x98)[0] == 0
        print(json.dumps(dict(cases=10000, mismatches=0,
            scope='Original complete MaterializeTweenAction.OnEnter and ReEnableVFX, controlled null/native-unloaded owner, absent prior visual states; confirms zero jobs, reset renderer count and one action Finish with no finish-event callback.',
            sourceSha256=digest, gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
