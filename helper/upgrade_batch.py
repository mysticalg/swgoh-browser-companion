"""Native grouped gear requests, followed by one authoritative snapshot/group.

No transport, hooks, purchases or polling on import. This does not speculate
from incomplete InventoryDelta.Unit records or issue concurrent Session calls.
The owner supplies its already-selected unit/target and normal account queue.
"""
from collections import OrderedDict
from dataclasses import dataclass, field as datafield
import copy
import hashlib
import threading

from protocol import decode, first, text, field, account_snapshot

MAX_ENTRIES = 6
HISTORY_LIMIT = 128
_states_lock = threading.Lock()


class UpgradeBatchBlocked(RuntimeError):
    pass


def _integer(value, minimum=0, maximum=2**63 - 1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('Invalid upgrade resource quantity')
    return value


def _encode(message):
    return b''.join(field(tag, value) for tag, values in sorted(message.items()) for value in values)


def _stamp(initial):
    return hashlib.sha256(_encode(initial)).digest()


def _wallet(profile):
    result = {}
    for row in profile.get('currencies', []):
        kind = _integer(row['type'], 1)
        if kind in result:
            raise ValueError('Duplicate currency identity')
        result[kind] = _integer(row['quantity'])
    return result


def _counts(inventory, tag):
    result = {}
    for raw in inventory.get(tag, []):
        row = decode(raw); identity = text(row, 1)
        if not identity or identity in result:
            raise ValueError('Ambiguous inventory identity')
        result[identity] = _integer(first(row, 2))
    return result


def _cost(rows):
    result = {}
    for row in rows:
        identity = row['id']; quantity = _integer(row['quantity'], 1)
        if not isinstance(identity, str) or not identity:
            raise ValueError('Invalid resource identity')
        result[identity] = result.get(identity, 0) + quantity
    return result


def _unit(initial, unit_id):
    inventory = decode(first(initial, 5, b''))
    rows = [decode(raw) for raw in inventory.get(1, []) if text(decode(raw), 1) == unit_id]
    if len(rows) != 1:
        raise ValueError('Exact owned unit instance required')
    return inventory, rows[0]


def _slots(unit):
    result = {}
    for raw in unit.get(18, []):
        row = decode(raw); slot = _integer(first(row, 2), 0, 5); identity = text(row, 1)
        if not identity or slot in result:
            raise ValueError('Ambiguous equipped slot')
        result[slot] = identity
    return result


def _account(initial, profile):
    identity = first(initial, 1, b'')
    player = decode(first(initial, 2, b'')); inventory = decode(first(initial, 5, b''))
    if (not isinstance(identity, bytes) or not 1 <= len(identity) <= 256
            or str(first(player, 19)) != str(profile.get('allyCode'))
            or first(player, 3) != profile.get('level')):
        raise ValueError('Complete matching native account snapshot required')
    native = {}
    for raw in inventory.get(9, []):
        row = decode(raw); kind = _integer(first(row, 1, 1), 1)
        if kind in native:
            raise ValueError('Duplicate native currency')
        native[kind] = _integer(first(row, 2))
    if native != _wallet(profile):
        raise ValueError('Native and profile balances disagree')
    return hashlib.sha256(identity).digest()


@dataclass(frozen=True)
class GearBatch:
    kind: str
    count: int
    credits: int
    service: str
    method: str
    payload: bytes = datafield(repr=False)
    row: dict = datafield(repr=False)
    before_unit: dict = datafield(repr=False)
    before_gear: dict = datafield(repr=False)
    before_materials: dict = datafield(repr=False)
    before_wallet: dict = datafield(repr=False)
    equipment_debits: dict = datafield(repr=False)
    material_debits: dict = datafield(repr=False)
    equipment_credits: dict = datafield(repr=False)
    slots: tuple = datafield(repr=False)
    account_key: bytes = datafield(repr=False)
    source_stamp: bytes = datafield(repr=False)
    request_token: object = datafield(repr=False)

    @property
    def identity(self):
        return hashlib.sha256(self.source_stamp + self.payload + self.method.encode()).digest()


def prepare(initial, profile, row, *, equipment_data, crafting_data, craft_step,
            credit_limit, max_entries=MAX_ENTRIES, request_token=None, min_entries=2):
    """Expand only an owner's authorized immediate gear tier, never other units.

    A quote must carry gearBatchAllowed and authorizedGearTarget. Slot-action
    quests deliberately do not grant that permission, including their crafts.
    Distinct ready recipes only: the group never relies on a newly crafted item
    becoming an ingredient in the same RPC, or on duplicate recipe semantics.
    """
    _integer(credit_limit)
    _integer(max_entries, 2, MAX_ENTRIES)
    _integer(min_entries,1,max_entries)
    if (row.get('gearBatchAllowed') is not True or row.get('questCounter')
            or row.get('kind') not in ('craft', 'gear-slot')):
        return None
    account = _account(initial, profile)
    inventory, unit = _unit(initial, row['unitId'])
    tier = first(unit, 19, 1); target = row.get('authorizedGearTarget')
    if (type(target) is not int or not tier < target <= 13
            or text(unit, 2).split(':')[0] != row['base']):
        return None
    pieces = equipment_data['units'].get(row['base'], {}).get(str(tier), [])
    if len(pieces) != 6:
        return None
    occupied = _slots(unit)
    gear = _counts(inventory, 10); materials = _counts(inventory, 5)
    wallet = _wallet(profile); available_gear = dict(gear); available_materials = dict(materials)
    money = min(credit_limit, wallet.get(1, 0))
    equip = []; recipes = []; material_cost = {}; equipment_cost = {}; outputs = {}; credits = 0
    reserved_slots = set()
    if row['kind'] == 'craft':
        for slot, item in enumerate(pieces):
            if slot not in occupied and available_gear.get(item, 0) > 0:
                available_gear[item] -= 1;reserved_slots.add(slot)
    for slot, item in enumerate(pieces):
        if slot in occupied or slot in reserved_slots:
            continue
        meta = equipment_data['equipment'].get(item, {})
        if (first(unit, 9) < meta.get('level', 999)
                or meta.get('rarity', 8) not in (0, 8) and first(unit, 8) < meta['rarity']):
            continue
        if row['kind'] == 'gear-slot':
            if available_gear.get(item, 0) > 0:
                equip.append((slot, item));available_gear[item] -= 1
            if len(equip) >= max_entries:
                break
            continue
        # Owned pieces are reserved for their slots, not fed into other crafts.
        step = craft_step(item, available_gear, available_materials, profile['level'])
        if not step or step.get('recipe') in recipes:
            continue
        recipe = crafting_data['recipes'].get(step.get('recipe'))
        if (not recipe or recipe.get('craftRequirement') or recipe.get('requiredEraLevel')
                or recipe.get('unlockLevel', 0) > profile['level']):
            continue
        result = recipe['result']
        if (result.get('type') != 11 or result.get('minQuantity') != 1
                or result.get('maxQuantity') != 1 or result.get('id') != step.get('item')):
            continue
        mc = {}; ec = {}; cost = 0; supported = True
        for ingredient in recipe['ingredients']:
            quantity = _integer(ingredient.get('minQuantity'), 1)
            if quantity != ingredient.get('maxQuantity'):
                supported = False;break
            kind, identity = ingredient['type'], ingredient['id']
            if kind == 3 and identity == 'GRIND':
                cost += quantity
            elif kind in (7, 11):
                totals = mc if kind == 7 else ec;totals[identity] = totals.get(identity, 0) + quantity
            else:
                supported = False;break
        if (not supported or cost != step['credits'] or mc != _cost(step['materials'])
                or ec != _cost(step['equipment']) or credits + cost > money
                or any(available_materials.get(k, 0) < v for k, v in mc.items())
                or any(available_gear.get(k, 0) < v for k, v in ec.items())):
            continue
        recipes.append(step['recipe']);credits += cost
        for quantities, available, totals in ((mc, available_materials, material_cost), (ec, available_gear, equipment_cost)):
            for identity, quantity in quantities.items():
                available[identity] -= quantity;totals[identity] = totals.get(identity, 0) + quantity
        outputs[step['item']] = outputs.get(step['item'], 0) + 1
        # Intentionally do NOT add outputs to available_gear inside this group.
        if len(recipes) >= max_entries:
            break
    if row['kind'] == 'gear-slot':
        if len(equip) < min_entries or (row['slot'], row['item']) not in equip:
            return None
        equipment_cost = _cost([{'id': identity, 'quantity': 1} for _, identity in equip])
        payload = field(1, row['unitId']) + b''.join(field(2, field(1, item) + field(2, slot)) for slot, item in equip)
        service, method, kind, count = 'UnitRpc', 'SlotEquipment', 'gear-slots', len(equip)
    else:
        if len(recipes) < min_entries or row['recipe'] not in recipes:
            return None
        payload = b''.join(field(1, recipe) for recipe in recipes)
        service, method, kind, count = 'CraftingRpc', 'Craft', 'gear-crafts', len(recipes)
    return GearBatch(kind, count, credits, service, method, payload, copy.deepcopy(row), copy.deepcopy(unit),
                     gear, materials, wallet, equipment_cost, material_cost, outputs, tuple(equip),
                     account, _stamp(initial), request_token)


def verify(plan, initial, profile):
    """Full server snapshot, not a reconstructed Unit or optimistic quest count."""
    reasons = []
    try:
        if _account(initial, profile) != plan.account_key:
            return ['account-scope-changed']
        inventory, unit = _unit(initial, plan.row['unitId'])
        for tag in (1, 2, 8, 9, 10, 16, 19, 21, 22):
            if unit.get(tag, []) != plan.before_unit.get(tag, []):
                reasons.append('unexpected-unit-field-' + str(tag))
        expected_slots = _slots(plan.before_unit)
        expected_slots.update(dict(plan.slots))
        if _slots(unit) != expected_slots:
            reasons.append('equipment-slots-not-fully-confirmed')
        wallet = _wallet(profile)
        for kind in set(wallet) | set(plan.before_wallet):
            expected = plan.before_wallet.get(kind, 0) - (plan.credits if kind == 1 else 0)
            if wallet.get(kind, 0) != expected:
                reasons.append('currency-' + str(kind) + '-mismatch')
        for label, tag, before, debits, grants in (
                ('material', 5, plan.before_materials, plan.material_debits, {}),
                ('equipment', 10, plan.before_gear, plan.equipment_debits, plan.equipment_credits)):
            after = _counts(inventory, tag)
            for identity in set(debits) | set(grants):
                if after.get(identity, 0) != before.get(identity, 0) - debits.get(identity, 0) + grants.get(identity, 0):
                    reasons.append(label + '-quantity-mismatch:' + identity)
            for identity in set(before) - set(debits) - set(grants):
                if after.get(identity, 0) < before[identity]:
                    reasons.append(label + '-unexpected-spending:' + identity)
    except (ValueError, TypeError, KeyError):
        reasons.append('malformed-or-incomplete-confirmation-snapshot')
    return reasons


class _State:
    def __init__(self):
        self.lock = threading.Lock();self.history = OrderedDict();self.blocked = False;self.account_key = None


class NativeGearBatchRunner:
    """One native request and one full read/group, under the owning account queue.

    Repeated intent IDs never resend. History is bounded per Session/process;
    persistence/restart identity belongs to the owner. The owner MUST perform
    its ordinary fresh snapshot/replan before beginning another run after an
    unconfirmed group. No automatic action retry or state projection is done.
    """
    def __init__(self, session, *, snapshot=None, checkpoint=None):
        self.session = session;self.snapshot = snapshot or (lambda: account_snapshot(session))
        if checkpoint is None:
            from job_control import checkpoint
        self.checkpoint = checkpoint
        with _states_lock:
            state = getattr(session, '_native_gear_batch_state', None)
            if state is None:
                state = session._native_gear_batch_state = _State()
            self.state = state

    def accept_fresh_baseline(self, profile):
        """Owner calls ONLY after its existing successful GetInitialData read."""
        if not self.state.lock.acquire(blocking=False):
            raise UpgradeBatchBlocked('Another gear batch is in flight')
        try:
            account = _account(self.session._initial, profile)
            if self.state.account_key is not None and self.state.account_key != account:
                raise UpgradeBatchBlocked('A Session cannot switch accounts inside the gear runner')
            self.state.account_key = account;self.state.blocked = False
        finally:
            self.state.lock.release()

    def execute(self, plan, intent_id):
        if not isinstance(plan, GearBatch) or not isinstance(intent_id, str) or not 1 <= len(intent_id) <= 128:
            raise ValueError('Prepared native gear batch and stable intent ID required')
        if not self.state.lock.acquire(blocking=False):
            raise UpgradeBatchBlocked('Another gear batch is in flight')
        sent = False
        try:
            previous = self.state.history.get(intent_id)
            if previous:
                if previous['identity'] != plan.identity:
                    raise UpgradeBatchBlocked('Intent reused for a different gear batch')
                return None, dict(copy.deepcopy(previous['result']), duplicate=True, creditsSpent=0)
            if self.state.blocked:
                raise UpgradeBatchBlocked('Unconfirmed gear batch requires a fresh owner snapshot and replan')
            if self.state.account_key is not None and self.state.account_key != plan.account_key:
                raise UpgradeBatchBlocked('A Session cannot switch accounts inside the gear runner')
            self.state.account_key = plan.account_key
            if _stamp(self.session._initial) != plan.source_stamp or getattr(self.session, '_request_token', None) != plan.request_token:
                raise UpgradeBatchBlocked('Stale native snapshot or Session sequence')
            self.checkpoint()
            self.state.history[intent_id] = {'identity': plan.identity, 'result': {'status': 'unconfirmed', 'creditsSpent': 0}}
            while len(self.state.history) > HISTORY_LIMIT:
                self.state.history.popitem(last=False)
            sent = True
            initial_before=copy.deepcopy(self.session._initial)
            response = self.session.rpc(plan.service, plan.method, plan.payload)
            # The default confirms by a full read. The bounded receipt runner
            # may instead prove exact inventory effects, then reconcile once.
            profile,mismatches,confirmation = self._confirmation(plan,response,initial_before)
            result = {'status': 'upgraded' if not mismatches else 'unverified', 'kind': plan.kind,
                      'actionsGrouped': plan.count, 'creditsSpent': max(0, plan.before_wallet.get(1, 0) - _wallet(profile).get(1, 0)),
                      'expectedCredits': plan.credits, 'mismatches': mismatches,
                      'snapshotConfirmed': not mismatches and confirmation!='response', 'confirmationSource':confirmation,
                      'responseConfirmed':not mismatches and confirmation=='response','nativeInventoryDeltaPresent': bool(response.get(1)),
                      'duplicate': False, 'error': None if not mismatches else 'Grouped gear result did not match the confirmed snapshot; stopped without retrying'}
            if mismatches:
                self.state.blocked = True
            self.state.history[intent_id]['result'] = copy.deepcopy(result)
            return profile, result
        except BaseException as failure:
            if sent:
                self.state.blocked = True
                code = getattr(failure, 'code', None)
                self.state.history[intent_id]['result'].update(
                    status='rejected' if type(code) is int else 'unconfirmed',
                    **({'serverCode': code} if type(code) is int else {}),
                    error='Server declined native gear group; no retry was sent' if type(code) is int
                    else 'Native gear group could not be confirmed; no retry was sent')
            raise
        finally:
            self.state.lock.release()

    def _confirmation(self,plan,response,initial_before):
        profile=self.snapshot()
        return profile,verify(plan,self.session._initial,profile),'snapshot'
