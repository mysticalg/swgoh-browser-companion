"""Compare complete native death callback functions using local dummy objects.

No game process, account calls or synthetic battle outcomes. This exercises
callbacks at supplied FSM boundaries, not the unresolved PlayDeath scheduler.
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
import journey_death_callbacks as model


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    expected_hash = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected_hash:
        raise SystemExit('Native source build differs; no original code executed')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    def instruction(rva):
        return next(cs.disasm(pe.get_data(rva, 15), rva))
    def reference(rva, encoded):
        i = instruction(rva)
        op = i.operands[-1]
        assert op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP
        slot = i.address + i.size + op.mem.disp
        assert struct.unpack('<Q', pe.get_data(slot, 8))[0] == encoded
    def call(rva, target):
        i = instruction(rva)
        assert i.mnemonic == 'call' and i.operands[0].imm == target
    # Source initialization order: statistics subscribe before priority.
    call(0x19ae0c0, 0x1c2f1f0)
    call(0x19ae0e6, 0x172e200)
    reference(0x1c2f3df, 0x600023fb)  # StatController.UnitDied token60011FE.
    call(0x1c2f409, 0x1d7d360)
    reference(0x172e7e8, 0x60001267)  # Priority.OnUnitDied.
    call(0x172e812, 0x1d7d360)
    reference(0x1d7f02b, 0x600028d3)  # Units.OnUnitDied.
    call(0x1d7f046, 0x1c3d020)
    assert pe.get_data(0xc4f200, 3) == bytes.fromhex('32c0c3')  # Headless suppress=false.

    k = c.WinDLL('kernel32', use_last_error=True)
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x8000, 0x3000, 4)
    if not memory:
        raise OSError('Local verifier allocation failed')
    refs = []
    buffers = []
    callbacks = []
    def buf(size):
        value = c.create_string_buffer(size)
        buffers.append(value)
        return value
    def address(value):
        return c.addressof(value)
    def q(value, offset, pointer):
        struct.pack_into('<Q', value, offset, pointer)
    def read_i(value, offset):
        return struct.unpack_from('<i', value, offset)[0]
    def make_callback(fn):
        def checked(*args):
            try:
                return fn(*args)
            except Exception as error:
                errors.append(repr(error))
                return 0
        callback = c.WINFUNCTYPE(c.c_uint64, *([c.c_void_p] * 5))(checked)
        callbacks.append(callback)
        return c.cast(callback, c.c_void_p).value

    unit, context, module, definition, unit_do = [buf(n) for n in (0x280, 0x300, 0x40, 0x190, 0x80)]
    component, go, headless, stats, tracking, dictionary, entries, row = [buf(n) for n in (0x40, 0x30, 0x50, 0x90, 0x50, 0x40, 0x70, 0x40)]
    start_delegate, finish_delegate, metadata = [buf(n) for n in (0x50, 0x50, 0x200)]
    # Generic metadata paths are controlled; no method reads original pointers.
    q(metadata, 0x20, address(metadata))
    q(metadata, 0xc0, address(metadata))
    q(metadata, 0x108, address(metadata))
    q(metadata, 0x110, address(metadata))
    q(unit, 0x88, address(context))
    q(unit, 0x98, address(unit_do))
    q(unit_do, 0x40, address(definition))
    q(unit, 0xe8, address(module))
    q(unit, 0x1e0, address(component))
    q(component, 0x20, address(component))
    q(unit, 0x1d8, address(go))
    q(unit, 0x20, address(start_delegate))
    q(unit, 0x18, address(finish_delegate))
    q(context, 0x188, address(metadata))
    q(context, 0x208, address(metadata))
    q(context, 0x20, address(metadata))
    q(context, 0x68, address(tracking))
    q(context, 0x70, address(metadata))
    q(headless, 0x28, address(unit))
    q(stats, 0x68, address(context))
    q(stats, 0x30, address(dictionary))
    q(dictionary, 0x18, address(entries))
    struct.pack_into('<i', entries, 0x18, 1)
    q(entries, 0x30, address(row))
    current = {}
    events, errors = [], []
    native = {}
    def stub(*args):
        return 0
    def failed(*args):
        errors.append('Unexpected original native error path')
        return 0
    def query(slot, info, receiver, unused, rest):
        slot = (slot or 0) & 0xffffffff
        if slot == 12 and receiver == address(module):
            return current['owner']
        if slot == 5 and receiver == address(component):
            return 0  # Native HeadlessUnitComponent.SuppressDeathSequence.
        errors.append(('Unexpected native getter', slot, receiver))
        return 0
    def void_call(slot, info, receiver, unused, rest):
        slot = (slot or 0) & 0xffffffff
        if slot == 7 and receiver == address(module):
            return 0  # Verified PvE OnDie routes to NoOpBattleView.
        if receiver == address(unit) and slot in (2, 3, 9):
            native[{2: 'idle', 3: 'finish', 9: 'unload'}[slot]](address(unit), None)
            return 0
        errors.append(('Unexpected native void interface', slot, receiver))
        return 0
    def deactivate(slot, info, receiver, active, rest):
        if (slot or 0) & 0xffffffff != 13 or receiver != address(go):
            errors.append('Unexpected native GO interface')
        # Actual GameObjectHeadless.SetActive(false) writes before subscriber.
        c.c_ubyte.from_address(receiver + 0x18).value = (active or 0) & 255
        return 0
    def own(*args):
        events.append(('own', read_i(headless, 0x30), bool(go[0x18][0])))
        return 0
    def fsm(*args):
        events.append(('fsm',))
        return 0
    def evaluate(*args):
        events.append(('idle',))
        return 0
    def started(*args):
        native['stats'](address(stats), address(unit))
        events.append(('grouped', read_i(row, 0x20), bool(go[0x18][0])))
        return 0
    def dictionary_find(*args):
        return 0 if current['has_entry'] else 0xffffffffffffffff
    def allocate(*args):
        c.memset(address(row), 0, len(row))
        return address(row)
    hooks = {
        0x360fd0: stub, 0x35cec0: stub, 0x355a40: failed, 0x355a50: failed,
        0x83c0: query, 0x5650: void_call, 0xa000: stub, 0xa660: stub,
        0xa220: deactivate, 0x1c511f0: own, 0x1c52fb0: own,
        0x1c4b0d0: failed, 0x19b8340: evaluate, 0x1d7faf0: failed,
        0x33e57f0: dictionary_find, 0x3a87d0: allocate, 0x3403bf0: stub,
    }
    for offset, fn in ((0x18, started),):
        q(start_delegate, offset, make_callback(fn))
    q(finish_delegate, 0x18, make_callback(fsm))
    hook_offsets = {target: 0x2000 + i * 0x20 for i, target in enumerate(hooks)}
    methods = {'start': (0x1c504f0, 0x241, 0),
               'finish': (0x1c50310, 0x17e, 0x400),
               'headless_finish': (0x1048bd0, 0x90, 0x800),
               'idle': (0x1c502e0, 0x29, 0xa00),
               'unload': (0x1c50490, 0x50, 0xb00),
               'stats': (0x1c30900, 0x1b6, 0xc00),
               'record_deaths': (0x1c31b80, 0x16, 0xe00)}
    rip_slots = {}
    try:
        for name, (rva, size, offset) in methods.items():
            code = bytearray(pe.get_data(rva, size))
            for i in cs.disasm(code, rva):
                local = offset + i.address - rva
                if i.mnemonic in ('call', 'jmp') and i.operands[0].type == capstone.CS_OP_IMM:
                    target = i.operands[0].imm
                    if not rva <= target < rva + size:
                        if target not in hook_offsets:
                            raise AssertionError(f'Unmapped original callee {target:x}')
                        struct.pack_into('<i', code, i.address - rva + i.imm_offset,
                                         hook_offsets[target] - local - i.size)
                for op in i.operands:
                    if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                        target = i.address + i.size + op.mem.disp
                        if target not in rip_slots:
                            rip_slots[target] = 0x4000 + len(rip_slots) * 0x10
                            payload = 1 if op.size == 1 else address(metadata)
                            c.memmove(memory + rip_slots[target], struct.pack('<Q', payload), 8)
                        struct.pack_into('<i', code, i.address - rva + i.disp_offset,
                                         rip_slots[target] - local - i.size)
            c.memmove(memory + offset, bytes(code), len(code))
        for target, fn in hooks.items():
            thunk = b'\x48\xb8' + struct.pack('<Q', make_callback(fn)) + b'\xff\xe0'
            c.memmove(memory + hook_offsets[target], thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x3000, 0x20, c.byref(old)):
            raise OSError('Local verifier code protection failed')
        for name, (rva, size, offset) in methods.items():
            native[name] = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(memory + offset)
        rng = random.Random(77264)
        count = 0
        mode = model.CallbackMode(1, 'BattleUnitControllerPvePlayerModule',
                                  'BattleUnitControllerPveOpponentModule', 1,
                                  'NoOpBattleView', 'HeadlessUnitComponent', 'GameObjectHeadless')
        for count in range(1, 10001):
            current['owner'] = rng.randrange(2)
            current['has_entry'] = bool(rng.randrange(2))
            active, killer = bool(rng.randrange(2)), bool(rng.randrange(2))
            death_count, turn_deaths = rng.randint(-2147483648, 2147483647), rng.randint(-2147483648, 2147483647)
            struct.pack_into('<i', row, 0x20, death_count)
            struct.pack_into('<i', tracking, 0x20, turn_deaths)
            struct.pack_into('<i', headless, 0x30, 1)
            struct.pack_into('<B', go, 0x18, active)
            q(unit, 0xc8, address(unit) if killer else 0)
            expected_events = []
            u = model.UnitCallbacks('unit', current['owner'], False, False, active)
            expected_stats = model.DeathStatistics(turn_deaths,
                {'unit': death_count} if current['has_entry'] else {})
            def record_stats(v):
                expected_stats.unit_died(v)
            model.death_started(mode, u, record_statistics=record_stats,
                grouped_conditions=lambda v: expected_events.append(('grouped', expected_stats.unit_deaths.get('unit', death_count), v.active)))
            model.death_finished(mode, u,
                own_death=lambda v: expected_events.append(('own', v.headless_state, v.active)),
                fsm_finished=lambda v: expected_events.append(('fsm',)),
                evaluate_idle=lambda v: expected_events.append(('idle',)))
            events.clear()
            native['start'](address(unit), None)
            native['headless_finish'](address(headless), None)
            if errors:
                raise AssertionError(errors)
            assert events == expected_events, (count, events, expected_events)
            assert read_i(tracking, 0x20) == expected_stats.current_enemy_deaths_per_turn
            assert read_i(row, 0x20) == expected_stats.unit_deaths.get('unit', death_count)
            assert read_i(headless, 0x30) == u.headless_state
            assert bool(go[0x18][0]) == u.active
            previous_max = rng.randint(-2147483648, 2147483647)
            struct.pack_into('<i', tracking, 0x10, previous_max)
            expected_stats.most_enemy_deaths_per_turn = previous_max
            native['record_deaths'](address(tracking), None)
            expected_stats.turn_started()
            assert read_i(tracking, 0x20) == expected_stats.current_enemy_deaths_per_turn
            assert read_i(tracking, 0x10) == expected_stats.most_enemy_deaths_per_turn
        print(json.dumps(dict(cases=count, mismatches=0, sourceSha256=expected_hash,
            scope='Original full UnitDeathStarted/Finished, Headless.OnDeathFinished, UnitSetToIdleState, non-summoned UnloadSummonIfApplicable, StatController.UnitDied and previous-turn deaths max/reset; controlled generic dispatch, dictionary and functional observers. Supplied callback boundaries, not PlayDeath scheduling, turns, full death reactions, stage completion or server quest progress.',
            sourceBindingsVerified=4, gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
