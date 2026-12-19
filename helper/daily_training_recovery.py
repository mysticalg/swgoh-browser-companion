"""One-dispatch scope for a rejected generic daily-training candidate.

Only an explicit matching native RECORDNOTFOUND may keep the held state.
The rejection changes no projected value, and forces final reconciliation.
"""
import copy
import hashlib
import threading
from contextlib import contextmanager

import protocol
from protocol import decode, first, text, field

_SCOPE = '_daily_training_attempt'
# Native training can reject an otherwise valid owned candidate when the
# server's roster record is stale (both codes are observed for this same
# RECORDNOTFOUND-style condition).  These are candidate-level declines: no
# account mutation is accepted, so Smart Complete may retain the held state,
# exclude this unit, and continue with the next daily task.
REJECTED_CODES = frozenset((32, 40))


def rejected_bases(session):
    local = getattr(session, '_smart_snapshot', None)
    return frozenset(getattr(local, '_daily_training_rejected_bases', ())) if getattr(local, 'end_only', False) else frozenset()


class _Attempt:
    def __init__(self, session, local, row, payload):
        self.session, self.local, self.owner = session, local, threading.current_thread()
        self.base, self.unit_id = row['base'], row['unitId']
        self.fingerprint = hashlib.sha256(self.unit_id.encode()).hexdigest()
        self.payload = payload
        self.initial = copy.deepcopy(session._initial)
        self.serial = local.serial
        self.dispatches = 0
        self.eligible = self.rejected = False
        self.failure = None


def _prepare(session, row, daily_id):
    local = getattr(session, '_smart_snapshot', None)
    if (not protocol.native_session(session) or not getattr(local, 'end_only', False)
            or not local.valid or local.profile is None or getattr(session, _SCOPE, None) is not None
            or type(row) is not dict or row.get('kind') != 'training'
            or row.get('base') in rejected_bases(session) or len(rejected_bases(session)) >= 3):
        return None
    initial, profile = session._initial, local.profile
    daily = [q for q in profile.get('dailies', ()) if q.get('id') == daily_id and 'train_character' in q.get('id', '')]
    if len(daily) != 1 or daily[0].get('claimed') or daily[0].get('current', 0) >= daily[0].get('target', 0):
        return None
    from events import UNITS
    import traincraft
    base, identity = row.get('base'), row.get('unitId')
    if type(identity) is not str or not identity or UNITS.get(base, {}).get('type') != 1:
        return None
    inventory = decode(first(initial, 5, b''))
    units = [decode(raw) for raw in inventory.get(1, ())]
    matches = [unit for unit in units if text(unit, 1) == identity]
    same_base = [unit for unit in units if text(unit, 2).split(':')[0] == base]
    if len(matches) != 1 or len(same_base) != 1 or matches[0] is not same_base[0]:
        return None
    unit = matches[0]
    if (unit.get(1) != [identity.encode('utf8')] or len(unit.get(2, ())) != 1
            or type(first(unit, 2)) is not bytes or first(unit, 2).decode('utf8').split(':')[0] != base
            or len(unit.get(9, ())) != 1 or type(first(unit, 9)) is not int or first(unit, 9) < 1
            or len(unit.get(10, ())) > 1 or type(first(unit, 10)) is not int or first(unit, 10) < 0
            or type(row.get('target')) is not int
            or row['target'] != first(unit, 9) + 1 or not 1 < row['target'] <= profile.get('level', 0)
            or str(first(decode(first(initial, 2, b'')), 19)) != str(profile.get('allyCode'))):
        return None
    materials = row.get('materials')
    if type(materials) is not list or not 1 <= len(materials) <= 100:
        return None
    owned = [decode(raw) for raw in inventory.get(5, ())]
    seen = set()
    for material in materials:
        if type(material) is not dict or set(material) != {'id', 'quantity'}:
            return None
        name, quantity = material['id'], material['quantity']
        if (type(name) is not str or name in seen or type(quantity) is not int or not 0 < quantity < 2**53
                or traincraft.DATA['trainingMaterials'].get(name, {}).get('type') != 2):
            return None
        records = [record for record in owned if text(record, 1) == name]
        if (len(records) != 1 or records[0].get(1) != [name.encode('utf8')]
                or len(records[0].get(2, ())) != 1 or type(first(records[0], 2)) is not int
                or first(records[0], 2) < quantity):
            return None
        seen.add(name)
    payload = field(1, identity) + b''.join(field(3, field(1, row['id']) + field(2, row['quantity'])) for row in materials)
    return _Attempt(session, local, row, payload)


@contextmanager
def scoped(session, row, daily_id):
    try:
        attempt = _prepare(session, row, daily_id)
    except (ValueError, TypeError, KeyError, IndexError):
        attempt = None
    previous = getattr(session, _SCOPE, None)
    if attempt is not None:
        setattr(session, _SCOPE, attempt)
    try:
        yield attempt
    finally:
        if attempt is not None:
            if previous is None:
                delattr(session, _SCOPE)
            else:
                setattr(session, _SCOPE, previous)


def dispatched(session, pair, payload):
    local = getattr(session, '_smart_snapshot', None)
    if pair == ('UnitRpc', 'TrainUnit') and getattr(local, 'end_only', False):
        try:
            identity = text(decode(payload), 1)
        except (ValueError, TypeError, KeyError, IndexError):
            identity = None
        if identity and identity in getattr(local, '_daily_training_rejected_ids', ()):
            raise local.unavailable('Rejected training target must not be retried in this Smart run')
    attempt = getattr(session, _SCOPE, None)
    if not isinstance(attempt, _Attempt) or attempt.owner is not threading.current_thread():
        return
    attempt.dispatches += 1
    attempt.eligible = bool(attempt.dispatches == 1 and attempt.session is session
        and attempt.local is local and local.valid and local.end_only
        and local.serial == attempt.serial and session._initial == attempt.initial
        and pair == ('UnitRpc', 'TrainUnit') and type(payload) is bytes and payload == attempt.payload)


def retain_rejected(session, pair, payload, failure):
    attempt = getattr(session, _SCOPE, None)
    local = getattr(session, '_smart_snapshot', None)
    if (not isinstance(attempt, _Attempt) or attempt.owner is not threading.current_thread()
            or attempt.session is not session or attempt.local is not local or not attempt.eligible
            or attempt.rejected or attempt.dispatches != 1 or not local.end_only or not local.valid
            or local.serial != attempt.serial or session._initial != attempt.initial
            or pair != ('UnitRpc', 'TrainUnit') or payload != attempt.payload
            or not isinstance(failure, protocol.RpcError) or type(failure.code) is not int or failure.code not in REJECTED_CODES
            or (getattr(failure, 'rpc_service', None), getattr(failure, 'rpc_method', None)) != pair):
        return False
    attempt.rejected = True
    attempt.failure = failure
    # Mark this exact exception before it reaches the outer Smart failure
    # observer.  Without this marker code 40 was treated as an uncertain write
    # and quarantined the account even though the local baseline was unchanged.
    failure._smart_declined = True
    local._daily_training_rejected_bases = {*rejected_bases(session), attempt.base}
    local._daily_training_rejected_ids = {*getattr(local, '_daily_training_rejected_ids', ()), attempt.unit_id}
    # A rejected-only run has no commit(). Still retain the exact expected
    # unchanged baseline so final observe() cannot skip its verification.
    local.initial = copy.deepcopy(session._initial)
    local.dirty = True
    return True


def verify(initial, fresh, issue, mod_signature):
    """Exact resource/progression proof after the narrowly admitted rejection."""
    valid = True
    before, after = decode(first(initial, 5, b'')), decode(first(fresh, 5, b''))
    def resources(inventory, tag):
        result = {}
        for raw in inventory.get(tag, ()):
            row = decode(raw);identity = text(row, 1);quantity = first(row, 2);bonus = first(row, 3)
            if (not identity or identity in result or row.get(1) != [identity.encode('utf8')]
                    or len(row.get(2, ())) > 1 or type(quantity) is not int or not 0 <= quantity < 2**53
                    or len(row.get(3, ())) > 1 or type(bonus) is not int or not 0 <= bonus < 2**53):
                raise ValueError('Ambiguous reconciliation resource')
            result[identity] = quantity, bonus
        return result
    for tag in (5, 10):
        try:
            old, new = resources(before, tag), resources(after, tag)
        except (ValueError, TypeError, KeyError, IndexError):
            valid = False;issue('inventory', 'rejectedTrainingProofComplete', True, False, inventoryField=tag)
            continue
        for identity in old.keys() | new.keys():
            for index, label in enumerate(('quantity', 'bonus')):
                if old.get(identity, (0, 0))[index] != new.get(identity, (0, 0))[index]:
                    valid = False
                    issue('inventory', label, old.get(identity, (0, 0))[index], new.get(identity, (0, 0))[index], inventoryField=tag, itemId=identity)
    def units(inventory):
        result = {}
        for raw in inventory.get(1, ()):
            unit = decode(raw);identity = text(unit, 1)
            if (not identity or identity in result or unit.get(1) != [identity.encode('utf8')]
                    or any(len(unit.get(tag, ())) > 1 for tag in (2, 8, 9, 10, 19, 22))):
                raise ValueError('Ambiguous reconciliation unit')
            result[identity] = unit
        return result
    try:
        old, new = units(before), units(after)
        if old.keys() != new.keys():
            valid = False;issue('unit', 'ownedSetMatches', True, False)
        for identity, unit in old.items():
            current = new.get(identity, {})
            name = text(unit, 2).split(':')[0]
            fields = [(2, 'definition', ''), (8, 'stars', 8), (9, 'level', 0), (10, 'xp', 0), (19, 'gearTier', 1)]
            for tag, label, default in fields:
                expected, actual = first(unit, tag, default), first(current, tag, default)
                if expected != actual:
                    valid = False
                    # Definition bytes are public base IDs, but do not echo a
                    # missing/changed native instance or arbitrary wire value.
                    issue('unit', label, 'unchanged' if tag == 2 else expected,
                          'different' if tag == 2 else actual, unit=name)
            for tag, label in ((16, 'skills'), (18, 'gearSlots'), (23, 'purchasedAbilities')):
                if sorted(unit.get(tag, ())) != sorted(current.get(tag, ())):
                    valid = False;issue('unit', label+'Match', True, False, unit=name)
            if first(decode(first(unit, 22, b'')), 1, 1) != first(decode(first(current, 22, b'')), 1, 1):
                valid = False;issue('unit', 'relicMatches', True, False, unit=name)
            if sorted(mod_signature(raw) for raw in unit.get(21, ())) != sorted(mod_signature(raw) for raw in current.get(21, ())):
                valid = False;issue('unit', 'modsMatch', True, False, unit=name)
    except (ValueError, TypeError, KeyError, IndexError):
        valid = False;issue('unit', 'rejectedTrainingProofComplete', True, False)
    return valid
