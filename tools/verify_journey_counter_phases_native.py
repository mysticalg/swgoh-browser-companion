"""Original counter eligibility/RNG/queue and FSM comparison, Windows x64.

Uses copied source-hash-checked functions with controlled stats, qualified
target pools, view/timer/evaluator and bonus-move observers. No game process
or account access. Counter abilities themselves are not executed.
"""
import ctypes as c
import hashlib
import json
from pathlib import Path
import random
import struct
import sys

import capstone
import pefile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from journey_clock import approximately
from journey_damage import f32
from journey_rng import JavaRandom
from journey_reactions import eligible, passed


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    digest = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit('Native source differs; no original code executed')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    k = c.WinDLL('kernel32', use_last_error=True)
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x10000, 0x3000, 4)
    if not memory:
        raise OSError('Local verifier allocation failed')
    buffers, callbacks, errors = [], [], []
    native, state, events = {}, {}, []
    def buf(size):
        b = c.create_string_buffer(size)
        buffers.append(b)
        return b
    def addr(b):
        return c.addressof(b)
    def q(b, offset, value):
        struct.pack_into('<Q', b, offset, value)
    def i32(b, offset):
        return struct.unpack_from('<i', b, offset)[0]
    def write_i(b, offset, value):
        struct.pack_into('<i', b, offset, value)
    def seed():
        return struct.unpack_from('<Q', random_obj, 0x10)[0]
    def callback(fn, restype=c.c_uint64, argtypes=None):
        def checked(*args):
            try:
                return fn(*args)
            except Exception as error:
                errors.append(repr(error))
                return 0
        cb = c.WINFUNCTYPE(restype, *(argtypes or [c.c_void_p] * 5))(checked)
        callbacks.append(cb)
        return c.cast(cb, c.c_void_p).value
    def stub(*args):
        return 0
    def error(*args):
        errors.append('Unexpected native error path')
        return 0
    metadata = buf(0x200)
    q(metadata, 0, addr(metadata))
    q(metadata, 0x20, addr(metadata))
    c.c_ubyte.from_buffer(metadata, 0x135).value = 1
    target, source_unit, context, fsm, random_obj = [buf(n) for n in (0x280, 0x280, 0x300, 0x120, 0x30)]
    q(target, 0x88, addr(context))
    q(target, 0x60, addr(metadata))
    q(target, 0xf0, addr(metadata))
    q(target, 0x150, addr(metadata))
    q(context, 0x70, addr(fsm))
    q(context, 0x160, addr(random_obj))
    q(fsm, 0x78, addr(context))
    q(context, 0x188, addr(metadata))
    pool_list, pool_array = buf(0x40), buf(0x100)
    q(pool_list, 0x10, addr(pool_array))
    write_i(pool_array, 0x18, 12)
    pool_units = [buf(0x280) for _ in range(12)]
    pool_ids = {addr(b): n for n, b in enumerate(pool_units)}
    for n, b in enumerate(pool_units):
        q(pool_array, 0x20 + n * 8, addr(b))

    def stat(receiver, stat_id, *args):
        if receiver == addr(source_unit) and stat_id == 62:
            events.append(('source_taunt', seed()))
            return state['taunt']
        if receiver == addr(target) and stat_id == 42:
            events.append(('counter_rating', seed()))
            return state['rating']
        errors.append(('Unexpected stat lookup', receiver, stat_id))
        return 0.0
    def stealth(value, *args):
        return value < 0 and not approximately(value, 0)
    def stun(*args):
        events.append(('stun', seed()))
        return int(state['stunned'])
    def valid_targets(*args):
        events.append(('qualified_pool', seed()))
        return addr(pool_list)
    def any_targets(*args):
        return int(state['pool_count'] > 0)
    def append_target(receiver, selected, *args):
        events.append(('append_target', pool_ids[selected], seed()))
        return 0

    # FSM/queued-target fixtures use ordinary native List<T> layouts.
    main_list, main_array, enemy_list, enemy_array, units_controller = [buf(n) for n in (0x40, 0x100, 0x40, 0x100, 0xc0)]
    q(main_list, 0x10, addr(main_array))
    q(enemy_list, 0x10, addr(enemy_array))
    write_i(main_array, 0x18, 12)
    write_i(enemy_array, 0x18, 12)
    q(context, 0x20, addr(units_controller))
    q(units_controller, 0x98, addr(main_list))
    rows = []
    identities = {}
    arrays = {}
    for n in range(8):
        u, counts, buckets, entries, queue, items = [buf(z) for z in (0x280, 0x60, 0x60, 0x100, 0x40, 0x100)]
        q(u, 0x88, addr(context))
        q(u, 0xe8, addr(metadata))
        q(u, 0x158, addr(counts))
        q(counts, 0x10, addr(buckets))
        q(counts, 0x18, addr(entries))
        write_i(buckets, 0x18, 8)
        write_i(entries, 0x18, 8)
        q(u, 0x150, addr(queue))
        q(queue, 0x10, addr(items))
        write_i(items, 0x18, 12)
        q(main_array, 0x20 + n * 8, addr(u))
        identities[addr(u)] = n
        arrays[addr(items)] = (items, 8)
        arrays[addr(buckets)] = (buckets, 4)
        arrays[addr(entries)] = (entries, 24)
        rows.append(dict(unit=u, counts=counts, queue=queue, items=items))
    iface = buf(0x20)
    q(iface, 8, addr(metadata))
    def reset_timer(*args):
        events.append(('timer_reset', bool(fsm[0xa1][0])))
        return 0
    def reset_bonus(receiver, *args):
        n = identities[receiver]
        r = rows[n]
        events.append(('prepare', n, i32(r['unit'], 0x138), i32(r['unit'], 0x13c), i32(r['unit'], 0x250)))
        native['reset_bonus'](receiver, None)
        return 0
    def getter(slot, metadata_value, receiver, *args):
        if (slot or 0) & 0xffffffff != 9:
            errors.append(('Unexpected module getter', slot))
        events.append(('enemy_units',))
        return addr(enemy_list)
    def process_unit(receiver, *args):
        n = identities[receiver]
        state['processing'] = n
        events.append(('process', n))
        native['unit_process'](receiver, None)
        return 0
    def allocate(*args):
        return addr(buf(0x40))
    def copy_list(receiver, original, *args):
        n = state['processing']
        r = rows[n]
        count = i32(r['queue'], 0x18)
        copied = buf(0x100)
        q(copied, 0, addr(metadata))
        write_i(copied, 0x18, 12)
        c.memmove(addr(copied) + 0x20, addr(r['items']) + 0x20, count * 8)
        c.c_uint64.from_address(receiver + 0x10).value = addr(copied)
        c.c_int32.from_address(receiver + 0x18).value = count
        c.c_int32.from_address(receiver + 0x1c).value = 0
        return 0
    def lookup_interface(*args):
        return addr(iface)
    def view_attack(view, owner, *args):
        events.append(('view_attack', identities[owner]))
        return 0
    def bonus_move(owner, selected, ally, *args):
        events.append(('bonus_move', identities[owner], identities[selected], ally or 0))
        if state.get('append_during_bonus'):
            # Reentrant observers may append to the original queue. Native
            # processes its initial copy, then clears even these late adds.
            row = rows[identities[owner]]
            count = i32(row['queue'], 0x18)
            q(row['items'], 0x20 + count * 8, selected)
            write_i(row['queue'], 0x18, count + 1)
            write_i(row['queue'], 0x1c, i32(row['queue'], 0x1c) + 1)
        return 0
    def clear_array(receiver, start, count, *args):
        array, width = arrays[receiver]
        c.memset(addr(array) + 0x20 + (start or 0) * width, 0, (count or 0) * width)
        return 0
    def evaluate(*args):
        events.append(('evaluate', bool(fsm[0xa1][0])))
        return 0
    q(iface, 0, callback(view_attack))
    hook_fns = {
        0x360fd0: stub, 0x35cec0: stub, 0x3527c0: stub,
        0x355a40: error, 0x355a50: error, 0x355a30: error, 0x3b9d030: error,
        0x1c3ee20: (stat, c.c_float, [c.c_void_p, c.c_ubyte, c.c_void_p, c.c_void_p, c.c_void_p]),
        0x133fc40: (stealth, c.c_bool, [c.c_float, c.c_void_p]),
        0x1aeac90: stun, 0x1c32bf0: valid_targets, 0x2baefb0: any_targets,
        0xd070: append_target, 0x19b8170: reset_timer, 0x1c49dc0: reset_bonus,
        0x83c0: getter, 0x1c49e60: process_unit, 0x19b8340: evaluate,
        0x3a87d0: allocate, 0x37afc60: copy_list, 0x352c20: lookup_interface,
        0x1c470e0: bonus_move, 0x3ba3b60: clear_array,
    }
    hooks = {key: 0x5000 + n * 0x20 for n, key in enumerate(hook_fns)}
    rip_slots = {}
    def relocate(rva, size, destination, final=None):
        body = bytearray(pe.get_data(rva, size))
        for instruction in cs.disasm(body, rva):
            local = destination + instruction.address - rva
            if instruction.mnemonic.startswith(('j', 'call')) and instruction.operands and instruction.operands[0].type == capstone.CS_OP_IMM:
                target_rva = instruction.operands[0].imm
                if not rva <= target_rva < rva + size:
                    if target_rva == 0xcaf340:
                        target_offset = 0x800
                    elif final is not None and target_rva == rva + size:
                        target_offset = final
                    elif target_rva in hooks:
                        target_offset = hooks[target_rva]
                    elif 0x1c49c7b <= target_rva <= 0x1c49c87:
                        target_offset = 0x700
                    else:
                        raise AssertionError(f'Unmapped source branch {instruction.address:x}->{target_rva:x}')
                    displacement = target_offset - local - instruction.size
                    if instruction.imm_size == 1 and -128 <= displacement < 128:
                        struct.pack_into('<b', body, instruction.address - rva + instruction.imm_offset, displacement)
                    elif instruction.imm_size == 4:
                        struct.pack_into('<i', body, instruction.address - rva + instruction.imm_offset, displacement)
                    else:
                        raise AssertionError(f'External short branch cannot be relocated: {instruction.address:x}')
            for op in instruction.operands:
                if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                    original = instruction.address + instruction.size + op.mem.disp
                    if original not in rip_slots:
                        offset = 0x8000 + len(rip_slots) * 0x10
                        rip_slots[original] = offset
                        raw = (bytes([1]) if op.size == 1 else pe.get_data(original, 4)
                               if op.size == 4 else struct.pack('<Q', addr(metadata)))
                        c.memmove(memory + offset, raw, len(raw))
                    struct.pack_into('<i', body, instruction.address - rva + instruction.disp_offset,
                                     rip_slots[original] - local - instruction.size)
        return bytes(body)
    try:
        prefix = bytes.fromhex('5355574155415641574881ece8000000488bf9488bea4533ed44888424d8000000')
        suffix = bytes.fromhex('4881c4e8000000415f415e415d5f5d5bc3')
        size = 0x1c499dd - 0x1c497d6
        finish = len(prefix) + size
        gate = prefix + relocate(0x1c497d6, size, len(prefix), finish) + suffix
        c.memmove(memory, gate, len(gate))
        # Error trampoline restores the local wrapper's frame before return.
        trap = b'\x48\xb8' + struct.pack('<Q', callback(error)) + b'\xff\xd0\xe9'
        trap += struct.pack('<i', finish - (0x700 + len(trap) + 4))
        c.memmove(memory + 0x700, trap, len(trap))
        c.memmove(memory + 0x800, pe.get_data(0xcaf340, 0xec), 0xec)
        for name, rva, size, offset in (
            ('fsm', 0x19b1f70, 0x38f, 0x1000),
            ('reset_bonus', 0x1c49dc0, 0x90, 0x1600),
            ('unit_process', 0x1c49e60, 0x2f8, 0x1800),
        ):
            code = relocate(rva, size, offset)
            c.memmove(memory + offset, code, len(code))
            native[name] = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(memory + offset)
        for source_rva, fn in hook_fns.items():
            pointer = callback(*fn) if isinstance(fn, tuple) else callback(fn)
            thunk = b'\x48\xb8' + struct.pack('<Q', pointer) + b'\xff\xe0'
            c.memmove(memory + hooks[source_rva], thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x7000, 0x20, c.byref(old)):
            raise OSError('Local verifier protection failed')
        native_gate = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_uint)(memory)
        rng = random.Random(98174)
        class Unit:
            def __init__(self, name, alive=True, fled=False, taunt=0, stunned=False):
                self.id, self.alive, self.fled = name, alive, fled
                self.effects = []
                self.tags = {'paralysis_debuff'} if stunned else set()
                self.taunt = taunt
            def stat(self, key):
                assert key == 59
                return self.taunt
        gate_cases = 0
        coverage = dict(eligible=0, zeroRatingDraws=0, emptyPools=0,
                        singleTargetDraws=0, appendedTargets=0,
                        recentUnitResetSkips=0, reentrantQueueCases=0)
        for gate_cases in range(1, 20001):
            external_seed = rng.randrange(-(1 << 63), 1 << 63)
            py = JavaRandom(external_seed)
            q(random_obj, 0x10, py.seed)
            window, can_counter, actor = (bool(rng.randrange(2)) for _ in range(3))
            alive, fled, is_stunned = (bool(rng.randrange(2)) for _ in range(3))
            taunt = f32(rng.choice((-1, -1e-9, 0, 1, 2)))
            rating = f32(rng.choice((0, .01, .25, .5, .99, 1, 2)))
            # Mix unconstrained gate fuzzing with deliberately admitted
            # inputs, so later RNG/pool/append branches get broad exercise.
            if gate_cases % 3 == 0:
                window = can_counter = actor = alive = True
                fled = is_stunned = False
                taunt = f32(rng.choice((0, 1, 2)))
            count = rng.randrange(7)
            state.update(taunt=taunt, rating=rating, stunned=is_stunned, pool_count=count)
            write_i(target, 0xc0, 10 if alive else 0)
            target[0x1e8] = int(fled)
            fsm[0xa1] = int(window)
            q(context, 0x248, addr(source_unit) if actor else addr(target))
            write_i(pool_list, 0x18, count)
            expected = [('source_taunt', py.seed)]
            if window and alive:
                expected.append(('stun', py.seed))
            if eligible(window=window, can_counter=can_counter, actor='source' if actor else 'other',
                        source=Unit('source', taunt=taunt), target=Unit('target', alive, fled, stunned=is_stunned)):
                coverage['eligible'] += 1
                coverage['zeroRatingDraws'] += int(rating == 0)
                roll = py.next_int(100)
                expected.append(('counter_rating', py.seed))
                if passed(rating, roll):
                    expected.append(('qualified_pool', py.seed))
                    coverage['emptyPools'] += int(count == 0)
                    if count:
                        coverage['singleTargetDraws'] += int(count == 1)
                        coverage['appendedTargets'] += 1
                        picked = py.next_int(count)
                        expected.append(('append_target', picked, py.seed))
            events.clear()
            native_gate(addr(target), addr(source_unit), int(can_counter))
            if errors:
                raise AssertionError(errors)
            assert (events, seed()) == (expected, py.seed), (gate_cases, events, expected, seed(), py.seed)

        fsm_cases = 0
        for fsm_cases in range(1, 3001):
            count = rng.randrange(1, 9)
            enemy_order = rng.sample(range(count), rng.randrange(count + 1))
            write_i(main_list, 0x18, count)
            write_i(main_list, 0x1c, rng.randrange(20))
            write_i(enemy_list, 0x18, len(enemy_order))
            write_i(enemy_list, 0x1c, rng.randrange(20))
            for n, which in enumerate(enemy_order):
                q(enemy_array, 0x20 + n * 8, addr(rows[which]['unit']))
            q(context, 0x248, addr(rows[0]['unit']))
            fsm[0xa1] = 1
            state['append_during_bonus'] = bool(rng.randrange(2))
            coverage['reentrantQueueCases'] += int(state['append_during_bonus'])
            expected = [('timer_reset', False)]
            original = []
            for n, row in enumerate(rows[:count]):
                u, counts, queue, items = (row[key] for key in ('unit', 'counts', 'queue', 'items'))
                recent = bool(rng.randrange(2))
                coverage['recentUnitResetSkips'] += int(recent)
                u[0x1eb] = int(recent)
                actions, maximum, move = (rng.randrange(9) for _ in range(3))
                for offset, value in ((0x138, actions), (0x13c, maximum), (0x250, move)):
                    write_i(u, offset, value)
                dict_count, dict_version = rng.randrange(4), rng.randrange(50)
                write_i(counts, 0x20, dict_count)
                write_i(counts, 0x2c, dict_version)
                targets = [rng.randrange(count) for _ in range(rng.randrange(5))]
                version = rng.randrange(50)
                write_i(queue, 0x18, len(targets))
                write_i(queue, 0x1c, version)
                for ix, target_id in enumerate(targets):
                    q(items, 0x20 + ix * 8, addr(rows[target_id]['unit']))
                q(u, 0x260, addr(rows[(n + 1) % count]['unit']))
                original.append((recent, actions, maximum, move, dict_count, dict_version, targets, version))
                if not recent:
                    expected.append(('prepare', n, 0, 0, 0))
            expected.append(('enemy_units',))
            for n in enemy_order:
                expected.append(('process', n))
                for target_id in original[n][6]:
                    expected.extend([('view_attack', n), ('bonus_move', n, target_id, addr(rows[(n + 1) % count]['unit']))])
            expected.append(('evaluate', False))
            events.clear()
            native['fsm'](addr(fsm), None)
            if errors:
                raise AssertionError(errors)
            assert events == expected, (fsm_cases, events, expected)
            for n, row in enumerate(rows[:count]):
                recent, actions, maximum, move, dc, dv, targets, version = original[n]
                actual = tuple(i32(row['unit'], at) for at in (0x138, 0x13c, 0x250))
                assert actual == ((actions, maximum, move) if recent else (0, 0, 0))
                assert i32(row['counts'], 0x20) == (dc if recent else 0)
                assert i32(row['counts'], 0x2c) == (dv if recent else dv + 1)
                assert i32(row['queue'], 0x18) == (0 if n in enemy_order else len(targets))
                additions = len(targets) if state['append_during_bonus'] and n in enemy_order else 0
                assert i32(row['queue'], 0x1c) == version + int(n in enemy_order) + additions
                if n in enemy_order:
                    assert not any(row['items'][0x20:0x20 + (len(targets) + additions) * 8])
        print(json.dumps(dict(gateCases=gate_cases, fsmCases=fsm_cases, mismatches=0,
            sourceSha256=digest, gameProcessAccess=False, coverage=coverage,
            scope='Original counter gate, inline nextInt100, native nextInt(pool size), target append; full counter FSM, bonus dictionary reset and per-unit target-list snapshot/iteration/clear. Controlled stats/stealth/stun/qualified pools, collection allocation, view/timer/evaluator and bonus-move observers. No actual counter ability execution, account or server progress.')))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
