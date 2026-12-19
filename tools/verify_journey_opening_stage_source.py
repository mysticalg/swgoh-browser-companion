"""Read-only source-anchor checks for the opening-stage Python adapter.

This reads/disassembles the original build0.41.1 file. It does not load, copy
to executable memory, invoke, inject into or change native code/processes.
It is a static evidence check, NOT a native behavior comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import capstone
import pefile


SOURCE_SHA256 = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'


def verify(dll):
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError('Original source build changed; the static anchor mapping is not admitted')
    pe = pefile.PE(str(dll), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    decoded = {}
    sections = {
        'state31..34': (0x19AAE01, 0x122),
        'pan-current': (0x1235A40, 0x140),
        'leader-wrapper': (0x19B10D0, 0x4C),
        'start-unit-turn': (0x19B1190, 0x9C2),
        'trigger-turn-started': (0x19BABE0, 0x192),
        'start-player-move': (0x19B1B60, 0x32B),
        'next-state-closure': (0x1ADAFE0, 0x27),
        'input-move-callback': (0x1ADA000, 0xF1),
    }
    for rva, size in sections.values():
        for ins in cs.disasm(pe.get_data(rva, size), rva):
            decoded[ins.address] = (ins.mnemonic, ins.op_str)
    checks = 0

    def check(address, mnemonic, operand):
        nonlocal checks
        actual = decoded.get(address)
        if actual != (mnemonic, operand):
            raise ValueError(f'Original source anchor {address:x} differs: {actual!r}')
        checks += 1

    expected_states = {31: 0x19AAE01, 32: 0x19AAE79, 33: 0x19AAEB0, 34: 0x19AAF14}
    for state, expected in expected_states.items():
        # The jump table contains absolute RVAs, not relative displacements.
        actual = struct.unpack('<I', pe.get_data(0x19ACA10 + (state - 2) * 4, 4))[0]
        if actual != expected:
            raise ValueError(f'Original state{state} table entry changed')
        checks += 1

    anchors = [
        (0x19AAE67, 'mov', 'ecx, 0x11'),
        (0x19AAE6F, 'call', '0xa660'),
        (0x19AAEA6, 'call', '0x19b10d0'),
        (0x19AAEFA, 'mov', 'r9d, 7'),
        (0x19AAF00, 'call', '0xa000'),
        (0x19AAF0A, 'call', '0x1adafe0'),
        (0x19AAF19, 'call', '0x19b1190'),
        (0x19B10DD, 'cmp', 'dword ptr [rcx + 0x94], 0'),
        (0x19B10F2, 'movss', 'xmm1, dword ptr [rcx + 0xbb0]'),
        (0x19B10FC, 'xorps', 'xmm1, xmm1'),
        (0x19B1112, 'jmp', '0x1ae1d30'),
        (0x1235A92, 'cmp', 'byte ptr [rax + 0xc4], 1'),
        (0x1235A99, 'je', '0x1235abb'),
        (0x1235AA8, 'call', 'qword ptr [rbx + 0x18]'),
        (0x1ADAFED, 'mov', 'edx, dword ptr [rcx + 0x18]'),
        (0x1ADAFF3, 'inc', 'edx'),
        (0x1ADAFFC, 'jmp', '0x19a98b0'),
        (0x19B1290, 'mov', 'ecx, 0xc'),
        (0x19B12A4, 'mov', 'byte ptr [rsi + 0xa3], 0'),
        (0x19B12AB, 'mov', 'byte ptr [rsi + 0xa1], 1'),
        (0x19B12D8, 'call', '0x83c0'),
        (0x19B1373, 'mov', 'rdi, qword ptr [rdi + 0x248]'),
        (0x19B1382, 'cmp', 'byte ptr [rcx + 0x1eb], 0'),
        (0x19B13AE, 'call', '0x1a000'),
        (0x19B1472, 'call', '0x1c49dc0'),
        (0x19B159B, 'inc', 'dword ptr [rbx + 0x48]'),
        (0x19B1669, 'call', '0x1c31400'),
        (0x19B16A9, 'mov', 'dword ptr [rdi + 0x250], r15d'),
        (0x19B16B0, 'mov', 'byte ptr [rdi + 0x210], 1'),
        (0x19B16B7, 'mov', 'dword ptr [rdi + 0x138], r15d'),
        (0x19B16CE, 'call', '0x36280'),
        (0x19B1703, 'mov', 'ebx, dword ptr [rdx + 0xec]'),
        (0x19B1709, 'mov', 'edx, dword ptr [rdx + 0xf0]'),
        (0x19B170F, 'sub', 'edx, ebx'),
        (0x19B1711, 'inc', 'edx'),
        (0x19B1716, 'call', '0xcaf340'),
        (0x19B171D, 'mov', 'dword ptr [rdi + 0x13c], eax'),
        (0x19B1783, 'mov', 'dl, 0x17'),
        (0x19B1788, 'call', '0x1c511f0'),
        (0x19B17A5, 'call', '0x1c33020'),
        (0x19B17AA, 'mov', 'qword ptr [rdi + 0x258], rax'),
        (0x19B17FC, 'call', '0x1d86b20'),
        (0x19B180E, 'call', '0x1d86780'),
        (0x19B1A38, 'cmp', 'dword ptr [rdi + 0xc0], 0'),
        (0x19B1A46, 'call', '0x19babe0'),
        (0x19B1A66, 'sub', 'eax, 2'),
        (0x19B1A69, 'cmp', 'eax, 2'),
        (0x19B1A74, 'sub', 'eax, 2'),
        (0x19B1A77, 'cmp', 'eax, 2'),
        (0x19B1AB4, 'mov', 'ecx, 5'),
        (0x19B1AD1, 'or', 'edx, 0x24'),
        (0x19B1ADA, 'call', '0x19a98b0'),
        (0x19BAC3A, 'call', '0x83c0'),
        (0x19BAC93, 'mov', 'ecx, 6'),
        (0x19BAC98, 'call', '0x83c0'),
        (0x19BACAA, 'cmovne', 'eax, ecx'),
        (0x19BACCE, 'cmp', 'dword ptr [rdi + 0xc0], eax'),
        (0x19BACEB, 'call', '0x1aeac90'),
        (0x19BAD10, 'jmp', '0x19bad80'),
        (0x19BAD30, 'call', '0x1c51ff0'),
        (0x19BAD3E, 'mov', 'rax, qword ptr [rax + 0x248]'),
        (0x19BAD4C, 'mov', 'dword ptr [rax + 0x20c], 0'),
        (0x19BAD68, 'jmp', '0x19b1b60'),
        (0x19B1C1E, 'mov', 'byte ptr [rbx + 0xa0], 1'),
        (0x19B1C45, 'mov', 'ecx, 0x12'),
        (0x19B1C4A, 'call', '0x5650'),
        (0x19B1C73, 'mov', 'ecx, 0x28'),
        (0x19B1C78, 'call', '0x5650'),
        (0x19B1D1F, 'mov', 'qword ptr [rbx + 0x68], rax'),
        (0x19B1D30, 'cmp', 'dword ptr [rsi + 0xc0], 0'),
        (0x19B1D52, 'call', '0x1aeac90'),
        (0x19B1E35, 'call', 'qword ptr [rax]'),
        (0x19B1E75, 'mov', 'byte ptr [rax + 0x210], 0'),
        (0x19B1E7F, 'call', '0x19b8340'),
        (0x1ADA091, 'cmp', 'esi, 1'),
        (0x1ADA0AC, 'mov', 'r9d, 5'),
        (0x1ADA0E4, 'mov', 'r9d, 6'),
    ]
    for address, mnemonic, operand in anchors:
        check(address, mnemonic, operand)
    return dict(sourceVersion='0.41.1', sourceSha256=digest,
        sourceAnchorsChecked=checks, sourceSections=len(sections),
        nativeCodeExecuted=False, originalCodeBehaviorCompared=False,
        scope='Static original instruction/order anchors only; ordinary Python regression tests are separate',
        fullBattleExecutionVerified=False, serverProgressVerified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dll', type=Path,
        default=Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll'))
    args = parser.parse_args()
    print(json.dumps(verify(args.dll), indent=2))
