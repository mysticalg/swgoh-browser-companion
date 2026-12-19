"""Original generic ApplyHeal/UpdateHealth/tag dispatch and nearest-even round.

Isolated executable memory only; no game-process/account access. Controlled
stat/limit queries, empty bonus/child collections and actual no-op views.
Original ApplyHeal includes its inlined healing-stat update. Source-effect
tag routing executes through the complete native directed-tag wrapper.
"""
import ctypes as c, hashlib, json, math, random, struct, sys
from dataclasses import dataclass, field
from pathlib import Path
import capstone, pefile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_encounter_recovery as heal
from journey_damage import f32


@dataclass
class Unit:
    id: str
    health: int
    protection: int
    owner: int
    stats: dict
    maximum: int | None
    minimum: int | None
    fled: bool = False
    healing: float = 0


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source_path = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':
        raise SystemExit('Native build differs; original bytes were not executed')
    pe = pefile.PE(str(source_path), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); cs.detail = True
    metadata = (source_path.parent / 'SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat').read_bytes()
    header = struct.unpack_from('<8I', metadata)
    if header[:2] != (0xfab11baf, 39) or header[3] != header[4] * 4:
        raise AssertionError('Native healing-immunity literal metadata differs')
    assignment = list(cs.disasm(pe.get_data(0x125d349, 14), 0x125d349))
    if len(assignment) != 2 or assignment[1].operands[0].mem.disp != 0x1180:
        raise AssertionError('Native HealthRecoveryImmunityTag constructor assignment differs')
    slot = assignment[0].address + assignment[0].size + assignment[0].operands[1].mem.disp
    encoded = struct.unpack('<Q', pe.get_data(slot, 8))[0]; literal_index = (encoded & 0x1fffffff) >> 1
    if encoded >> 28 != 10 or not 0 <= literal_index < header[4] - 1:
        raise AssertionError('Native healing-immunity literal reference differs')
    start, end = struct.unpack_from('<II', metadata, header[2] + literal_index * 4)
    if metadata[header[5] + start:header[5] + end].decode('utf8') != heal.BUILD_0411_HEALTH_RECOVERY_IMMUNITY_TAG:
        raise AssertionError('Native health-recovery immunity tag differs')
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]; kernel.VirtualAlloc.restype = c.c_void_p
    kernel.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    kernel.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    mem = kernel.VirtualAlloc(None, 0x20000, 0x3000, 4)
    if not mem:
        raise OSError('Isolated generic-healing allocation failed')
    def pointer(buffer, offset, target):
        struct.pack_into('<Q', buffer, offset, c.addressof(target))
    dummy = c.create_string_buffer(0x200); struct.pack_into('<i', dummy, 0xe4, 1)
    pointer(dummy, 0x20, dummy); pointer(dummy, 0xc0, dummy)
    context = c.create_string_buffer(0x230); constants = c.create_string_buffer(0x300)
    stats_controller = c.create_string_buffer(0x90); stats_dictionary = c.create_string_buffer(0x40)
    stats_entries = c.create_string_buffer(0x50); healing_stats = c.create_string_buffer(0x28)
    pointer(context, 0x20, dummy); pointer(context, 0x188, dummy); pointer(context, 0x208, dummy)
    pointer(context, 0x1f0, constants); pointer(constants, 0x280, dummy)
    pointer(context, 0x60, stats_controller); pointer(stats_controller, 0x68, context)
    pointer(stats_controller, 0x30, stats_dictionary); pointer(stats_dictionary, 0x18, stats_entries)
    struct.pack_into('<i', stats_entries, 0x18, 1); pointer(stats_entries, 0x30, healing_stats)
    callback_objects = []; native_events = []; unit_buffers = {}; native_units = {}; native_effects = {}; tag_lists = {}
    reaction_kind = 0; native_healer = None
    def native_reaction(address, event):
        if event == 62 and reaction_kind == 1:
            c.c_int.from_address(address + 0xc0).value = 20
            shield = c.c_void_p.from_address(address + 0x78).value
            c.c_int.from_address(shield + 0x20).value = 2
        if event == 64 and reaction_kind == 2:
            c.c_int.from_address(address + 0xc0).value = 30
            shield = c.c_void_p.from_address(address + 0x78).value
            c.c_int.from_address(shield + 0x20).value = 0
        if event == 27 and reaction_kind == 3 and native_healer is not None:
            module = c.c_void_p.from_address(native_healer + 0xe8).value
            c.c_int.from_address(module + 0x10).value = 1 - c.c_int.from_address(module + 0x10).value
    def health_changed(address, before, after, method):
        event = 26 if after < before else 27
        native_events.append((native_units[address].id, event, None, None)); native_reaction(address, event)
    def simple_condition(address, event, method):
        if event != 62:
            raise AssertionError('Unexpected native heal cap condition')
        native_events.append((native_units[address].id, 62, None, None)); native_reaction(address, 62)
    def directed(address, event, associate, tags):
        event = {12: 14, 63: 64, 66: 67, 69: 70}[event]
        owner = None if not associate else native_units[associate].id
        native_events.append((native_units[address].id, event, owner, tags)); native_reaction(address, event)
    def plain_condition(address, event, associate, method):
        directed(address, event, associate, None)
    def tag_condition(address, event, associate, tags, method):
        directed(address, event, associate, tag_lists[tags])
    def blackboard(address, key, effect, value, method):
        actual_source = None if not effect else native_effects[effect].id
        native_events.append((native_units[address].id, 'blackboard', value, actual_source))
    def game_event(amount, method, target, event):
        native_events.append(('game', event, amount))
    def statistics_lookup(dictionary, key, method):
        if dictionary != c.addressof(stats_dictionary) or key != native_healer:
            raise AssertionError('Native inline healing statistics attribution differs')
        native_events.append((native_units[key].id, 'statistics'))
        return 0
    def limit_query(persistent, maximum, stat, kind, param, result, method):
        unit = native_units[unit_buffers[persistent]]
        value = unit.maximum if param == 25 else unit.minimum
        if value is None:
            return False
        c.c_float.from_address(result).value = value
        return True
    def modf(value, integer):
        fraction, whole = math.modf(value); c.c_double.from_address(integer).value = whole
        return fraction
    def callback(signature, function):
        obj = signature(function); callback_objects.append(obj)
        return b'\x48\xb8' + struct.pack('<Q', c.cast(obj, c.c_void_p).value) + b'\xff\xe0'
    hooks = {0x360fd0: b'\xc3', 0x35cec0: b'\xc3', 0x5650: b'\xc3', 0xa660: b'\xc3',
        0x1c3ee20: bytes.fromhex('0fb6c2f30f10848100040000c3'),
        0x83c0: bytes.fromhex('418b4010c3'), 0x1c4af00: b'\xc3', 0x1d7bdf0: bytes.fromhex('89d0c3'),
        0x1c51c90: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_int, c.c_int, c.c_void_p), health_changed),
        0x1c511f0: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_ubyte, c.c_void_p), simple_condition),
        0x1c51800: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_ubyte, c.c_void_p, c.c_void_p), plain_condition),
        0x1c51ae0: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_ubyte, c.c_void_p, c.c_void_p, c.c_void_p), tag_condition),
        0x1c4f470: callback(c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p, c.c_float, c.c_void_p), blackboard),
        0xa000: callback(c.WINFUNCTYPE(None, c.c_int, c.c_void_p, c.c_void_p, c.c_int), game_event),
        0x33e57f0: callback(c.WINFUNCTYPE(c.c_int, c.c_void_p, c.c_void_p, c.c_void_p), statistics_lookup),
        0x1af0180: callback(c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_float, c.c_ubyte, c.c_ubyte, c.c_ubyte, c.c_void_p, c.c_void_p), limit_query),
        0x1aefd20: callback(c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_float, c.c_ubyte, c.c_ubyte, c.c_ubyte, c.c_void_p, c.c_void_p), limit_query),
        0xb745b0: callback(c.WINFUNCTYPE(c.c_double, c.c_double, c.c_void_p), modf),
        0xbac380: callback(c.WINFUNCTYPE(c.c_double, c.c_double), lambda value: float(math.floor(value))),
        0xba0fb0: callback(c.WINFUNCTYPE(c.c_double, c.c_double), lambda value: float(math.ceil(value)))}
    for address in (0x355a40, 0x355a50, 0x1c3d8e0, 0x3bb4810, 0x2c11e30,
                    0x1d7c890, 0x393d0, 0x3403bf0, 0x3a87d0, 0x1c4bde0):
        hooks[address] = b'\xcc'
    methods = {0x1c4a300: (0, 0x8a8), 0x1c4abb0: (0x1000, 0x340),
               0x1c52fb0: (0x2000, 0xa1), 0xc9a0: (0x3000, 0xb1)}
    hook_offsets = {address: 0x5000 + index * 0x40 for index, address in enumerate(hooks)}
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
                            raise AssertionError(f'Unexpected original generic-heal callee {target:x}')
                        struct.pack_into('<i', body, at + instruction.imm_offset, locations[target] - offset - at - instruction.size)
                for operand in instruction.operands:
                    if operand.type != capstone.CS_OP_MEM or operand.mem.base != capstone.x86_const.X86_REG_RIP:
                        continue
                    original = instruction.address + instruction.size + operand.mem.disp
                    if operand.size == 1:
                        data = b'\x01'
                    elif address == 0xc9a0:
                        data = pe.get_data(original, operand.size)
                    elif operand.size == 8:
                        data = struct.pack('<Q', c.addressof(dummy))
                    else:
                        raise AssertionError('Unexpected original generic-heal metadata operand')
                    c.memmove(mem + slot, data, len(data))
                    struct.pack_into('<i', body, at + instruction.disp_offset, slot - offset - at - instruction.size); slot += 16
            c.memmove(mem + offset, bytes(body), len(body))
        for address, blob in hooks.items():
            c.memmove(mem + hook_offsets[address], blob, len(blob))
        old = c.c_uint()
        if not kernel.VirtualProtect(mem, 0xf000, 0x20, c.byref(old)):
            raise OSError('Isolated generic-healing protection failed')
        native = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p, c.c_int,
            c.c_int, c.c_int, c.c_bool, c.c_bool, c.c_bool, c.c_bool, c.c_void_p)(mem)
        native_round = c.WINFUNCTYPE(c.c_double, c.c_double)(mem + 0x3000)
        mode = heal.HealMode(1, 'BattleUnitControllerPvePlayerModule',
            'BattleUnitControllerPveOpponentModule', 'NoOpBattleView', 1, 'native-key')
        rng = random.Random(0x1c4a300); cases = 3500; rounding_cases = 6000
        for case in range(cases):
            reaction_kind = case % 4; native_events.clear(); unit_buffers.clear(); native_units.clear(); native_effects.clear(); tag_lists.clear()
            buffers = []; units = []
            for name in ('target', 'healer'):
                maximum_health = rng.randint(20, 10000); maximum_shield = rng.randint(0, 10000)
                unit = Unit(name, rng.randint(0, maximum_health), rng.randint(0, maximum_shield), rng.randrange(2),
                    {1: maximum_health, 28: maximum_shield}, rng.randint(1, maximum_health) if case % 3 == 0 else None,
                    rng.randint(1, maximum_health) if case % 7 == 0 else None)
                unit_native = c.create_string_buffer(0x600); shield = c.create_string_buffer(0x40)
                module = c.create_string_buffer(0x20); persistent = c.create_string_buffer(0x30)
                address = c.addressof(unit_native); native_units[address] = unit; unit_buffers[c.addressof(persistent)] = address
                pointer(unit_native, 0x78, shield); pointer(shield, 0x18, unit_native)
                pointer(unit_native, 0x60, persistent); pointer(unit_native, 0x88, context); pointer(unit_native, 0xe8, module)
                struct.pack_into('<i', unit_native, 0xc0, unit.health); struct.pack_into('<i', shield, 0x20, unit.protection)
                struct.pack_into('<i', module, 0x10, unit.owner)
                for internal, protocol in ((1, 1), (25, 28)):
                    struct.pack_into('<f', unit_native, 0x400 + internal * 4, unit.stats[protocol])
                units.append((unit, address)); buffers.extend((unit_native, shield, module, persistent))
            target, target_address = units[0]
            healer, healer_address = units[case % 2] if case % 9 == 0 else units[1]
            if case % 11 == 0:
                healer = None; healer_address = None
            native_healer = healer_address
            effect = c.create_string_buffer(0x40); definition = c.create_string_buffer(0x110); native_tags = c.create_string_buffer(0x20)
            source = None if case % 5 == 0 else heal.HealSource('source', () if case % 3 == 0 else ('HEAL', 'BUFF'))
            effect_address = None if source is None else c.addressof(effect)
            if source is not None:
                pointer(effect, 0x38, definition); pointer(definition, 0xb8, native_tags)
                struct.pack_into('<i', native_tags, 0x18, len(source.tags))
                native_effects[effect_address] = source; tag_lists[c.addressof(native_tags)] = source.tags
            amount = rng.choice((0, rng.randint(-100, 10000))); shield_amount = rng.choice((0, rng.randint(-100, 10000)))
            track = bool(case % 2); resolve = bool(case % 3)
            c.memset(healing_stats, 0, 0x28)
            native(target_address, healer_address, effect_address, 8, amount, shield_amount, False, False, track, resolve, None)
            python_events = []
            class Trace(list):
                def append(self, row):
                    super().append(row)
                    if row['action'] == 'native no-op game event':
                        python_events.append(('game', row['event'], row['amount']))
            def py_condition(unit, event, **payload):
                python_events.append((unit.id, event, payload.get('associated'), payload.get('event_tags')))
                if event == 62 and reaction_kind == 1:
                    unit.health = 20; unit.protection = 2
                if event == 64 and reaction_kind == 2:
                    unit.health = 30; unit.protection = 0
                if event == 27 and reaction_kind == 3 and healer is not None:
                    healer.owner = 1 - healer.owner
            def py_blackboard(unit, key, value, actual_source):
                python_events.append((unit.id, 'blackboard', value, None if actual_source is None else actual_source.id))
            def py_statistics(owner, actual_health, actual_shield):
                python_events.append((owner.id, 'statistics'))
                owner.healing = f32(owner.healing + f32(max(0, actual_health) + max(0, actual_shield)))
            py_hooks = heal.HealHooks(lambda u, key: u.stats[key],
                lambda u, maximum, upper: u.maximum if upper else u.minimum,
                py_condition, py_blackboard, lambda u: heal.UnitAdmission(u.owner, 0, (), (), u.id), py_statistics)
            heal.apply_heal_no_ui(target, healer, amount, shield_amount, source=source,
                mode=mode, hooks=py_hooks, track_healing_stat=track, resolve_heal_triggers=resolve, trace=Trace())
            shield = c.c_void_p.from_address(target_address + 0x78).value
            native_state = (c.c_int.from_address(target_address + 0xc0).value, c.c_int.from_address(shield + 0x20).value)
            if native_events != python_events or native_state != (target.health, target.protection):
                raise AssertionError(f'Original generic healing differs case{case}: {native_events} / {python_events}, {native_state} / {(target.health, target.protection)}')
            if c.c_float.from_buffer(healing_stats, 0x18).value != (0 if healer is None else healer.healing):
                raise AssertionError('Original generic healing statistics amount differs')
        for case in range(rounding_cases):
            value = f32(rng.choice((rng.uniform(-10000000, 10000000), rng.randint(-100000, 100000) + .5, 0, 1 << 31)))
            rounded = native_round(value)
            requested = int(rounded) if -(1 << 31) <= rounded < 1 << 31 else -(1 << 31)
            for health in (False, True):
                for multiplier in (-1, 0, 1):
                    expected = (1 << 31) - 1 if health and requested < 0 and multiplier >= 0 else requested
                    if heal.recovery_request(value, health=health, definition_multiplier=multiplier) != expected:
                        raise AssertionError('Original recovery nearest-even/fallback differs')
        print(json.dumps(dict(genericHealingCases=cases, originalRoundingCases=rounding_cases,
            healthRecoveryImmunityLiteralVerified=True,
            mismatches=0, gameProcessAccess=False,
            scope='Complete original noUI ApplyHeal/UpdateHealth and source-tag wrapper, inline healing-stat updates, original C9A0 rounding with controlled modf/floor/ceil leaves; excludes bonus shields, VFX, raw recovery module modifiers, full battle and server outcomes')))
    finally:
        kernel.VirtualFree(mem, 0, 0x8000); pe.close()


if __name__ == '__main__':
    main()
