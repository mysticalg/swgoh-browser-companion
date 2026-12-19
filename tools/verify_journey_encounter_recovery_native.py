"""Original stage recovery + ApplyHeal + UpdateHealth with controlled hooks.

No game-process access. Original three method bodies execute in isolated
memory. Stat/limit queries and condition/blackboard reaction handlers are
fixture hooks. Admitted empty bonus/child collections and native no-op
module/view/game-event methods are replaced by equivalent leaves. This
does not validate native HEALTH_LIMIT aggregation or an entire battle.
"""
import ctypes as c, hashlib, json, random, struct, sys
from dataclasses import dataclass, field
from pathlib import Path
import capstone, pefile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_encounter_recovery as recovery


@dataclass
class Unit:
    id: str
    health: int
    protection: int
    stats: dict
    minimum: float | None
    maximum: float | None
    fled: bool = False
    blackboard: dict = field(default_factory=dict)


def main():
    if sys.platform != 'win32':
        raise SystemExit('Windows x64 is required')
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    if hashlib.sha256(source.read_bytes()).hexdigest() != 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':
        raise SystemExit('Native build differs; original bytes were not executed')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); cs.detail = True
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    kernel.VirtualAlloc.restype = c.c_void_p
    kernel.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    kernel.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    allocation = kernel.VirtualAlloc(None, 0x20000, 0x3000, 4)
    if not allocation:
        raise OSError('Isolated encounter recovery allocation failed')
    callbacks = []
    native_events = []
    buffers = []
    persistent_units = {}
    unit_addresses = {}
    native_limits = {}
    behavior = 0

    def pointer(buffer, offset, target):
        struct.pack_into('<Q', buffer, offset, c.addressof(target))

    def read_health(address):
        return c.c_int.from_address(address + 0xc0).value

    def set_health(address, amount):
        c.c_int.from_address(address + 0xc0).value = amount

    def react(address, event):
        native_events.append((unit_addresses[address], event))
        if event == 62 and behavior == 1:
            set_health(address, 10)
        if event == 14 and behavior == 2:
            shield = c.c_void_p.from_address(address + 0x78).value
            c.c_int.from_address(shield + 0x20).value = 0
        if event == 70 and behavior == 3:
            shield = c.c_void_p.from_address(address + 0x78).value
            c.c_int.from_address(shield + 0x20).value = 1

    def health_changed(address, before, after, method):
        react(address, 26 if after < before else 27)

    def simple_condition(address, event, method):
        react(address, {62: 62}[event])

    def directed_condition(address, effect, associated, event, method):
        if effect or address != associated:
            raise AssertionError('Original encounter healing was not self/null')
        react(address, {12: 14, 69: 70}[event])

    def blackboard(address, key, effect, value, method):
        if effect:
            raise AssertionError('Original recent-healing source was not null')
        native_events.append((unit_addresses[address], 'blackboard', value))

    def game_event(amount, method, dispatch, event):
        native_events.append(('game', event, amount))

    def limit_query(persistent, maximum, stat, kind, param, result, method):
        address = persistent_units[persistent]
        if (stat, kind) != (1, 19) or param not in (24, 25):
            raise AssertionError('Unexpected original health-limit query')
        value = native_limits[address][param == 25]
        if value is None:
            return False
        c.c_float.from_address(result).value = value
        return True

    def callback(signature, function):
        obj = signature(function); callbacks.append(obj)
        return b'\x48\xb8' + struct.pack('<Q', c.cast(obj, c.c_void_p).value) + b'\xff\xe0'

    void = c.WINFUNCTYPE(None, c.c_void_p, c.c_int, c.c_int, c.c_void_p)
    condition = c.WINFUNCTYPE(None, c.c_void_p, c.c_ubyte, c.c_void_p)
    directed = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p, c.c_ubyte, c.c_void_p)
    set_blackboard = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p, c.c_void_p, c.c_float, c.c_void_p)
    event = c.WINFUNCTYPE(None, c.c_int, c.c_void_p, c.c_void_p, c.c_int)
    limits = c.WINFUNCTYPE(c.c_bool, c.c_void_p, c.c_float, c.c_ubyte, c.c_ubyte, c.c_ubyte, c.c_void_p, c.c_void_p)
    hooks = {
        0x360fd0: b'\xc3', 0x35cec0: b'\xc3',
        0x1c3ee20: bytes.fromhex('0fb6c2f30f10848100040000c3'),
        # Interface slot12 owner=PLAYER0. Slots27/28 are explicit rate fields.
        0x83c0: bytes.fromhex('83f90c750331c0c383f91b7507f3410f104010c3f3410f104014c3'),
        0x5650: b'\xc3', 0xa660: b'\xc3', 0x1c4af00: b'\xc3',
        # Empty bonus-shield list returns unchanged remainder, native1D7BF08.
        0x1d7bdf0: bytes.fromhex('89d0c3'),
        0x1c51c90: callback(void, health_changed),
        0x1c511f0: callback(condition, simple_condition),
        0x1c52fb0: callback(directed, directed_condition),
        0x1c4f470: callback(set_blackboard, blackboard),
        0xa000: callback(event, game_event),
        0x1af0180: callback(limits, limit_query),
        0x1aefd20: callback(limits, limit_query),
    }
    # Guard-only/VFX/tracking/revival branches are not admitted.
    for address in (0x355a40, 0x355a50, 0x3b9d240, 0x1c3d8e0, 0x3bb4810,
                    0x2c11e30, 0x1d7c890, 0x393d0, 0x33e57f0,
                    0x3403bf0, 0x3a87d0, 0x1c4bde0):
        hooks[address] = b'\xcc'
    methods = {0x1d84720: (0x0000, 0x27e),
               0x1c4a300: (0x1000, 0x8a8),
               0x1c4abb0: (0x2000, 0x340)}
    hook_offsets = {address: 0x4000 + index * 0x40 for index, address in enumerate(hooks)}
    locations = {address: row[0] for address, row in methods.items()} | hook_offsets
    dummy = c.create_string_buffer(0x100); struct.pack_into('<i', dummy, 0xe4, 1)
    try:
        slot = 0x9000
        for address, (offset, size) in methods.items():
            body = bytearray(pe.get_data(address, size))
            for instruction in cs.disasm(body, address):
                at = instruction.address - address
                if instruction.mnemonic in ('call', 'jmp') and instruction.operands[0].type == capstone.CS_OP_IMM:
                    target = instruction.operands[0].imm
                    if not address <= target < address + size:
                        if target not in locations:
                            raise AssertionError(f'Unexpected original recovery callee {target:x}')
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
                        raise AssertionError('Unexpected original recovery metadata operand')
                    c.memmove(allocation + slot, data, len(data))
                    struct.pack_into('<i', body, at + instruction.disp_offset,
                                     slot - offset - at - instruction.size)
                    slot += 8
            c.memmove(allocation + offset, bytes(body), len(body))
        for address, blob in hooks.items():
            c.memmove(allocation + hook_offsets[address], blob, len(blob))
        old = c.c_uint()
        if not kernel.VirtualProtect(allocation, 0x8000, 0x20, c.byref(old)):
            raise OSError('Isolated encounter-recovery protection failed')
        native = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(allocation)
        controller = c.create_string_buffer(0x100); context = c.create_string_buffer(0x230)
        constants = c.create_string_buffer(0x300); mode_native = c.create_string_buffer(0x30)
        pointer(controller, 0x68, context); pointer(context, 0xa8, mode_native)
        pointer(context, 0x20, dummy); pointer(context, 0x1f0, constants)
        pointer(context, 0x188, dummy); pointer(context, 0x208, dummy)
        pointer(constants, 0x280, dummy)
        rng = random.Random(0x1d84720); cases = 2500; source_methods = 3
        for case in range(cases):
            behavior = case % 4
            native_events.clear(); persistent_units.clear(); unit_addresses.clear(); native_limits.clear(); buffers.clear()
            health_rate = rng.choice((0, .15, .25, .5, -.1))
            shield_rate = rng.choice((0, .1, .25, .5, -.1))
            struct.pack_into('<ff', mode_native, 0x10, health_rate, shield_rate)
            mode = recovery.RecoveryMode(1, 'BattleUnitControllerPvePlayerModule',
                                         'NoOpBattleView', 1, health_rate, shield_rate, 'native-key')
            units = []
            ordered = []
            for index in range(rng.randint(1, 5)):
                stats = {1: rng.uniform(10, 50000), 28: rng.uniform(0, 50000), 30: rng.choice((0, .05, .15, -.05))}
                maximum = rng.uniform(5, stats[1]) if rng.randrange(3) == 0 else None
                minimum = rng.uniform(5, stats[1]) if rng.randrange(3) == 0 else None
                unit = Unit(str(index), rng.randint(0, int(stats[1])), rng.randint(0, int(stats[28])), stats, minimum, maximum, rng.randrange(10) == 0)
                if case % 5 == 0:
                    unit.protection = 0
                units.append(unit)
                buffer = c.create_string_buffer(0x600); shield = c.create_string_buffer(0x40)
                persistent = c.create_string_buffer(0x30); module = c.create_string_buffer(0x30)
                address = c.addressof(buffer); ordered.append(address)
                unit_addresses[address] = unit.id; persistent_units[c.addressof(persistent)] = address
                native_limits[address] = {False: minimum, True: maximum}
                pointer(buffer, 0x78, shield); pointer(shield, 0x18, buffer)
                pointer(buffer, 0x60, persistent); pointer(buffer, 0xe8, module); pointer(buffer, 0x88, context)
                struct.pack_into('<i', buffer, 0xc0, unit.health); struct.pack_into('<i', shield, 0x20, unit.protection)
                struct.pack_into('<B', buffer, 0x1e8, unit.fled)
                for internal, protocol in ((1, 1), (25, 28), (35, 30)):
                    struct.pack_into('<f', buffer, 0x400 + internal * 4, stats[protocol])
                buffers.extend((buffer, shield, persistent, module))
            array = c.create_string_buffer(0x20 + len(ordered) * 8); player_list = c.create_string_buffer(0x20)
            struct.pack_into('<i', array, 0x18, len(ordered)); struct.pack_into('<i', player_list, 0x18, len(ordered))
            pointer(player_list, 0x10, array); pointer(controller, 0x88, player_list)
            for index, address in enumerate(ordered):
                struct.pack_into('<Q', array, 0x20 + index * 8, address)
            native(c.addressof(controller), None)
            python_events = []
            class Trace(list):
                def append(self, row):
                    super().append(row)
                    if row['action'] == 'native no-op game event':
                        python_events.append(('game', row['event'], row['amount']))
            python_trace = Trace()
            def py_react(unit, event, **payload):
                python_events.append((unit.id, event))
                if event == 62 and behavior == 1:
                    unit.health = 10
                if event == 14 and behavior == 2:
                    unit.protection = 0
                if event == 70 and behavior == 3:
                    unit.protection = 1
            def py_blackboard(unit, key, value):
                python_events.append((unit.id, 'blackboard', value))
            hooks_py = recovery.RecoveryHooks(lambda u, stat: u.stats[stat],
                lambda u, max_health, maximum: u.maximum if maximum else u.minimum,
                py_react, py_blackboard,
                lambda u: recovery.UnitAdmission(0, 0, (), (), u.id))
            recovery.process_encounter_recovery(units, mode=mode, hooks=hooks_py, trace=python_trace)
            if native_events != python_events:
                raise AssertionError(f'Native recovery callback order/value differs, case{case}: {native_events} / {python_events}')
            for unit, address in zip(units, ordered):
                shield = c.c_void_p.from_address(address + 0x78).value
                current = (read_health(address), c.c_int.from_address(shield + 0x20).value)
                if current != (unit.health, unit.protection):
                    raise AssertionError(f'Native recovery state differs, case{case}, unit{unit.id}: {current} / {(unit.health, unit.protection)}')
        print(json.dumps(dict(sourceMethods=source_methods, recoveryCases=cases, mismatches=0, gameProcessAccess=False,
            scope='Original ProcessEncounterRecovery + restricted ApplyHeal + UpdateHealth, with controlled stat/health-limit queries and deterministic condition/blackboard reaction hooks; excludes health-limit aggregation, bonus shields, child prefabs, rendering, complete battle and server outcomes')))
    finally:
        kernel.VirtualFree(allocation, 0, 0x8000); pe.close()


if __name__ == '__main__':
    main()
