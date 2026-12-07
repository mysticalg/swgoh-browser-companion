"""Original evasion-cache HashSet enumerator order and version gate.

Normal MoveNext instructions execute unchanged. Original error branches are
redirected to a local observer/return rather than constructing managed throws.
No original process, collection mutation or account calls.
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
    start, end = 0x34ab050, 0x34ab155
    code = bytearray(pe.get_data(start, end-start))
    k = c.WinDLL('kernel32')
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x1000, 0x3000, 4)
    if not memory:
        raise OSError('Native verifier allocation failed')
    guards = []
    def failed():
        guards.append(True)
        return 0
    guard = c.WINFUNCTYPE(c.c_uint64)(failed)
    # Keep all original short/near normal branches unchanged. Redirect only
    # their actual error destinations, whose original first instructions are
    # not part of successful enumeration.
    for target in (0x34ab103, 0x34ab149, 0x34ab14f):
        offset = target-start
        code[offset:offset+5] = b'\xe9'+struct.pack('<i', 0x400-offset-5)
    # Error observer preserves source prologue stack/nonvolatile balance.
    shim = b'\x48\xb8'+struct.pack('<Q', c.cast(guard, c.c_void_p).value)+b'\xff\xd0\x33\xc0\x48\x83\xc4\x20\x5f\xc3'
    try:
        c.memmove(memory, bytes(code), len(code))
        c.memmove(memory+0x400, shim, len(shim))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x1000, 0x20, c.byref(old)):
            raise OSError('Native verifier protection failed')
        move_next = c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_void_p)(memory)
        container, slots, enumerator = [c.create_string_buffer(n) for n in (0x50, 0x120, 0x20)]
        struct.pack_into('<Q', container, 0x18, c.addressof(slots))
        struct.pack_into('<i', slots, 0x18, 16)
        struct.pack_into('<Q', enumerator, 0, c.addressof(container))
        rng = random.Random(3448)
        mutations = 0
        for case in range(20000):
            size = rng.randrange(10)
            version = rng.randrange(-2147483648, 2147483647)
            struct.pack_into('<i', container, 0x24, size)
            struct.pack_into('<i', container, 0x38, version)
            struct.pack_into('<iiQ', enumerator, 8, 0, version, 0)
            expected = []
            for i in range(size):
                occupied = bool(rng.randrange(2))
                pointer = 0x1000+i*16
                struct.pack_into('<iiQ', slots, 0x20+16*i, rng.randrange(100) if occupied else -1, -1, pointer)
                if occupied:
                    expected.append(pointer)
            guards.clear()
            actual = []
            while move_next(c.addressof(enumerator), None):
                actual.append(struct.unpack_from('<Q', enumerator, 0x10)[0])
            assert not guards
            assert actual == expected
            assert struct.unpack_from('<i', enumerator, 8)[0] == size+1
            assert struct.unpack_from('<Q', enumerator, 0x10)[0] == 0
            struct.pack_into('<i', container, 0x38, version+1)
            assert not move_next(c.addressof(enumerator), None)
            assert guards == [True]
            mutations += 1
        print(json.dumps(dict(slotCases=20000, versionGuards=mutations, mismatches=0,
            scope='Original normal HashSet.MoveNext34AB050, ascending occupied-slot enumeration and original version-check branch; controlled error observer instead of managed throw. Does not execute HashSet hashing/addition or combat notifications.',
            gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
