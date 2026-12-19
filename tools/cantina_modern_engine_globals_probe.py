"""Bounded read-only native-code evidence probes. No executable is loaded/run.
uv run --with pefile --with capstone python -B tools/cantina_modern_engine_globals_probe.py block 0x3be2a0 0x3be381
uv run --with pefile --with capstone python -B tools/cantina_modern_engine_globals_probe.py refs 0x2156d50
"""
import argparse
import bisect
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/cantina-modern-engine-globals'
GAME = Path('C:/Program Files/EA Games/SWGoH')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path = path.resolve()
    if not path.is_relative_to(WORK.resolve()):
        raise ValueError('Outside owned engine-global evidence directory')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


class NativePE:
    def __init__(self, name='UnityPlayer.dll'):
        import pefile
        import capstone
        if name not in ('UnityPlayer.dll', 'GameAssembly.dll'):
            raise ValueError('Unapproved native source')
        self.path = GAME / name
        self.raw = self.path.read_bytes()
        self.pe = pefile.PE(data=self.raw)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.functions = [(e.struct.BeginAddress, e.struct.EndAddress) for e in self.pe.DIRECTORY_ENTRY_EXCEPTION]
        self.starts = [a for a, b in self.functions]

    def read(self, rva, count):
        section = next((s for s in self.pe.sections if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData)), None)
        if section is None or rva + count > section.VirtualAddress + section.SizeOfRawData:
            raise ValueError('RVA is unbacked runtime/BSS memory, not original file bytes')
        offset = self.pe.get_offset_from_rva(rva)
        return self.raw[offset:offset + count]

    def block(self, begin, end):
        if end <= begin or end - begin > 0x10000:
            raise ValueError('Native block outside bounded size')
        return list(self.md.disasm(self.read(begin, end - begin), self.base + begin))

    def function(self, address):
        index = bisect.bisect_right(self.starts, address) - 1
        if index >= 0 and self.functions[index][0] <= address < self.functions[index][1]:
            return self.functions[index]
        return None

    def references(self, target):
        """Candidate RIP operands, verified against decoded function instructions."""
        import capstone
        candidates = set()
        for section in self.pe.sections:
            if not section.Characteristics & 0x20000000:
                continue
            code, va = section.get_data(), section.VirtualAddress
            for i in range(len(code) - 4):
                if code[i] & 0xc7 != 5:
                    continue
                if va + i + 5 + struct.unpack_from('<i', code, i + 1)[0] == target:
                    bound = self.function(va + i)
                    if bound:
                        candidates.add(bound)
        refs = []
        for begin, end in sorted(candidates):
            if end - begin > 0x10000:
                continue
            for ins in self.block(begin, end):
                for op in ins.operands:
                    if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                        if ins.address + ins.size + op.mem.disp - self.base == target:
                            refs.append({'rva': hex(ins.address - self.base), 'instruction': ins.mnemonic + ' ' + ins.op_str,
                                         'function': [hex(begin), hex(end)]})
        return refs

    def evidence(self, begin, end):
        instructions = self.block(begin, end)
        lines = [f'{ins.address - self.base:08x}  {ins.bytes.hex():24s}  {ins.mnemonic} {ins.op_str}'.rstrip() for ins in instructions]
        constants = []
        import capstone
        for ins in instructions:
            for op in ins.operands:
                if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    rva = ins.address + ins.size + op.mem.disp - self.base
                    try:
                        data = self.read(rva, 16)
                        floats = struct.unpack('<4f', data)
                        constants.append({'instructionRva': hex(ins.address - self.base), 'targetRva': hex(rva),
                                          'hex': data.hex(), 'float32': [str(f) for f in floats]})
                    except Exception:
                        pass
        stem = f'{self.path.stem}-{begin:x}-{end:x}'
        write(WORK / 'native' / (stem + '.txt'), ('\n'.join(lines) + '\n').encode())
        record = {'sourcePath': str(self.path), 'sourceSha256': sha(self.raw), 'imageBase': hex(self.base),
                  'beginRva': hex(begin), 'endRva': hex(end), 'fileOffset': hex(self.pe.get_offset_from_rva(begin)),
                  'bytesHex': self.read(begin, end - begin).hex(), 'spanSha256': sha(self.read(begin, end - begin)),
                  'disassembly': stem + '.txt', 'ripOperandBytes': constants}
        write(WORK / 'native' / (stem + '.json'), (json.dumps(record, indent=2) + '\n').encode())
        return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('block', 'refs'))
    parser.add_argument('begin', type=lambda s: int(s, 0))
    parser.add_argument('end', nargs='?', type=lambda s: int(s, 0))
    parser.add_argument('--binary', default='UnityPlayer.dll')
    args = parser.parse_args()
    pe = NativePE(args.binary)
    if args.mode == 'block':
        print('\n'.join(pe.evidence(args.begin, args.end)))
    else:
        refs = pe.references(args.begin)
        name = f'{pe.path.stem}-refs-{args.begin:x}.json'
        write(WORK / name, (json.dumps(refs, indent=2) + '\n').encode())
        print(json.dumps(refs, indent=2))


if __name__ == '__main__':
    main()
