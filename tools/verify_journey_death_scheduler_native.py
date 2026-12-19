"""Original Wait + FSM update/drain ordering, with local controlled state hooks.

The actual PlayMaker graph lookup, visual actions and renderer scheduling are
not executed. No game process is opened and no battle result is submitted.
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
from journey_death_scheduler import CharacterWaitScheduler, WaitProfile


def main():
    source = Path(r'C:\Program Files\EA Games\SWGoH\GameAssembly.dll')
    digest = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'
    if sys.platform != 'win32' or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit('Requires original checked Windows x64 build')
    pe = pefile.PE(str(source), fast_load=True)
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    cs.detail = True
    k = c.WinDLL('kernel32')
    k.VirtualAlloc.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_uint]
    k.VirtualAlloc.restype = c.c_void_p
    k.VirtualProtect.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.POINTER(c.c_uint)]
    k.VirtualFree.argtypes = [c.c_void_p, c.c_size_t, c.c_uint]
    memory = k.VirtualAlloc(None, 0x10000, 0x3000, 4)
    if not memory:
        raise OSError('Local native allocation failed')
    buffers, callbacks, failures, trace = [], [], [], []
    def buffer(size):
        value = c.create_string_buffer(size)
        buffers.append(value)
        return value
    def ptr(value):
        return c.addressof(value)
    def q(obj, offset, value):
        struct.pack_into('<Q', obj, offset, value)
    def callback(fn, restype=c.c_uint64):
        def checked(*args):
            try:
                return fn(*args)
            except Exception as error:
                failures.append(repr(error))
                return 0
        result = c.WINFUNCTYPE(restype, *([c.c_void_p] * 5))(checked)
        callbacks.append(result)
        return c.cast(result, c.c_void_p).value
    machine, metadata, static, array = [buffer(n) for n in (0x180, 0x200, 0x80, 0x30)]
    waits = [buffer(0x80), buffer(0x80)]
    floats = [buffer(0x50), buffer(0x50)]
    states = [buffer(0xa0), buffer(0xa0), buffer(0xa0)]
    events = [buffer(0x30), buffer(0x30)]
    q(metadata, 0xb8, ptr(static))
    struct.pack_into('<i', metadata, 0xe4, 1)
    q(machine, 0x48, ptr(array))  # Empty original all-states list.
    for i in range(2):
        q(waits[i], 0x30, ptr(machine))
        q(waits[i], 0x50, ptr(floats[i]))
        q(waits[i], 0x58, ptr(events[i]))
    status = {}
    native = {}
    def noop(*args):
        return 0
    def error(*args):
        failures.append('Unexpected original error path')
        return 0
    def finish(owner, *args):
        trace.append(('finish-action', status['state']))
        return 0
    def event(owner, target, event, *args):
        index = 0 if event == ptr(events[0]) else 1
        if event not in (ptr(events[0]), ptr(events[1])):
            failures.append('Unexpected native Wait event')
        trace.append(('event', status['state']))
        q(machine, 0x140, ptr(states[index + 1]))
        return 0
    def update_state(owner, *args):
        trace.append(('update', status['state']))
        native['wait_update'](ptr(waits[status['state']]), None)
        return 0
    def switch(owner, destination, *args):
        index = [ptr(s) for s in states].index(destination)
        status['state'] = index
        q(machine, 0x140, 0)
        trace.append(('enter', index))
        if index < 2:
            native['wait_enter'](ptr(waits[index]), None)
        else:
            status['finished'] = True
        return 0
    hooks = {0x360fd0: noop, 0x35cec0: noop, 0x355a40: error,
             0x355a50: error, 0x36af50: error, 0x36adc0: error, 0x369670: error,
             0x3989720: error, 0x4514de0: error,
             0x3d54c10: noop, 0x3d88050: finish, 0x3d74a60: event,
             0x3d84e20: update_state, 0x3d77080: switch}
    hooks_float = {0x3d48a60: lambda *args: status['now']}
    delta_ptr = callback(lambda *args: status['delta'], c.c_float)
    methods = {'wait_enter': (0xe33790, 0xb6, 0),
               'wait_update': (0xe33850, 0x102, 0x200),
               'update': (0x3d778c0, 0xb5, 0x400),
               'drain': (0x3d76e00, 0x11b, 0x600)}
    targets = {rva: offset for rva, size, offset in methods.values()}
    hook_offsets = {target: 0x1000 + i * 0x20 for i, target in enumerate(hooks | hooks_float)}
    rip = {}
    try:
        for name, (rva, size, offset) in methods.items():
            code = bytearray(pe.get_data(rva, size))
            for ins in cs.disasm(code, rva):
                local = offset + ins.address - rva
                if ins.mnemonic in ('call', 'jmp') and ins.operands[0].type == capstone.CS_OP_IMM:
                    target = ins.operands[0].imm
                    if not rva <= target < rva + size:
                        dest = targets.get(target, hook_offsets.get(target))
                        if dest is None:
                            raise AssertionError(f'Unmapped native call {target:x}')
                        struct.pack_into('<i', code, ins.address-rva+ins.imm_offset, dest-local-ins.size)
                for op in ins.operands:
                    if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86_const.X86_REG_RIP:
                        target = ins.address + ins.size + op.mem.disp
                        if target not in rip:
                            rip[target] = 0x4000 + 16 * len(rip)
                            # Native cached Time.deltaTime function pointer.
                            payload = delta_ptr if target == 0x5b25648 else (1 if op.size == 1 else ptr(metadata))
                            c.memmove(memory + rip[target], struct.pack('<Q', payload), 8)
                        struct.pack_into('<i', code, ins.address-rva+ins.disp_offset, rip[target]-local-ins.size)
            c.memmove(memory + offset, bytes(code), len(code))
        for target, fn in (hooks | hooks_float).items():
            address = callback(fn, c.c_float if target in hooks_float else c.c_uint64)
            thunk = b'\x48\xb8' + struct.pack('<Q', address) + b'\xff\xe0'
            c.memmove(memory + hook_offsets[target], thunk, len(thunk))
        old = c.c_uint()
        if not k.VirtualProtect(memory, 0x2000, 0x20, c.byref(old)):
            raise OSError('Native verifier protection failed')
        for name, (rva, size, offset) in methods.items():
            native[name] = c.WINFUNCTYPE(None, c.c_void_p, c.c_void_p)(memory + offset)
        rng = random.Random(3168745)
        total_frames = 0
        for case in range(2000):
            durations = [rng.choice([0, .01, .15, .7, 1.3]) for i in range(2)]
            for i, duration in enumerate(durations):
                struct.pack_into('<f', floats[i], 0x38, duration)
            status.update(state=0, now=0, delta=0, finished=False)
            q(machine, 0x140, 0)
            trace.clear()
            model = CharacterWaitScheduler(WaitProfile(*durations, True, 0))
            model.start(0, on_started=lambda: None, on_finished=lambda: None)
            native['wait_enter'](ptr(waits[0]), None)
            native['drain'](ptr(machine), None)
            for frame in range(1000):
                assert status['state'] == ['Play Death', 'Play Death Fade', 'Dead Idle'].index(model.state)
                assert status['finished'] == model.finished
                if status['finished']:
                    break
                state_before = status['state']
                if model.wait:
                    assert struct.unpack_from('<f', waits[state_before], 0x68)[0] == model.wait.timer
                status['delta'] = rng.choice([0, .001, .016, .05, .2, .7, 2])
                status['now'] += status['delta']
                trace.clear()
                native['update'](ptr(machine), ptr(states[state_before]))
                model.frame(status['now'], status['delta'], on_finished=lambda: None)
                if failures:
                    raise AssertionError(failures)
                assert trace[0] == ('update', state_before)
                assert sum(x[0] == 'update' for x in trace) == 1
                total_frames += 1
            else:
                raise AssertionError('Verifier did not reach dead idle')
        print(json.dumps(dict(cases=2000, frames=total_frames, mismatches=0,
            scope='Original Wait.OnEnter/OnUpdate and Fsm.UpdateState/UpdateStateChanges, controlled state update/transition hooks and clock; verifies one old-state update then transition drain. No graph lookup, visual/tween jobs, real frame delivery, full battle or server completion.', gameProcessAccess=False)))
    finally:
        k.VirtualFree(memory, 0, 0x8000)
        pe.close()


if __name__ == '__main__':
    main()
