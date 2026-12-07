"""Original AddAttacker/ResolveAbility with local controlled list-remove/FSM.

Selection's ally/enemy passes are source-site checked, not executed here.
No game process or account calls. FSM observers record requests, not wins.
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from journey_attack_registrations import AttackRegistrations


def main():
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    digest = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if sys.platform != 'win32' or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit('Original checked Windows x64 source required')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    for at in (0x1c48d91, 0x1c48f1b):
        ins = next(cs.disasm(pe.get_data(at, 15), at))
        assert ins.mnemonic == 'call' and ins.operands[0].imm == 0x18d2b50
    for at, displacement in ((0x1c48c14, 0x268), (0x1c4905c, 0x270)):
        ins = next(cs.disasm(pe.get_data(at, 15), at))
        assert ins.mnemonic == 'mov' and ins.operands[-1].mem.disp == displacement
    k = c.WinDLL('kernel32')
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x10000, 0x3000, 4)
    if not memory:
        raise OSError('Local verifier allocation failed')
    unit, attackers, array, wrapper, metadata = [c.create_string_buffer(n) for n in (0x280, 0x40, 0xa0, 0x30, 0x200)]
    struct.pack_into('<Q', unit, 0x270, c.addressof(attackers))
    struct.pack_into('<Q', unit, 0xb8, c.addressof(wrapper))
    struct.pack_into('<Q', wrapper, 0x18, c.addressof(metadata))
    struct.pack_into('<Q', attackers, 0x10, c.addressof(array))
    struct.pack_into('<i', array, 0x18, 16)
    refs, errors, requests = [], [], []
    def count():
        return struct.unpack_from('<i', attackers, 0x18)[0]
    def values():
        return list(struct.unpack_from('<' + 'Q' * count(), array, 0x20))
    def make_callback(target):
        def fn(a, b, receiver, extra, rest):
            try:
                if target == 0x360fd0:
                    return 0
                if target == 0x37b0e60:
                    rows = values()
                    found = b in rows
                    if found:
                        rows.remove(b)
                        struct.pack_into('<i', attackers, 0x18, len(rows))
                        for i, pointer in enumerate(rows + [0]):
                            struct.pack_into('<Q', array, 0x20 + 8 * i, pointer)
                    return int(found)
                if target == 0x5650 and (a or 0) & 0xffffffff == 7:
                    requests.append(('victim', count()))
                    return 0
                errors.append(hex(target))
                return 0
            except Exception as error:
                errors.append(repr(error))
                return 0
        result = c.WINFUNCTYPE(c.c_uint64, *([c.c_void_p] * 5))(fn)
        refs.append(result)
        return c.cast(result, c.c_void_p).value
    methods = {0x1c46b20: (0xa3, 0), 0x1c4a160: (0xd1, 0x200)}
    external = set()
    for rva, (size, offset) in methods.items():
        for ins in cs.disasm(pe.get_data(rva, size), rva):
            if ins.mnemonic in ('call', 'jmp') and ins.operands[0].type == capstone.CS_OP_IMM and not rva <= ins.operands[0].imm < rva + size:
                external.add(ins.operands[0].imm)
    hooks = {target: 0x1000 + 0x20 * i for i, target in enumerate(sorted(external))}
    rip = {}
    try:
        for rva, (size, offset) in methods.items():
            code = bytearray(pe.get_data(rva, size))
            for ins in cs.disasm(code, rva):
                local = offset + ins.address - rva
                if ins.mnemonic in ('call', 'jmp') and ins.operands[0].type == capstone.CS_OP_IMM:
                    target = ins.operands[0].imm
                    if not rva <= target < rva + size:
                        struct.pack_into('<i', code, ins.address-rva+ins.imm_offset, hooks[target]-local-ins.size)
                for op in ins.operands:
                    if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                        target = ins.address + ins.size + op.mem.disp
                        if target not in rip:
                            rip[target] = 0x4000 + len(rip) * 16
                            payload = 1 if op.size == 1 else c.addressof(metadata)
                            c.memmove(memory+rip[target], struct.pack('<Q', payload), 8)
                        struct.pack_into('<i', code, ins.address-rva+ins.disp_offset, rip[target]-local-ins.size)
            c.memmove(memory+offset, bytes(code), len(code))
        for target, offset in hooks.items():
            thunk = b'\x48\xb8' + struct.pack('<Q', make_callback(target)) + b'\xff\xe0'
            c.memmove(memory+offset, thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x2000, 0x20, c.byref(old)):
            raise OSError('Local verifier protection failed')
        add = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(memory)
        resolve = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(memory+0x200)
        rng = random.Random(146270)
        for case in range(10000):
            initial = [rng.randrange(4) + 1 for i in range(rng.randrange(7))]
            actor, cleanup_actor, hp = rng.randrange(4) + 1, rng.randrange(4) + 1, rng.randrange(-2, 4)
            struct.pack_into('<i', attackers, 0x18, len(initial))
            for i, pointer in enumerate(initial):
                struct.pack_into('<Q', array, 0x20 + 8 * i, pointer)
            struct.pack_into('<i', unit, 0xc0, hp)
            requests.clear()
            add(c.addressof(unit), actor)
            expected = AttackRegistrations(attacking_units={'victim': [str(x) for x in initial + [actor]]})
            assert values() == initial + [actor]
            expected_requests = []
            expected.resolve(str(cleanup_actor), 'victim', hp, request_death=expected_requests.append)
            resolve(c.addressof(unit), cleanup_actor)
            assert not errors, errors
            assert values() == [int(x) for x in expected.attacking_units['victim']]
            assert requests == [(target, 0) for target in expected_requests]
        print(json.dumps(dict(cases=10000, mismatches=0,
            scope='Original complete AddAttacker and ResolveAbility; controlled first-match List.Remove and PlayDeath request observer. Ally/enemy selection sites checked statically; no full selection/evasion/effect-completion or animation execution.',
            sourceSha256=digest, gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
