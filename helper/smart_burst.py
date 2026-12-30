"""Bounded native multi-mission SIM packing; never concurrent calls on a Session.

Opt-in caller integration only. No hooks, polling, requests or runtime changes
occur on import. A resource-confirmed group is not proof of any quest counter.
"""
from collections import OrderedDict
from dataclasses import dataclass, field as datafield
import copy
import hashlib
import json
import math
import threading

from protocol import decode, first, text, field, energy_snapshot, account_snapshot, RpcError
from receipt_state import has_unknown

MAX_TARGETS = 3
MAX_SIMS = 20
HISTORY_LIMIT = 128
_state_lock = threading.Lock()
_CAMPAIGNS = {'C00', 'C01L', 'C01D', 'C01H', 'C01MB', 'C01SP'}


class BurstBlocked(RuntimeError):
    """Caller must replan/reconcile; the module never retries."""


def _integer(value, minimum=0, maximum=2**63 - 1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('Invalid confirmed resource quantity')
    return value


def _wallet(profile):
    result = {}
    for row in profile.get('currencies', []):
        kind = _integer(row['type'], 1)
        if kind in result:
            raise ValueError('Duplicate confirmed currency')
        result[kind] = _integer(row['quantity'])
    return result


def _energies(profile):
    result = {}
    for row in profile.get('energy', []):
        kind = _integer(row['type'], 1)
        if kind in result:
            raise ValueError('Duplicate confirmed energy')
        result[kind] = _integer(row['current'])
    return result


def _bind_confirmed(initial, profile):
    if not isinstance(initial, dict) or not isinstance(profile, dict):
        raise ValueError('A complete confirmed native snapshot is required')
    for tag in (1, 2, 5):
        if len(initial.get(tag, [])) != 1 or type(initial[tag][0]) is not bytes:
            raise ValueError('Native player identity, Player and Inventory are required')
    if not initial[1][0] or len(initial[1][0]) > 256:
        raise ValueError('Native player identity is unavailable')
    player = decode(initial[2][0]); inventory = decode(initial[5][0])
    if (len(player.get(19, [])) != 1 or str(first(player, 19)) != str(profile.get('allyCode') or '')
            or len(player.get(3, [])) != 1 or first(player, 3) != profile.get('level')):
        raise ValueError('Native account identity/level did not match the confirmed profile')
    now = profile.get('serverTime')
    if type(now) not in (int, float) or not math.isfinite(now) or now <= 0:
        raise ValueError('Confirmed server time is unavailable')
    currencies = [decode(raw) for raw in inventory.get(9, [])]
    native_wallet = {}
    for row in currencies:
        kind = _integer(first(row, 1, 1), 1)
        if kind in native_wallet:
            raise ValueError('Native currency identity is ambiguous')
        native_wallet[kind] = _integer(first(row, 2))
    native_energy = {}
    for raw in player.get(4, []):
        row = energy_snapshot(raw, now); kind = row['type']
        if kind in native_energy:
            raise ValueError('Native energy identity is ambiguous')
        native_energy[kind] = row['current']
    if native_wallet != _wallet(profile) or native_energy != _energies(profile):
        raise ValueError('Native balances did not match the confirmed profile')


def _stamp(initial, profile):
    """Private digest only; never serializes raw account envelopes to output."""
    h = hashlib.sha256()
    for tag, values in sorted(initial.items()):
        for value in values:
            raw = field(tag, value)
            h.update(len(raw).to_bytes(8, 'little'))
            h.update(raw)
    safe = {k: profile.get(k) for k in ('allyCode', 'level', 'xp', 'serverTime',
                                      'syncedAt', 'snapshotRevision')}
    safe.update(currencies=_wallet(profile), energy=_energies(profile))
    h.update(json.dumps(safe, sort_keys=True, allow_nan=False).encode())
    return h.digest()


@dataclass(frozen=True)
class SimBurst:
    account_id: str
    targets: tuple
    requested_sims: int
    requested_energy: tuple
    payload: bytes = datafield(repr=False)
    source_stamp: bytes = datafield(repr=False)
    profile: dict = datafield(repr=False, compare=False)
    initial: dict = datafield(repr=False, compare=False)
    request_token: object = datafield(repr=False, compare=False, default=None)


def prepare(initial, profile, targets, *, limit=MAX_TARGETS, missions=None):
    """Pack independently authorized goals from one *confirmed* snapshot.

    No event/capped/cooldown/conditional-cost missions, refills, claims, battle
    starts or upgrades are admitted. The caller owns objective dependencies.
    Both total targets and total SIMs are bounded, across all energy pools.
    """
    from activities import MISSIONS, ENERGY_IDS, mission_key
    _bind_confirmed(initial, profile)
    if type(limit) is not int or not 1 <= limit <= MAX_TARGETS:
        raise ValueError('Choose a burst limit from 1 to 3')
    if not isinstance(targets, (list, tuple)) or not 1 <= len(targets) <= limit:
        raise ValueError('Choose 1 to burst-limit independent mission targets')
    account_id = str(profile.get('allyCode') or '')
    if (not account_id or profile.get('pendingVerification')
            or str(first(decode(first(initial, 2, b'')), 19)) != account_id):
        raise ValueError('A confirmed account snapshot is required')
    missions = MISSIONS if missions is None else missions
    available = {}
    for raw in initial.get(62, []):
        status = decode(raw)
        identifier = first(status, 1, b'')
        if first(status, 2) == 7:
            key = mission_key(decode(identifier))
            if key in available:
                raise ValueError('Ambiguous confirmed mission state')
            available[key] = identifier
    import inbox
    selected = []; energy = {}; seen = set(); total = 0; mod_drops = 0
    for target in targets:
        if not isinstance(target, dict) or set(target) != {'nodeId', 'count'}:
            raise ValueError('A target requires only nodeId and count')
        key = target['nodeId']; count = _integer(target['count'], 1, MAX_SIMS)
        if not isinstance(key, str) or key in seen:
            raise ValueError('Duplicate or invalid mission identity')
        seen.add(key); mission = missions.get(key)
        if not mission or key not in available or mission.get('campaign') not in _CAMPAIGNS:
            raise ValueError('Choose an already three-star ordinary mission')
        if not mission.get('grind') or any(mission.get(k) for k in ('cap', 'cooldown', 'conditionalCost')):
            raise ValueError('Mission does not support an independent uncapped SIM burst')
        costs = mission.get('cost', [])
        if len(costs) != 1:
            raise ValueError('Mission cost is not a single verified energy cost')
        cost = costs[0]; kind = ENERGY_IDS.get(cost.get('id'))
        amount = _integer(cost.get('minQuantity'), 1)
        if cost.get('type') != 8 or not kind or _integer(cost.get('maxQuantity'), 1) != amount:
            raise ValueError('Mission energy price is not fixed and verified')
        if inbox.mod_drop_node(key, kind):
            mod_drops += count
            room, reason = inbox.farm_capacity(initial, profile.get('serverTime', 0))
            if mod_drops > room:
                raise BurstBlocked(reason or 'Mod burst exceeds remaining storage target')
        total += count; energy[kind] = energy.get(kind, 0) + amount * count
        selected.append((key, count, available[key]))
    if total > MAX_SIMS or total > _wallet(profile).get(15, 0):
        raise BurstBlocked('The whole burst exceeds its SIM or owned-ticket limit')
    balances = _energies(profile)
    if any(amount > balances.get(kind, 0) for kind, amount in energy.items()):
        raise BurstBlocked('The whole burst exceeds confirmed owned energy; no refill is included')
    payload = b''.join(field(1, field(1, identifier) + field(2, count))
                       for _, count, identifier in selected) + field(2, 1)
    return SimBurst(account_id, tuple((k, n) for k, n, _ in selected), total,
                    tuple(sorted(energy.items())), payload, _stamp(initial, profile),
                    copy.deepcopy(profile), copy.deepcopy(initial))


def _inventory(initial):
    result = {}
    inventory = decode(first(initial, 5, b''))
    for tag in (5, 10):
        for raw in inventory.get(tag, []):
            item = decode(raw); key = (tag, text(item, 1))
            if not key[1] or key in result:
                raise ValueError('Ambiguous inventory identity')
            result[key] = _integer(first(item, 2))
    return result


def _resources_match(plan, response, actual, initial):
    """Check aggregate native receipts + final snapshot; no per-node attribution."""
    if not isinstance(response, dict) or not response.get(2) or has_unknown(response, {2, 3}):
        return False
    if str(actual.get('allyCode') or '') != plan.account_id:
        return False
    wallet = _wallet(plan.profile); energy = _energies(plan.profile)
    credits = {}; debits = {}; items = _inventory(plan.initial); bonuses = {}
    player = decode(first(response, 3, b''))
    if 19 in player and str(first(player, 19)) != plan.account_id:
        return False
    for raw in response[2]:
        delta = decode(raw)
        if has_unknown(delta, {1, 2, 4, 6}):
            return False
        for tag, totals in ((1, credits), (2, debits)):
            for raw_segment in delta.get(tag, []):
                part = decode(raw_segment)
                if has_unknown(part, {1, 4, 13, 15, 18} if tag == 1 else {1, 18}):
                    return False
                for raw_currency in part.get(1, []):
                    row = decode(raw_currency); kind = _integer(first(row, 1, 1), 1)
                    quantity = _integer(first(row, 2))
                    if first(row, 3):
                        return False
                    totals[kind] = totals.get(kind, 0) + quantity
                for source_tag, inventory_tag in ((4, 5), (13, 10)):
                    for raw_item in part.get(source_tag, []):
                        row = decode(raw_item); key = (inventory_tag, text(row, 1))
                        if not key[1] or first(row, 3):
                            return False
                        items[key] = items.get(key, 0) + _integer(first(row, 2))
                for raw_bonus in part.get(15, []):
                    row = decode(raw_bonus); kind = _integer(first(row, 1, 1), 1)
                    if kind not in energy:
                        return False
                    bonuses[kind] = bonuses.get(kind, 0) + _integer(first(row, 2), 0, 100000)
    if debits != {15: plan.requested_sims} or credits.get(2, 0):
        return False
    expected = dict(wallet)
    for kind in set(credits) | set(debits):
        expected[kind] = expected.get(kind, 0) + credits.get(kind, 0) - debits.get(kind, 0)
    if any(n < 0 for n in expected.values()) or any(expected.get(k, 0) != _wallet(actual).get(k, 0)
                                                          for k in set(expected) | set(_wallet(actual))):
        return False
    expected_energy = dict(energy)
    for kind, amount in plan.requested_energy:
        expected_energy[kind] -= amount
    for kind, amount in bonuses.items():
        expected_energy[kind] += amount
    observed = _energies(actual)
    elapsed = actual.get('serverTime', 0) - plan.profile.get('serverTime', 0)
    if not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed < 0:
        return False
    for kind, amount in expected_energy.items():
        rate = next((r.get('regenSeconds', 0) for r in plan.profile['energy'] if r['type'] == kind), 0)
        tolerance = int(elapsed / rate) + 1 if isinstance(rate, (int, float)) and math.isfinite(rate) and rate > 0 else 1
        if not 0 <= observed.get(kind, -1) - amount <= tolerance:
            return False
    if set(observed) != set(expected_energy):
        return False
    observed_items = _inventory(initial)
    return all(observed_items.get(key, 0) >= amount for key, amount in items.items())


class _State:
    def __init__(self):
        self.lock = threading.Lock()
        self.history = OrderedDict()
        self.needs_reconciliation = False
        self.baseline = None
        self.baseline_initial = None
        self.baseline_token = None
        self.account_id = None


class NativeSimBurstRunner:
    """One in-flight native request/account; aggregate result must be handled once.

    Use one stable caller intent ID even across retries/restarts. Persist intent
    dedup in the owning runner when enabling this sidecar across process reloads.
    A failed/partial group remains blocked until explicit snapshot acceptance.
    """
    def __init__(self, session, *, limit=1, checkpoint=None, snapshot=None):
        if type(limit) is not int or not 1 <= limit <= MAX_TARGETS:
            raise ValueError('Choose a burst limit from 1 to 3')
        self.session = session; self.limit = limit
        if checkpoint is None:
            from job_control import checkpoint
        self.checkpoint = checkpoint
        self.snapshot = snapshot or (lambda: account_snapshot(session))
        with _state_lock:
            state = getattr(session, '_smart_sim_burst_state', None)
            if state is None:
                state = session._smart_sim_burst_state = _State()
            self.state = state

    def prepare(self, profile, targets, *, missions=None):
        if self.state.needs_reconciliation or getattr(self.session, '_resource_receipt_batch', None):
            raise BurstBlocked('A fresh accepted confirmed baseline is required before another burst')
        plan = prepare(self.session._initial, profile, targets, limit=self.limit, missions=missions)
        if self.state.account_id is not None and self.state.account_id != plan.account_id:
            raise BurstBlocked('A Session cannot change accounts inside a burst run')
        from dataclasses import replace
        return replace(plan, request_token=getattr(self.session, '_request_token', None))

    def execute(self, plan, intent_id):
        from job_control import JobCancelled
        if not isinstance(plan, SimBurst) or not isinstance(intent_id, str) or not 1 <= len(intent_id) <= 128:
            raise ValueError('A prepared burst and stable intent identity are required')
        if len(plan.targets) > self.limit:
            raise BurstBlocked('This plan exceeds the configured target limit')
        if not self.state.lock.acquire(blocking=False):
            raise BurstBlocked('Another burst is in flight for this account')
        try:
            self.checkpoint()
            if intent_id in self.state.history:
                raise BurstBlocked('This intent has already been attempted; no replay was sent')
            if self.state.needs_reconciliation or getattr(self.session, '_resource_receipt_batch', None):
                raise BurstBlocked('A prior outcome requires explicit confirmed-state reconciliation')
            if (plan.source_stamp != _stamp(self.session._initial, plan.profile)
                    or plan.request_token != getattr(self.session, '_request_token', None)):
                raise BurstBlocked('Snapshot or Session ordering changed; replan without sending')
            self.state.history[intent_id] = 'attempted'
            while len(self.state.history) > HISTORY_LIMIT:
                self.state.history.popitem(last=False)
            self.state.needs_reconciliation = True; self.state.baseline = None
            self.state.baseline_initial = None; self.state.baseline_token = None
            self.state.account_id = plan.account_id
            response = None; failure = None
            try:
                response = self.session.rpc('BattleRpc', 'RedeemGrindTicketsMulti', plan.payload)
                self.checkpoint()
            except JobCancelled:
                raise
            except RpcError as error:
                failure = dict(kind='server-rejected', code=error.code)
            except Exception as error:
                failure = dict(kind='transport-or-response-unknown', errorType=type(error).__name__)
            self.checkpoint()
            try:
                profile = self.snapshot()
                if str(profile.get('allyCode') or '') != plan.account_id:
                    raise ValueError('Account identity changed')
                self.state.baseline = _stamp(self.session._initial, profile)
                self.state.baseline_initial = self.session._initial
                self.state.baseline_token = getattr(self.session, '_request_token', None)
            except JobCancelled:
                raise
            except Exception as error:
                self.state.history[intent_id] = 'unconfirmed'
                return dict(status='unconfirmed', requiresReconciliation=True, intentId=intent_id,
                            failure=failure or dict(kind='snapshot-unavailable', errorType=type(error).__name__))
            try:
                matched = failure is None and _resources_match(plan, response, profile, self.session._initial)
            except (ValueError, TypeError, KeyError, OverflowError):
                matched = False
            status = 'resource-confirmed' if matched else 'server-rejected' if failure and failure['kind'] == 'server-rejected' else 'unconfirmed'
            self.state.history[intent_id] = status
            if matched:
                self.state.needs_reconciliation = False
            result = dict(status=status, requiresReconciliation=not matched, intentId=intent_id,
                          profile=profile, requestedSims=plan.requested_sims,
                          targets=[dict(nodeId=k, count=n) for k, n in plan.targets],
                          rewardScope='whole-native-burst', questProgressConfirmed=False)
            if matched:
                result['response'] = response
            elif failure:
                result['failure'] = failure
            else:
                result['failure'] = dict(kind='partial-or-resource-mismatch')
            return result
        finally:
            self.state.lock.release()

    def read_reconciliation(self):
        """Explicit owner-requested read after cancellation/read failure; no replay."""
        if not self.state.lock.acquire(blocking=False):
            raise BurstBlocked('An outcome is still in flight')
        try:
            self.checkpoint()
            if self.state.account_id is None:
                raise BurstBlocked('There is no attempted burst to reconcile')
            profile = self.snapshot()
            if str(profile.get('allyCode') or '') != self.state.account_id:
                raise BurstBlocked('The reconciliation account does not match the attempted burst')
            self.state.baseline = _stamp(self.session._initial, profile)
            self.state.baseline_initial = self.session._initial
            self.state.baseline_token = getattr(self.session, '_request_token', None)
            return profile
        finally:
            self.state.lock.release()

    def accept_reconciled_baseline(self, profile):
        """Owner explicitly acknowledges checked objectives after an unknown group.

        This accepts only the exact successful read held by execute; it does not
        confirm the attempted missions and never removes attempted intent IDs.
        """
        if not self.state.lock.acquire(blocking=False):
            raise BurstBlocked('An outcome is still in flight')
        try:
            if (self.state.baseline is None or self.state.baseline_initial is not self.session._initial
                    or self.state.baseline_token != getattr(self.session, '_request_token', None)
                    or self.state.baseline != _stamp(self.session._initial, profile)):
                raise BurstBlocked('No matching authoritative reconciliation snapshot is held')
            self.state.needs_reconciliation = False
        finally:
            self.state.lock.release()
