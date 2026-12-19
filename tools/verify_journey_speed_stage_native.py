"""Source-hash-checked original State30 wrapper comparison, Windows x64.

The original full ProcessUnitSpeed is executed with controlled evaluator,
clock selector, interfaces and dummy lists. Not a whole battle or game action.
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
from journey_lifecycle import TurnMachine
import journey_speed_stage as stage


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    digest = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit('Native source differs; original wrapper was not executed')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    k = c.WinDLL('kernel32', use_last_error=True)
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x8000, 0x3000, 4)
    if not memory:
        raise OSError('Local native comparison allocation failed')
    buffers, callbacks, errors, events = [], [], [], []
    current, native = {}, {}
    def buf(size):
        b = c.create_string_buffer(size)
        buffers.append(b)
        return b
    def addr(b):
        return c.addressof(b)
    def q(b, offset, value):
        struct.pack_into('<Q', b, offset, value)
    def qi(b, offset):
        return struct.unpack_from('<Q', b, offset)[0]
    def put_i(b, offset, value):
        struct.pack_into('<i', b, offset, value)
    def get_i(b, offset):
        return struct.unpack_from('<i', b, offset)[0]
    def callback(fn):
        def checked(*args):
            try:
                return fn(*args)
            except Exception as error:
                errors.append(repr(error))
                return 0
        cb = c.WINFUNCTYPE(c.c_uint64, *([c.c_void_p] * 5))(checked)
        callbacks.append(cb)
        return c.cast(cb, c.c_void_p).value
    metadata = buf(0x200)
    q(metadata, 0, addr(metadata))
    q(metadata, 0x20, addr(metadata))
    metadata[0x135] = 1
    machine, context, units_controller, player_list, player_array = [buf(z) for z in (0x120, 0x300, 0xc0, 0x40, 0x100)]
    ordered_list, ordered_array, iface = [buf(z) for z in (0x40, 0x100, 0x20)]
    previous = buf(0x280)
    units = [buf(0x280) for _ in range(8)]
    ids = {addr(u): f'u{n}' for n, u in enumerate(units)}
    ids[addr(previous)] = 'previous'
    ids[0] = None
    q(machine, 0x78, addr(context))
    q(context, 0x20, addr(units_controller))
    q(units_controller, 0x88, addr(player_list))
    q(player_list, 0x10, addr(player_array))
    put_i(player_array, 0x18, 12)
    q(ordered_list, 0x10, addr(ordered_array))
    put_i(ordered_array, 0x18, 12)
    for field in (0x230, 0x188, 0x208, 0xa8, 0xb0, 0x1b0):
        q(context, field, addr(metadata))
    for n, u in enumerate(units):
        q(player_array, 0x20 + n * 8, addr(u))
        q(u, 0xe8, addr(metadata))
    def selected():
        return ids[qi(context, 0x248)]
    def ordered():
        count = get_i(ordered_list, 0x18)
        return [ids[qi(ordered_array, 0x20 + n * 8)] for n in range(count)]
    def noop(*args):
        return 0
    def fail(*args):
        errors.append('Unexpected native error path')
        return 0
    def evaluate(*args):
        events.append(('evaluate', selected(), ordered() if qi(machine, 0xc8) else []))
        put_i(machine, 0x84, current['evaluated_status'])
        return 0
    def allocate(*args):
        return addr(ordered_list)
    def list_ctor(*args):
        put_i(ordered_list, 0x18, 0)
        put_i(ordered_list, 0x1c, 0)
        return 0
    def clear_array(receiver, start, count, *args):
        if receiver != addr(ordered_array):
            errors.append('Unexpected native array clear')
        c.memset(addr(ordered_array) + 0x20 + (start or 0) * 8, 0, (count or 0) * 8)
        return 0
    def process_speed(receiver, order_ptr, *args):
        events.append(('select', ordered(), selected()))
        if receiver != addr(units_controller) or order_ptr != addr(ordered_list):
            errors.append('Unexpected native clock selection arguments')
        put_i(ordered_list, 0x18, len(current['order']))
        for n, which in enumerate(current['order']):
            q(ordered_array, 0x20 + n * 8, addr(units[which]))
        chosen = current['selected']
        return 0 if chosen is None else addr(units[chosen])
    def feature_lock(*args):
        return int(current['locked'])
    def get_owner(slot, info, receiver, *args):
        slot = (slot or 0) & 0xffffffff
        if slot == 12:
            return current['owner']
        if slot == 24:
            return 0
        errors.append(('Unknown native getter slot', slot))
        return 0
    def set_turn_order(view, order_ptr, *args):
        events.append(('view', ordered(), selected()))
        native['noop']()
        return 0
    q(iface, 0, callback(set_turn_order))
    q(iface, 8, addr(metadata))
    def interface_method(*args):
        return addr(iface)
    def event(slot, info, dispatcher, event_id, *args):
        events.append(('event', (event_id or 0) & 0xffffffff, selected()))
        native['noop']()
        return 0
    def void_interface(slot, info, receiver, *args):
        slot = (slot or 0) & 0xffffffff
        if slot == 17:
            events.append(('message', selected(), selected()))
        elif slot == 36:
            events.append(('domain', selected()))
        else:
            errors.append(('Unknown native void interface slot', slot))
        native['noop']()
        return 0
    def request(receiver, state_id, *args):
        state_id = (state_id or 0) & 0xffffffff
        events.append(('request', state_id, selected()))
        put_i(machine, 0x100, state_id)
        return 0
    functions = {0x360fd0: noop, 0x3527c0: noop, 0x355a40: fail,
                 0x355a50: fail, 0x355a30: fail, 0x3b9d030: fail,
                 0x19b8340: evaluate, 0x3a87d0: allocate,
                 0x2dac700: list_ctor, 0x3ba3b60: clear_array,
                 0x1d82620: process_speed, 0x12ddff0: feature_lock,
                 0x83c0: get_owner, 0x352c20: interface_method,
                 0xa000: event, 0x5650: void_interface, 0x19a98b0: request}
    hooks = {target: 0x3000 + n * 0x20 for n, target in enumerate(functions)}
    rip = {}
    try:
        rva, size = 0x19b0a10, 0x648
        body = bytearray(pe.get_data(rva, size))
        for ins in cs.disasm(body, rva):
            local = ins.address - rva
            if ins.mnemonic in ('call', 'jmp') and ins.operands[0].type == capstone.CS_OP_IMM:
                target = ins.operands[0].imm
                if not rva <= target < rva + size:
                    if target not in hooks:
                        raise AssertionError(f'Unmapped original callee {target:x}')
                    struct.pack_into('<i', body, local + ins.imm_offset,
                                     hooks[target] - local - ins.size)
            for op in ins.operands:
                if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                    original = ins.address + ins.size + op.mem.disp
                    if original not in rip:
                        rip[original] = 0x6000 + len(rip) * 0x10
                        value = 1 if op.size == 1 else addr(metadata)
                        c.memmove(memory + rip[original], struct.pack('<Q', value), 8)
                    struct.pack_into('<i', body, local + ins.disp_offset,
                                     rip[original] - local - ins.size)
        c.memmove(memory, bytes(body), len(body))
        # Exact shared no-op body used by NoOpBattleView, NoOpGameEventDispatch,
        # BattleSpotlightNoOpController.PlaceSpotlight and simulation Notify.
        c.memmove(memory + 0x2000, pe.get_data(0xbbb6a0, 3), 3)
        native['noop'] = c.WINFUNCTYPE(None)(memory + 0x2000)
        for target, fn in functions.items():
            code = b'\x48\xb8' + struct.pack('<Q', callback(fn)) + b'\xff\xe0'
            c.memmove(memory + hooks[target], code, len(code))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x5000, 0x20, c.byref(old)):
            raise OSError('Local native comparison protection failed')
        run = c.WINFUNCTYPE(None, c.c_void_p)(memory)
        rng = random.Random(700321)
        totals = dict(normal=0, resolution=0, nullSelection=0, forcedDefeat=0,
                      noPreviousOrder=0, turnOrderFeatureLocked=0)
        for case in range(10000):
            count = rng.randrange(9)
            statuses = [rng.randrange(6), rng.randrange(6)]
            current.update(evaluated_status=statuses[1], locked=bool(rng.randrange(2)),
                           selected=rng.choice([None] + list(range(8))),
                           owner=rng.randrange(2), order=rng.sample(range(8), rng.randrange(9)))
            had_order = bool(rng.randrange(2))
            old_order = rng.sample(range(8), rng.randrange(9)) if had_order else []
            version = rng.choice((rng.randrange(50), 2147483647, -2147483648))
            put_i(player_list, 0x18, count)
            put_i(player_list, 0x1c, rng.randrange(50))
            q(context, 0x248, addr(previous))
            q(machine, 0xc8, addr(ordered_list) if had_order else 0)
            put_i(ordered_list, 0x18, len(old_order))
            put_i(ordered_list, 0x1c, version)
            for n, which in enumerate(old_order):
                q(ordered_array, 0x20 + n * 8, addr(units[which]))
            put_i(machine, 0x84, statuses[0])
            put_i(machine, 0x100, 0)
            players = []
            for n, u in enumerate(units):
                hp = rng.choice((-1, 0, 1, 50))
                fled = bool(rng.randrange(2))
                put_i(u, 0xc0, hp)
                u[0x1e8] = int(fled)
                if n < count:
                    players.append(stage.SpeedStageUnit(f'u{n}', hp, fled, 0))
            expected_events = []
            m = TurnMachine('previous', status=statuses[0])
            order = stage.NativeTurnOrder([f'u{x}' for x in old_order] if had_order else None, version)
            profile = stage.SpeedStageProfile('NoOpBattleView', 'NoOpGameEventDispatch',
                'BattleDomainSimulationController', 'BattleControllerCombatTypeCharacterModule',
                'BattleSpotlightNoOpController', 'GameObjectHeadless', True, current['locked'], False)
            def py_evaluate(machine):
                expected_events.append(('evaluate', machine.current_unit, list(order.items or [])))
                machine.status = current['evaluated_status']
            def py_select(items):
                expected_events.append(('select', list(items), m.current_unit))
                items.extend(f'u{x}' for x in current['order'])
                n = current['selected']
                return None if n is None else stage.SpeedStageUnit(f'u{n}', 1, False, current['owner'])
            def py_request(machine, state_id):
                expected_events.append(('request', state_id, machine.current_unit))
                machine.next_state = state_id
            result = stage.process_unit_speed(profile, m, players, order, evaluate=py_evaluate,
                process_speed=py_select,
                set_turn_order=lambda rows: expected_events.append(('view', list(rows), m.current_unit)),
                send_game_event=lambda event_id: expected_events.append(('event', event_id, m.current_unit)),
                show_current_messaging=lambda u: expected_events.append(('message', u.id, m.current_unit)),
                notify_speed_processed=lambda: expected_events.append(('domain', m.current_unit)),
                request_state=py_request)
            events.clear()
            run(addr(machine))
            if errors:
                raise AssertionError(errors)
            assert events == expected_events, (case, events, expected_events)
            assert (get_i(machine, 0x84), selected(), get_i(machine, 0x100)) == (m.status, m.current_unit, m.next_state)
            if order.items is not None:
                assert ordered() == order.items
                assert get_i(ordered_list, 0x1c) == order.version
            else:
                assert qi(machine, 0xc8) == 0
            totals['resolution' if result['resolution'] else 'normal'] += 1
            totals['nullSelection'] += int(not result['resolution'] and current['selected'] is None)
            totals['forcedDefeat'] += int(not any(u.health > 0 and not u.fled for u in players) and statuses[1] == 1)
            totals['noPreviousOrder'] += int(not had_order)
            totals['turnOrderFeatureLocked'] += int(current['locked'])
        print(json.dumps(dict(cases=10000, mismatches=0, coverage=totals,
            sourceSha256=digest, gameProcessAccess=False,
            scope='Original full State30 ProcessUnitSpeed wrapper with controlled functional evaluator/clock selector, feature lock, owner and interface dispatch; exact native no-op bodies executed. Verifies gates, list/current-unit writes, presentation/domain notification and continuation order, not full clock calculation, evaluator mechanics, timers, turns, encounters or server outcomes.')))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
