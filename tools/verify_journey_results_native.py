"""Original local record/statistics methods in isolated executable memory.

No game process or account access. Native owner queries and pre-existing
dictionary rows are controlled fixtures. Actual dictionary insertion, full
category traversal, streak handling, result transport and server outcomes
are excluded. The original record domain/subscriber order executes.
"""
import ctypes as c, hashlib, json, random, struct, sys
from pathlib import Path
import capstone, pefile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_results as results
from journey_damage import f32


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
    mem = kernel.VirtualAlloc(None, 0x30000, 0x3000, 4)
    if not mem:
        raise OSError('Isolated result verifier allocation failed')
    def pointer(buffer, offset, target):
        struct.pack_into('<Q', buffer, offset, c.addressof(target))
    dummy = c.create_string_buffer(0x200)
    struct.pack_into('<i', dummy, 0xe4, 1); pointer(dummy, 0x20, dummy); pointer(dummy, 0xc0, dummy)
    context = c.create_string_buffer(0x270); record_controller = c.create_string_buffer(0x50)
    record = c.create_string_buffer(0x40); time = c.create_string_buffer(0x60); delegate = c.create_string_buffer(0x50)
    pointer(record_controller, 0x10, context); pointer(context, 0x258, time); pointer(context, 0x1b0, dummy)
    pointer(record_controller, 0x38, delegate); pointer(delegate, 0x40, record_controller)
    callback_objects = []; native_events = []; dictionary_keys = {}; integer_entries = {}
    def read_record():
        return (c.c_int64.from_buffer(record, 0x18).value,
                c.c_int.from_buffer(record, 0x20).value,
                c.c_ubyte.from_buffer(record, 0x24).value)
    def domain(slot, method, target, row):
        if slot != 32 or row != c.addressof(record):
            raise AssertionError('Original local record domain boundary differs')
        native_events.append(('domain', c.c_int.from_buffer(record_controller, 0x30).value, read_record()))
    def subscriber(target, row, method):
        if target != c.addressof(record_controller) or row != c.addressof(record):
            raise AssertionError('Original local record subscriber differs')
        native_events.append(('subscriber', c.c_int.from_buffer(record_controller, 0x30).value, read_record()))
    def find(dictionary, key, method):
        return dictionary_keys[dictionary].index(key)
    def set_integer(dictionary, key, value, behavior, method):
        index = dictionary_keys[dictionary].index(key)
        struct.pack_into('<i', integer_entries[dictionary], 0x30 + index * 24, value)
    def callback(signature, function):
        obj = signature(function); callback_objects.append(obj)
        return b'\x48\xb8' + struct.pack('<Q', c.cast(obj, c.c_void_p).value) + b'\xff\xe0'
    domain_signature = c.WINFUNCTYPE(None, c.c_int, c.c_void_p, c.c_void_p, c.c_void_p)
    subscriber_object = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p)(subscriber)
    callback_objects.append(subscriber_object)
    struct.pack_into('<Q', delegate, 0x18, c.cast(subscriber_object, c.c_void_p).value)
    hooks = {0x360fd0: b'\xc3', 0x35cec0: b'\xc3',
             0x83c0: bytes.fromhex('418b4010c3'),
             0x1c2beb0: bytes.fromhex('0fb64140c3'),
             0x3aedb0: b'\x48\xb8' + struct.pack('<Q', c.addressof(dummy)) + b'\xc3',
             0x3ab320: b'\x48\xb8' + struct.pack('<Q', c.addressof(dummy)) + b'\xc3',
             0x3a87d0: b'\x48\xb8' + struct.pack('<Q', c.addressof(record)) + b'\xc3',
             0xa660: callback(domain_signature, domain),
             0x33e57f0: callback(c.WINFUNCTYPE(c.c_int, c.c_void_p, c.c_void_p, c.c_void_p), find),
             0x33fbf70: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_int, c.c_ubyte, c.c_void_p), set_integer),
             0x1c31400: b'\xc3'}
    for address in (0x355a40, 0x355a50, 0x3403bf0):
        hooks[address] = b'\xcc'
    methods = {0x1c2b3f0: (0, 0x126), 0x1c302a0: (0x1000, 0x2f9),
               0x1c305a0: (0x2000, 0x1bd), 0x1c30760: (0x3000, 0x194),
               0x1c30900: (0x4000, 0x1b6), 0x1c30ac0: (0x5000, 0x198),
               0x19a9780: (0x6000, 0x71), 0x1c2bd20: (0x7000, 0x83),
               0x1c31b80: (0x8000, 0x16)}
    hook_offsets = {address: 0xa000 + index * 0x40 for index, address in enumerate(hooks)}
    locations = {address: row[0] for address, row in methods.items()} | hook_offsets
    try:
        slot = 0x10000
        for address, (offset, size) in methods.items():
            body = bytearray(pe.get_data(address, size))
            for instruction in cs.disasm(body, address):
                at = instruction.address - address
                if instruction.mnemonic in ('call', 'jmp') and instruction.operands[0].type == capstone.CS_OP_IMM:
                    target = instruction.operands[0].imm
                    if not address <= target < address + size:
                        if target not in locations:
                            raise AssertionError(f'Unexpected original result callee {target:x}')
                        struct.pack_into('<i', body, at + instruction.imm_offset,
                                         locations[target] - offset - at - instruction.size)
                for operand in instruction.operands:
                    if operand.type != capstone.CS_OP_MEM or operand.mem.base != capstone.x86_const.X86_REG_RIP:
                        continue
                    if operand.size == 1:
                        data = b'\x01'
                    elif operand.size == 8:
                        data = struct.pack('<Q', c.addressof(dummy))
                    else:
                        raise AssertionError('Unexpected original result RIP operand')
                    c.memmove(mem + slot, data, len(data))
                    struct.pack_into('<i', body, at + instruction.disp_offset,
                                     slot - offset - at - instruction.size); slot += 8
            c.memmove(mem + offset, bytes(body), len(body))
        # Original category accumulation leaf, source UnitStats->CategoryStats.
        category_leaf = bytes.fromhex('53488bda') + pe.get_data(0x1d8bb90, 0x1d8bbcf - 0x1d8bb90) + bytes.fromhex('5bc3')
        c.memmove(mem + 0x9000, category_leaf, len(category_leaf))
        for address, blob in hooks.items():
            c.memmove(mem + hook_offsets[address], blob, len(blob))
        old = c.c_uint()
        if not kernel.VirtualProtect(mem, 0xf000, 0x20, c.byref(old)):
            raise OSError('Isolated result verifier protection failed')
        native_record = c.WINFUNCTYPE(c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p)(mem)
        native_damage = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p, c.c_float, c.c_bool, c.c_void_p)(mem + 0x1000)
        native_healing = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_float, c.c_float, c.c_void_p)(mem + 0x2000)
        checkpoint = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p)
        native_turn = checkpoint(mem + 0x3000); native_death = checkpoint(mem + 0x4000); native_kill = checkpoint(mem + 0x5000)
        native_outcome = c.WINFUNCTYPE(c.c_int, c.c_void_p)(mem + 0x6000)
        native_finalize = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(mem + 0x8000)
        native_category = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(mem + 0x9000)
        rng = random.Random(0x1c30cf0); record_cases = 1200; stats_cases = 1500; category_cases = 1500
        for case in range(record_cases):
            enabled = bool(case % 2); start = rng.randrange(-(1 << 63), 1 << 63); now = rng.randrange(-(1 << 63), 1 << 63)
            index = rng.randrange(-(1 << 31), 1 << 31)
            struct.pack_into('<q', time, 0x30, now); struct.pack_into('<q', record_controller, 0x28, start)
            struct.pack_into('<i', record_controller, 0x30, index); struct.pack_into('<B', record_controller, 0x40, enabled)
            native_events.clear()
            returned = native_record(c.addressof(record_controller), c.addressof(dummy), c.addressof(dummy), None)
            controller = results.RecordController(start, index); seen = []
            def record_event(kind, row):
                seen.append((kind, controller.record_index, (row.timestamp, row.record_index, row.from_cheat)))
            actual = controller.encounter_ended('2', 'PLAYER_VICTORY', log_enabled=enabled,
                current_timestamp=lambda: now, record_battle_record=lambda row: record_event('domain', row),
                record_added=lambda row: record_event('subscriber', row))
            if native_events != seen or c.c_int.from_buffer(record_controller, 0x30).value != controller.record_index or bool(returned) != bool(actual):
                raise AssertionError(f'Original record ordering/index/timestamp differs, case{case}')
        stats = c.create_string_buffer(0x90); tracking = c.create_string_buffer(0x50)
        pointer(stats, 0x68, context); pointer(context, 0x20, dummy); pointer(context, 0x68, tracking)
        statistics_dictionary = c.create_string_buffer(0x40); turn_dictionary = c.create_string_buffer(0x40)
        stat_entries = c.create_string_buffer(0x20 + 3 * 24); turn_entries = c.create_string_buffer(0x20 + 3 * 24)
        pointer(statistics_dictionary, 0x18, stat_entries); pointer(turn_dictionary, 0x18, turn_entries)
        struct.pack_into('<i', stat_entries, 0x18, 3); struct.pack_into('<i', turn_entries, 0x18, 3)
        pointer(stats, 0x30, statistics_dictionary); pointer(stats, 0x38, turn_dictionary)
        integer_entries[c.addressof(turn_dictionary)] = turn_entries
        units = []; modules = []; unit_dos = []; ids = []; unit_stat_buffers = []
        for index in range(3):
            unit = c.create_string_buffer(0x100); module = c.create_string_buffer(0x20); unit_do = c.create_string_buffer(0x20)
            unit_id = c.create_string_buffer(str(index).encode()); unit_stats = c.create_string_buffer(0x28)
            pointer(unit, 0xe8, module); pointer(unit, 0x98, unit_do); pointer(unit_do, 0x18, unit_id)
            pointer(stat_entries, 0x30 + index * 24, unit_stats)
            units.append(unit); modules.append(module); unit_dos.append(unit_do); ids.append(unit_id); unit_stat_buffers.append(unit_stats)
        dictionary_keys[c.addressof(statistics_dictionary)] = [c.addressof(x) for x in units]
        dictionary_keys[c.addressof(turn_dictionary)] = [c.addressof(x) for x in ids]
        for case in range(stats_cases):
            struct.pack_into('<if', stats, 0x48, 0, 0)
            struct.pack_into('<f', stats, 0x64, 0); c.memset(tracking, 0, len(tracking))
            py = results.BattleStatistics(); descriptors = []
            for index in range(3):
                c.memset(unit_stat_buffers[index], 0, 0x28); struct.pack_into('<i', turn_entries, 0x30 + index * 24, 0)
                owner = rng.randrange(2); struct.pack_into('<i', modules[index], 0x10, owner)
                descriptors.append(results.StatisticsUnit(str(index), 'native-' + str(index), owner, ('all',)))
            for operation in range(15):
                a = rng.randrange(3); b = rng.randrange(3); amount = rng.uniform(-10, 1000000); critical = bool(rng.randrange(2))
                action = rng.randrange(5)
                if action == 0:
                    native_damage(c.addressof(stats), c.addressof(units[a]), c.addressof(units[b]), amount, critical, None)
                    py.damage_applied(descriptors[a], descriptors[b], amount, critical)
                elif action == 1:
                    shield = rng.uniform(-100, 1000)
                    native_healing(c.addressof(stats), c.addressof(units[a]), amount, shield, None)
                    py.healing_applied(descriptors[a], amount, shield)
                elif action == 2:
                    native_death(c.addressof(stats), c.addressof(units[a]), None); py.unit_died(descriptors[a])
                elif action == 3:
                    native_kill(c.addressof(stats), c.addressof(units[a]), None); py.unit_killed(descriptors[a])
                else:
                    native_turn(c.addressof(stats), c.addressof(units[a]), None); py.turn_started(descriptors[a])
            native_finalize(c.addressof(tracking), None); py.finalize_enemy_deaths()
            for index, descriptor in enumerate(descriptors):
                row = py.unit_stats.get(descriptor.key, results.UnitStatistics())
                actual = struct.unpack_from('<fffiii', unit_stat_buffers[index], 0x10)
                expected = (row.damage_dealt, row.damage_received, row.healing_dealt, row.kills, row.deaths, row.criticals)
                if actual != expected:
                    raise AssertionError(f'Original per-unit statistics differ, case{case}: {actual} / {expected}')
                turns = c.c_int.from_buffer(turn_entries, 0x30 + index * 24).value
                if turns != py.turn_counts.get(descriptor.unit_id, 0):
                    raise AssertionError('Original per-unit player turn count differs')
            if (c.c_int.from_buffer(stats, 0x48).value, c.c_float.from_buffer(stats, 0x64).value,
                    c.c_int.from_buffer(tracking, 0x10).value) != (py.player_turn_count, py.most_damage_per_hit, py.most_enemy_deaths_per_turn):
                raise AssertionError('Original global statistics/finalization differs')
        category = c.create_string_buffer(0x30); row = c.create_string_buffer(0x28)
        for case in range(category_cases):
            first = results.UnitStatistics(*(f32(rng.uniform(-100, 1000000)) for _ in range(3)),
                                           *(rng.randrange(-(1 << 31), 1 << 31) for _ in range(3)))
            second = results.UnitStatistics(*(f32(rng.uniform(-100, 1000000)) for _ in range(3)),
                                            *(rng.randrange(-(1 << 31), 1 << 31) for _ in range(3)))
            struct.pack_into('<ffffiii', category, 0x10, first.damage_dealt, f32(first.criticals), first.damage_received,
                             first.healing_dealt, first.kills, first.deaths, 0)
            struct.pack_into('<i', category, 0x14, first.criticals)
            struct.pack_into('<fffiii', row, 0x10, second.damage_dealt, second.damage_received, second.healing_dealt,
                             second.kills, second.deaths, second.criticals)
            native_category(c.addressof(category), c.addressof(row))
            descriptors = {key: results.StatisticsUnit(key, key, 0, ('all',)) for key in ('a', 'b')}
            merged = results.aggregate_categories({'a': first, 'b': second}, descriptors, [])['all']
            actual = (c.c_float.from_buffer(category, 0x10).value, c.c_float.from_buffer(category, 0x18).value,
                      c.c_float.from_buffer(category, 0x1c).value, c.c_int.from_buffer(category, 0x20).value,
                      c.c_int.from_buffer(category, 0x24).value, c.c_int.from_buffer(category, 0x14).value)
            expected = (merged.damage_dealt, merged.damage_received, merged.healing_dealt, merged.kills, merged.deaths, merged.criticals)
            if actual != expected:
                raise AssertionError(f'Original category aggregation differs, case{case}')
        machine = c.create_string_buffer(0xa0); outcome_cases = 0
        for status in range(6):
            for override in range(6):
                struct.pack_into('<ii', machine, 0x84, status, override)
                if native_outcome(c.addressof(machine)) != results.native_outcome(status, override):
                    raise AssertionError('Original battle-outcome mapping differs')
                outcome_cases += 1
        print(json.dumps(dict(recordCases=record_cases, statisticsSequences=stats_cases,
            categoryCases=category_cases, outcomeCases=outcome_cases, mismatches=0, gameProcessAccess=False,
            scope='Original LogEncounterEndedRecord/AddRecord, DamageApplied/HealingApplied/TurnStarted/UnitDied/UnitKilled/FinalizeStats, category-add leaf and outcome mapping; controlled owner/pre-existing dictionaries; no transport, complete final state or server outcome')))
    finally:
        kernel.VirtualFree(mem, 0, 0x8000); pe.close()


if __name__ == '__main__':
    main()
