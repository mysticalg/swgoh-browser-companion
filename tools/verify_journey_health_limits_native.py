"""Original tracker encoding and complete min/max limit reductions, isolated.

No game-process access. The effect-type/stat dictionary collector and pooled
list allocation are controlled fixture hooks; parameter filtering, native
floor/approximately operations, encoding and reduction bodies are original.
"""
import ctypes as c, hashlib, json, random, struct, sys
from pathlib import Path
import capstone, pefile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_health_limits as limits


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    if hashlib.sha256(source.read_bytes()).hexdigest() != 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':
        raise SystemExit('Native build differs; original bytes were not executed')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); cs.detail = True
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]; kernel.VirtualAlloc.restype = c.c_void_p
    kernel.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    kernel.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    mem = kernel.VirtualAlloc(None, 0x20000, 0x3000, 4)
    if not mem:
        raise OSError('Isolated native health-limit allocation failed')
    methods = {0x1aefd20: (0, 0x44f), 0x1af0180: (0x1000, 0x3ea),
               0x13e0a00: (0x2000, 0x1cb), 0xc78270: (0x3000, 0x8c)}
    hooks = {0x360fd0: b'\xc3', 0x35cec0: b'\xc3', 0x5650: b'\xc3',
             0x3729240: bytes.fromhex('488b4110c3'), 0x19a53a0: b'\xc3',
             0xbac440: pe.get_data(0xb94d40, 7)}
    for address in (0x355a40, 0x355a50, 0x3b9d030, 0x355a30, 0x3527c0,
                    0x1c3efb0, 0x1c3ee20, 0x10566b0):
        hooks[address] = b'\xcc'
    hook_offsets = {address: 0x5000 + index * 0x40 for index, address in enumerate(hooks)}
    locations = {address: row[0] for address, row in methods.items()} | hook_offsets
    dummy = c.create_string_buffer(0x180); initialized_type = c.create_string_buffer(0x180)
    static = c.create_string_buffer(0x20)
    struct.pack_into('<i', dummy, 0xe4, 1)
    struct.pack_into('<Q', dummy, 0xb8, c.addressof(static))
    struct.pack_into('<Q', dummy, 0x20, c.addressof(initialized_type))
    struct.pack_into('<B', initialized_type, 0x135, 1)
    try:
        slot = 0xa000
        for address, (offset, size) in methods.items():
            body = bytearray(pe.get_data(address, size))
            for instruction in cs.disasm(body, address):
                at = instruction.address - address
                if instruction.mnemonic in ('call', 'jmp') and instruction.operands[0].type == capstone.CS_OP_IMM:
                    target = instruction.operands[0].imm
                    if not address <= target < address + size:
                        if target not in locations:
                            raise AssertionError(f'Unexpected original health-limit callee {target:x}')
                        struct.pack_into('<i', body, at + instruction.imm_offset,
                                         locations[target] - offset - at - instruction.size)
                for operand in instruction.operands:
                    if operand.type != capstone.CS_OP_MEM or operand.mem.base != capstone.x86_const.X86_REG_RIP:
                        continue
                    original = instruction.address + instruction.size + operand.mem.disp
                    if operand.size == 1:
                        data = b'\x01'
                    elif operand.size == 8:
                        data = struct.pack('<Q', c.addressof(dummy))
                    elif operand.size in (4, 16):
                        data = pe.get_data(original, operand.size)
                    else:
                        raise AssertionError('Unexpected native health-limit RIP operand')
                    # movdqa in original Mathf.Approximately needs alignment.
                    slot = (slot + 15) & ~15
                    c.memmove(mem + slot, data, len(data))
                    struct.pack_into('<i', body, at + instruction.disp_offset,
                                     slot - offset - at - instruction.size)
                    slot += max(16, len(data))
            c.memmove(mem + offset, bytes(body), len(body))
        for address, blob in hooks.items():
            c.memmove(mem + hook_offsets[address], blob, len(blob))
        old = c.c_uint()
        if not kernel.VirtualProtect(mem, 0x8000, 0x20, c.byref(old)):
            raise OSError('Isolated native health-limit protection failed')
        signature = c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_float, c.c_ubyte, c.c_ubyte, c.c_ubyte, c.c_void_p, c.c_void_p)
        native_queries = {False: signature(mem), True: signature(mem + 0x1000)}
        encode = c.WINFUNCTYPE(c.c_float, c.c_void_p, c.c_void_p, c.c_void_p, c.c_float, c.c_void_p)(mem + 0x2000)
        persistent = c.create_string_buffer(0x90); context = c.create_string_buffer(0x330)
        pool = c.create_string_buffer(0x20); collection = c.create_string_buffer(0x30)
        def pointer(buffer, offset, target):
            struct.pack_into('<Q', buffer, offset, c.addressof(target))
        pointer(persistent, 0x68, context); pointer(persistent, 0x58, collection); pointer(context, 0x320, pool)
        effect = c.create_string_buffer(0x40); definition = c.create_string_buffer(0x110)
        pointer(effect, 0x38, definition)
        rng = random.Random(0x1af0180); encoding_cases = 4000; reduction_cases = 8000
        for case in range(encoding_cases):
            epsilon = 2 ** (-149 if case % 2 else -126)
            struct.pack_into('<f', static, 0, epsilon)
            additive = rng.choice((0, 1, 10, rng.uniform(-100, 100)))
            multiplier = rng.choice((0, .25, .5, 1, 2, rng.uniform(-2, 2)))
            context_value = rng.uniform(-5, 5); context_additive = bool(case % 2)
            parameters = (1 << 25) | ((1 << 41) if context_additive else 0)
            struct.pack_into('<ff', definition, 0x24, multiplier, additive)
            struct.pack_into('<Q', definition, 0xf0, parameters)
            actual = encode(c.addressof(dummy), c.addressof(effect), c.addressof(dummy), context_value, None)
            expected = limits.encode_amount(additive, multiplier, context_value, context_additive=context_additive, epsilon=epsilon)
            if actual != expected:
                raise AssertionError(f'Original tracker encoding differs, case{case}: {actual} / {expected}')
        for case in range(reduction_cases):
            epsilon = 2 ** (-149 if case % 2 else -126)
            struct.pack_into('<f', static, 0, epsilon)
            upper = bool(case % 2); current = rng.uniform(1, 100000)
            shutdown = rng.randrange(25) == 0
            struct.pack_into('<B', persistent, 0x88, shutdown)
            rows = []; buffers = []
            for index in range(rng.randrange(12)):
                amount = rng.choice((0, .25, .5, .99, 1, 10, epsilon, -epsilon, rng.uniform(-100, 100)))
                parameters = rng.choice((0, 1 << 24, 1 << 25, (1 << 24) | (1 << 25)))
                row = limits.LimitTracker(amount, parameters); rows.append(row)
                tracker = c.create_string_buffer(0x50); effect = c.create_string_buffer(0x40); definition = c.create_string_buffer(0x110)
                struct.pack_into('<f', tracker, 0x14, amount)
                pointer(tracker, 0x38, effect); pointer(effect, 0x38, definition)
                struct.pack_into('<Q', definition, 0xf0, parameters)
                buffers.append((tracker, effect, definition))
            array = c.create_string_buffer(0x20 + len(rows) * 8); native_list = c.create_string_buffer(0x20)
            struct.pack_into('<i', array, 0x18, len(rows)); struct.pack_into('<i', native_list, 0x18, len(rows))
            pointer(native_list, 0x10, array); pointer(pool, 0x10, native_list)
            for index, (tracker, _, _) in enumerate(buffers):
                pointer(array, 0x20 + index * 8, tracker)
            output = c.c_float(0)
            actual_found = native_queries[upper](c.addressof(persistent), current, 1, 19,
                                                25 if upper else 24, c.byref(output), None)
            expected = limits.query(current, rows, upper=upper, epsilon=epsilon, shutdown=shutdown)
            if (actual_found, output.value) != (expected.present, expected.value):
                raise AssertionError(f'Original health-limit reduction differs, case{case}: {(actual_found, output.value)} / {expected}')
        print(json.dumps(dict(encodingCases=encoding_cases, reductionCases=reduction_cases, mismatches=0,
            gameProcessAccess=False, scope='Original GetPersistentEffectAmount HEALTH_LIMIT branch and full min/max stat-limit bodies; original floor/approximately leaves; controlled type/stat collector and pooled allocation; excludes active tracker creation/lifetime, full encounter and server outcomes')))
    finally:
        kernel.VirtualFree(mem, 0, 0x8000); pe.close()


if __name__ == '__main__':
    main()
