"""Pure, bounded Craft/SlotEquipment receipt projection; never a final read.

Only a GearBatch against its exact baseline is admissible. A successful return
permits the owner to settle a small sequential burst, then reconcile normally.
No transport, Session/cache/store mutation, counters or publication lives here.
"""
import copy

import upgrade_batch
from protocol import decode, field, first

MAX_RECEIPT_BYTES = 1024 * 1024


class _Rejected(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise _Rejected(reason)


def _integer(value, minimum=0):
    _require(type(value) is int and minimum <= value < 2**63, 'invalid-quantity')
    return value


def _tokens(raw):
    """Retain original wire bytes, including unknown baseline fixed fields."""
    _require(type(raw) is bytes, 'invalid-message')
    pos = 0

    def varint():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            _require(pos < len(raw), 'truncated-message')
            byte = raw[pos]; pos += 1
            _require(shift < 63 or byte <= 1, 'invalid-varint')
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise _Rejected('invalid-varint')

    rows = []
    while pos < len(raw):
        start = pos; key = varint(); tag, wire = key >> 3, key & 7
        _require(0 < tag < 2**29, 'invalid-field')
        if wire == 0:
            value = varint()
        else:
            _require(wire in (1, 2, 5), 'invalid-wire-type')
            size = varint() if wire == 2 else (8 if wire == 1 else 4)
            _require(size <= len(raw) - pos, 'truncated-message')
            value = raw[pos:pos + size]; pos += size
        rows.append((tag, wire, value, raw[start:pos]))
    return rows


def _message(raw, schema):
    """Schema values are (wire type, repeated); unknown fields always reject."""
    result = {}
    for tag, wire, value, _ in _tokens(raw):
        _require(tag in schema and wire == schema[tag][0], 'unsupported-receipt-field')
        _require(schema[tag][1] or tag not in result, 'duplicate-scalar-field')
        result.setdefault(tag, []).append(value)
    return result


def _one(mapping, tag, default=None):
    values = mapping.get(tag, [])
    _require(type(values) is list and len(values) <= 1, 'duplicate-scalar-field')
    return values[0] if values else default


def _identity(value):
    _require(type(value) is bytes and bool(value), 'invalid-identity')
    result = value.decode('utf8')
    _require('\x00' not in result, 'invalid-identity')
    return result


def _replace(raw, tag, values):
    """Rewrite just one known field, preserving all other wire tokens exactly."""
    replacement = b''.join(field(tag, value) for value in values)
    out = []; inserted = False
    for current, _, _, original in _tokens(raw):
        if current == tag:
            if not inserted:
                out.append(replacement); inserted = True
        else:
            out.append(original)
    if not inserted:
        out.append(replacement)
    return b''.join(out)


def _resources(raw_rows, *, currency=False, receipt=False):
    """Receipt rows are additive; authoritative inventory IDs must be unique."""
    totals = {}; originals = {}; bonuses = {}
    schema = {1: (0 if currency else 2, False), 2: (0, False), 3: (0, False)}
    for raw in raw_rows:
        row = _message(raw, schema)
        identity = _integer(_one(row, 1, 1), 1) if currency else _identity(_one(row, 1))
        quantity = _integer(_one(row, 2, 0), 1 if receipt else 0)
        bonus = _integer(_one(row, 3, 0))
        _require(bonus < 2**31 and (not receipt or bonus == 0), 'unsupported-bonus-quantity')
        _require(receipt or identity not in originals, 'duplicate-inventory-identity')
        totals[identity] = _integer(totals.get(identity, 0) + quantity)
        originals[identity] = raw; bonuses[identity] = bonus
    return totals, originals, bonuses


def _slots(raw_rows):
    result = {}; originals = {}
    for raw in raw_rows:
        row = _message(raw, {1: (2, False), 2: (0, False)})
        slot = _integer(_one(row, 2, 0))
        _require(slot <= 5 and slot not in result, 'ambiguous-equipment-slot')
        result[slot] = _identity(_one(row, 1)); originals[slot] = raw
    return result, originals


def _costs(value):
    _require(type(value) is dict, 'invalid-plan')
    for identity, amount in value.items():
        _require(type(identity) is str and bool(identity) and '\x00' not in identity, 'invalid-plan')
        _integer(amount, 1)
    return value


def _baseline(plan, initial, profile):
    _require(isinstance(plan, upgrade_batch.GearBatch), 'invalid-plan')
    _require(type(initial) is dict and type(profile) is dict, 'invalid-baseline')
    _require(upgrade_batch._stamp(initial) == plan.source_stamp, 'stale-source-snapshot')
    _require(upgrade_batch._account(initial, profile) == plan.account_key, 'account-mismatch')
    for tag in (1, 2, 5):
        _require(type(_one(initial, tag)) is bytes, 'ambiguous-baseline')
    player = decode(initial[2][0])
    _integer(_one(player, 3), 1); _integer(_one(player, 19), 1)
    raw = initial[5][0]; inventory = decode(raw)
    _require(all(wire == 2 for tag, wire, _, _ in _tokens(raw) if tag in (1, 5, 9, 10)),
             'invalid-baseline-wire-type')
    # Validate the resource baseline including duplicate fields and bonuses,
    # which GearBatch's quantity-only planner intentionally does not model.
    wallet, _, bonuses = _resources(inventory.get(9, []), currency=True)
    materials, _, _ = _resources(inventory.get(5, []))
    gear, _, _ = _resources(inventory.get(10, []))
    _require(wallet == plan.before_wallet and materials == plan.before_materials
             and gear == plan.before_gear, 'plan-baseline-mismatch')
    _require(all(_integer(c.get('bonus', 0)) == bonuses[c['type']]
                 for c in profile['currencies']), 'profile-bonus-mismatch')
    # The owner normally supplies protocol.account(compact=True). An enriched
    # item cache cannot silently remain stale after a resource projection.
    _require('inventoryItems' not in profile, 'derived-inventory-cache-needs-reconciliation')
    unit_id = plan.row['unitId']; owned = {}
    for unit_raw in inventory.get(1, []):
        unit = decode(unit_raw); identity = _identity(_one(unit, 1))
        _require(all(wire == 2 for tag, wire, _, _ in _tokens(unit_raw) if tag in (1, 18)),
                 'invalid-baseline-wire-type')
        _require(identity not in owned, 'duplicate-owned-unit')
        owned[identity] = unit_raw
    _require(unit_id in owned and decode(owned[unit_id]) == plan.before_unit, 'unit-baseline-mismatch')
    unit = decode(owned[unit_id])
    _require(_identity(_one(unit, 2)).split(':')[0] == plan.row['base'], 'unit-definition-mismatch')
    old_slots, _ = _slots(unit.get(18, []))
    # The owner may opt into prepare(min_entries=1); default grouping policy
    # belongs to prepare, while receipt proof is identical for a solo action.
    _integer(plan.count, 1); _require(plan.count <= upgrade_batch.MAX_ENTRIES, 'invalid-plan')
    _integer(plan.credits)
    for cost in (plan.material_debits, plan.equipment_debits, plan.equipment_credits):
        _costs(cost)
    if plan.kind == 'gear-crafts':
        request = _message(plan.payload, {1: (2, True)})
        recipes = [_identity(r) for r in request.get(1, [])]
        _require((plan.service, plan.method) == ('CraftingRpc', 'Craft') and not plan.slots
                 and len(recipes) == len(set(recipes)) == plan.count
                 and sum(plan.equipment_credits.values()) == plan.count, 'invalid-plan')
    else:
        _require(plan.kind == 'gear-slots'
                 and (plan.service, plan.method) == ('UnitRpc', 'SlotEquipment'), 'unsupported-plan-kind')
        request = _message(plan.payload, {1: (2, False), 2: (2, True)})
        slots, _ = _slots(request.get(2, [])); debits = {}
        for identity in slots.values():
            debits[identity] = debits.get(identity, 0) + 1
        _require(_identity(_one(request, 1)) == unit_id and len(slots) == plan.count
                 and len(plan.slots) == plan.count and dict(plan.slots) == slots
                 and not (old_slots.keys() & slots.keys()) and debits == plan.equipment_debits
                 and plan.credits == 0 and not plan.material_debits and not plan.equipment_credits,
                 'invalid-plan')
    _require(plan.before_wallet.get(1, 0) >= plan.credits
             and all(materials.get(k, 0) >= v for k, v in plan.material_debits.items())
             and all(gear.get(k, 0) >= v for k, v in plan.equipment_debits.items()), 'resource-overdraw')
    return raw, inventory, owned[unit_id]


# These original scalar defaults carry no effect. Other resource/unknown fields
# reject even when zero. source_item_type is metadata, not an inventory amount.
_DEFAULTS = {25: 0, 27: 0, 28: 0, 29: 0, 32: b'', 34: 0, 35: 0, 37: 0}


def _segment(raw, allowed):
    schema = {tag: (2, True) for tag in allowed}
    schema[18] = (0, False)
    schema.update({tag: (2 if type(value) is bytes else 0, False)
                   for tag, value in _DEFAULTS.items()})
    part = _message(raw, schema)
    if 18 in part:
        _integer(part[18][0], 1)
    for tag, value in _DEFAULTS.items():
        _require(_one(part, tag, value) == value, 'unsupported-inventory-effect')
    return part


def _unit_echo(plan, unit_raw, echoes):
    _require(len(echoes) == 1, 'explicit-owned-unit-echo-required')
    before = decode(unit_raw); echo = decode(echoes[0])
    _require(_one(echo, 1) == _one(before, 1), 'unit-echo-identity-mismatch')
    # Only equipment may change. Sparse echoes may omit original fields; every
    # field they DO contain must be byte-identical to the authoritative value.
    baseline_tokens = {}
    for tag, wire, value, _ in _tokens(unit_raw):
        baseline_tokens.setdefault(tag, []).append((wire, value))
    echo_tokens = {}
    for tag, wire, value, _ in _tokens(echoes[0]):
        _require(tag != 18 or wire == 2, 'invalid-unit-echo-wire-type')
        echo_tokens.setdefault(tag, []).append((wire, value))
    for tag, values in echo_tokens.items():
        if tag != 18:
            _require(values == baseline_tokens.get(tag), 'unrelated-unit-field-changed')
    old_slots, originals = _slots(before.get(18, []))
    slots, slot_raw = _slots(echo.get(18, [])); requested = dict(plan.slots)
    _require(all(slots.get(k) == v for k, v in requested.items()), 'requested-slots-not-confirmed')
    _require(all(k in requested or old_slots.get(k) == v for k, v in slots.items()),
             'unrequested-slot-change')
    # Merge confirmed assignments into the full old Unit. Keep untouched slot
    # encodings, omitted skills/relic/mods/stat messages and unknown extensions.
    originals.update({slot: slot_raw[slot] for slot in requested})
    return _replace(unit_raw, 18, list(originals.values()))


def _adjust(inventory_raw, inventory, tag, credits, debits, *, currency=False):
    if not credits and not debits:
        return inventory_raw
    counts, originals, _ = _resources(inventory.get(tag, []), currency=currency)
    for identity in credits.keys() | debits.keys():
        # Gross debits must be affordable BEFORE the credit, including when a
        # recipe consumes and produces the same equipment identity.
        _require(counts.get(identity, 0) >= debits.get(identity, 0), 'resource-overdraw')
        quantity = _integer(counts.get(identity, 0) + credits.get(identity, 0) - debits.get(identity, 0))
        raw = originals.get(identity, field(1, identity))
        originals[identity] = _replace(raw, 2, [quantity])
    return _replace(inventory_raw, tag, list(originals.values()))


def project(plan: upgrade_batch.GearBatch, initial, profile, response, diagnostic=None):
    """Return (new_initial, new_profile), or None without mutating any input.

    The caller owns sequencing, request-token checks, publication, rollback and
    the mandatory final authoritative reconciliation. Diagnostics are static
    reason codes only; no account IDs or native bytes are copied into them.
    """
    if type(diagnostic) is dict:
        diagnostic.pop('reason', None)
    try:
        inventory_raw, inventory, unit_raw = _baseline(plan, initial, profile)
        _require(type(response) is dict and set(response) == {1}, 'unsupported-response-fields')
        delta_raw = _one(response, 1)
        _require(delta_raw is not None, 'inventory-delta-missing')
        _require(type(delta_raw) is bytes and len(delta_raw) <= MAX_RECEIPT_BYTES,
                 'invalid-or-oversized-receipt')
        delta = _message(delta_raw, {1: (2, False), 2: (2, False), 4: (2, False), 6: (0, False)})
        if 4 in delta:
            delta[4][0].decode('utf8')
        if 6 in delta:
            _integer(delta[6][0])
        slotting = plan.kind == 'gear-slots'
        credit = _segment(_one(delta, 1, b''), {2} if slotting else {13})
        debit = _segment(_one(delta, 2, b''), {1, 4, 13})
        currencies, _, _ = _resources(debit.get(1, []), currency=True, receipt=True)
        materials, _, _ = _resources(debit.get(4, []), receipt=True)
        equipment, _, _ = _resources(debit.get(13, []), receipt=True)
        grants, _, _ = _resources(credit.get(13, []), receipt=True)
        _require(currencies == ({1: plan.credits} if plan.credits else {}), 'currency-debit-mismatch')
        _require(materials == plan.material_debits, 'material-debit-mismatch')
        _require(equipment == plan.equipment_debits, 'equipment-debit-mismatch')
        _require(grants == plan.equipment_credits, 'equipment-credit-mismatch')
        if slotting:
            updated_unit = _unit_echo(plan, unit_raw, credit.get(2, []))
            inventory_raw = _replace(inventory_raw, 1,
                                     [updated_unit if raw == unit_raw else raw for raw in inventory.get(1, [])])
        inventory_raw = _adjust(inventory_raw, inventory, 9, {}, currencies, currency=True)
        inventory_raw = _adjust(inventory_raw, inventory, 5, {}, materials)
        inventory_raw = _adjust(inventory_raw, inventory, 10, grants, equipment)
        updated = copy.deepcopy(initial); result = copy.deepcopy(profile)
        updated[5] = [inventory_raw]
        for row in result['currencies']:
            if row['type'] in currencies:
                row['quantity'] -= currencies[row['type']]
        _require(not upgrade_batch.verify(plan, updated, result), 'projected-state-mismatch')
        return updated, result
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError) as error:
        if type(diagnostic) is dict:
            diagnostic['reason'] = str(error) if isinstance(error, _Rejected) else 'malformed-or-incomplete-receipt'
        return None
