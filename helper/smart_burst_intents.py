"""Private durable native-burst intents. No hooks, polling or runtime singleton.

The caller supplies an absolute PRIVATE SQLite path outside served roots. Only
allowlisted identities, goals, reservations and normalized receipts are stored;
no Session credentials, request tokens, native payloads or account envelopes.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import threading
import uuid


class IntentBlocked(RuntimeError):
    pass


class FreshSnapshotRequired(IntentBlocked):
    pass


def _identity(value, maximum=160):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.:+-]{1,' + str(maximum) + '}', value):
        raise ValueError('A bounded canonical identity is required')
    return value


def _account(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{9}', value):
        raise ValueError('A stable nine-digit account key is required')
    return value


def _number(value, minimum=0, maximum=2**53 - 1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('An integral confirmed quantity is required')
    return value


def _object(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError('Unsupported or missing intent fields')
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
        raise ValueError('A SHA-256 source digest is required')
    return value


def _json(value):
    encoded = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(encoded.encode('utf8')) > 65536:
        raise ValueError('Intent record exceeds its size limit')
    return encoded


def _goals(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 16:
        raise ValueError('Choose bounded explicit goals')
    result = []; seen = set()
    for value in values:
        row = _object(value, ('id', 'lifecycle', 'kind', 'before', 'target'))
        key = (_identity(row['id']), _identity(row['lifecycle']), row['kind'])
        if key in seen or row['kind'] not in ('quest-counter', 'daily-counter', 'inventory-minimum', 'mission-sims'):
            raise ValueError('Duplicate or unsupported goal identity')
        seen.add(key); before = _number(row['before']); target = _number(row['target'], 1)
        if before >= target:
            raise ValueError('Completed goals cannot authorize another burst')
        result.append(dict(id=key[0], lifecycle=key[1], kind=key[2], before=before, target=target))
    return result


def _targets(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 3:
        raise ValueError('Choose one to three native SIM targets')
    result = []; seen = set()
    for value in values:
        row = _object(value, ('nodeId', 'count')); key = _identity(row['nodeId'])
        if key in seen:
            raise ValueError('Duplicate mission target')
        seen.add(key); result.append(dict(nodeId=key, count=_number(row['count'], 1, 20)))
    if sum(r['count'] for r in result) > 20:
        raise ValueError('The burst exceeds twenty total SIMs')
    return result


def _reservation(value, tickets):
    row = _object(value, ('tickets', 'energy', 'crystals'))
    if _number(row['tickets'], 1, 20) != tickets or type(row['crystals']) is not int or row['crystals'] != 0:
        raise ValueError('The reservation must match the exact SIM targets without crystal spending')
    if not isinstance(row['energy'], list) or not 1 <= len(row['energy']) <= 4:
        raise ValueError('A bounded exact energy reservation is required')
    result = []; seen = set()
    for value in row['energy']:
        energy = _object(value, ('type', 'quantity')); kind = _number(energy['type'], 1, 100)
        if kind in seen:
            raise ValueError('Duplicate reserved energy pool')
        seen.add(kind); result.append(dict(type=kind, quantity=_number(energy['quantity'], 1)))
    return dict(tickets=tickets, energy=sorted(result, key=lambda x:x['type']), crystals=0)


def _reward_items(values):
    if not isinstance(values, list) or len(values) > 200:
        raise ValueError('Reward receipt exceeds its item limit')
    result = []
    for value in values:
        if not isinstance(value, dict) or set(value) - {'id', 'category', 'quantity', 'bonus', 'name', 'icon'} or not {'id', 'category', 'quantity'} <= set(value):
            raise ValueError('Only normalized reward item fields can be stored')
        row = dict(id=_identity(value['id']), quantity=_number(value['quantity']))
        for key in ('category', 'name'):
            if key in value:
                text = value[key]
                if not isinstance(text, str) or not 1 <= len(text) <= 200 or any(ord(c)<32 for c in text):
                    raise ValueError('Invalid normalized reward label')
                row[key] = text
        if 'bonus' in value:
            row['bonus'] = _number(value['bonus'])
        if 'icon' in value:
            row['icon'] = _identity(value['icon'])
        result.append(row)
    return result


@dataclass(frozen=True)
class SnapshotRef:
    account_id: str
    serial: int
    revision: str
    observed_at: float
    digest: str


@dataclass(frozen=True)
class IntentRef:
    account_id: str
    intent_id: str
    owner: str
    spec_digest: str


class IntentStore:
    """Fail-closed bounded ledger; unknown records never expire into replay.

    Limits are hard capacity limits, not TTLs. At capacity new intents stop.
    No automatic pruning or destructive reset API is provided. New store
    instances require a genuinely new source revision before dispatch.
    """
    def __init__(self, path, *, web_roots=(), max_accounts=32, per_account=4096,
                 snapshots_per_account=None):
        self.path = Path(path)
        if not self.path.is_absolute() or not self.path.parent.is_dir():
            raise ValueError('Supply an absolute database path in an existing private directory')
        for node in (self.path, *self.path.parents):
            if node.is_symlink() or getattr(node, 'is_junction', lambda:False)():
                raise ValueError('Private intent storage must not traverse links')
        resolved = self.path.resolve()
        for root in web_roots:
            root = Path(root).resolve()
            if resolved == root or root in resolved.parents:
                raise ValueError('Intent storage must remain outside served roots')
        self.max_accounts = _number(max_accounts, 1, 100)
        self.per_account = _number(per_account, 1, 50000)
        self.snapshots_per_account = _number(per_account * 4 if snapshots_per_account is None else snapshots_per_account, 1, 200000)
        self._observed = {}; self._local_lock = threading.RLock()
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            info = self.path.stat()
            if not stat.S_ISREG(info.st_mode) or os.name != 'nt' and info.st_mode & 0o077:
                raise ValueError('Intent database must be a private regular file')
        else:
            os.close(fd)
        with self._transaction() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise IntentBlocked('Unsupported intent ledger version')
            db.execute('CREATE TABLE IF NOT EXISTS accounts(account TEXT PRIMARY KEY, latest_serial INTEGER NOT NULL DEFAULT 0, active_intent TEXT, dispatched_serial INTEGER NOT NULL DEFAULT 0)')
            db.execute('CREATE TABLE IF NOT EXISTS snapshots(account TEXT NOT NULL, serial INTEGER NOT NULL, revision TEXT NOT NULL, observed REAL NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(account,serial), UNIQUE(account,revision))')
            db.execute('CREATE TABLE IF NOT EXISTS intents(account TEXT NOT NULL, intent TEXT NOT NULL, owner TEXT NOT NULL, spec_digest TEXT NOT NULL, source_serial INTEGER NOT NULL, state TEXT NOT NULL, spec TEXT NOT NULL, outcome TEXT, receipt TEXT, receipt_acked INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(account,intent))')
            db.execute('PRAGMA user_version=1')

    @contextmanager
    def _transaction(self):
        if not self.path.is_file() or self.path.is_symlink():
            raise IntentBlocked('Private intent ledger is missing or was replaced; no automatic recreation')
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def observe_snapshot(self, account, revision, observed_at, digest):
        account = _account(account); revision = _identity(revision); digest = _digest(digest)
        if type(observed_at) not in (int, float) or not math.isfinite(observed_at) or observed_at <= 0:
            raise ValueError('A confirmed observation timestamp is required')
        with self._local_lock, self._transaction() as db:
            row = db.execute('SELECT * FROM accounts WHERE account=?', (account,)).fetchone()
            if row is None:
                if db.execute('SELECT COUNT(*) FROM accounts').fetchone()[0] >= self.max_accounts:
                    raise IntentBlocked('Intent account capacity reached')
                db.execute('INSERT INTO accounts(account) VALUES(?)', (account,))
                latest = None; serial = 1
            else:
                serial = row['latest_serial'] + 1
                latest = db.execute('SELECT * FROM snapshots WHERE account=? AND serial=?', (account,row['latest_serial'])).fetchone()
            previous = db.execute('SELECT * FROM snapshots WHERE account=? AND revision=?', (account,revision)).fetchone()
            if previous is not None:
                known = self._observed.get(account)
                if (known is not None and latest is not None and previous['serial'] == latest['serial']
                        and known.serial == previous['serial'] and previous['digest'] == digest
                        and previous['observed'] == observed_at):
                    return known
                raise FreshSnapshotRequired('A reused/stale revision is not a fresh post-restart baseline')
            if latest is not None and observed_at < latest['observed']:
                raise FreshSnapshotRequired('Out-of-order account snapshot rejected')
            if db.execute('SELECT COUNT(*) FROM snapshots WHERE account=?', (account,)).fetchone()[0] >= self.snapshots_per_account:
                raise IntentBlocked('Snapshot identity capacity reached; no history was expired')
            db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?)', (account,serial,revision,observed_at,digest))
            db.execute('UPDATE accounts SET latest_serial=? WHERE account=?', (serial,account))
            ref = SnapshotRef(account,serial,revision,observed_at,digest)
            self._observed[account] = ref
            return ref

    def _snapshot(self, db, ref, *, after=None):
        if not isinstance(ref, SnapshotRef) or self._observed.get(ref.account_id) != ref:
            raise FreshSnapshotRequired('This process has not observed that fresh account snapshot')
        row = db.execute('SELECT latest_serial FROM accounts WHERE account=?', (ref.account_id,)).fetchone()
        stored = db.execute('SELECT * FROM snapshots WHERE account=? AND serial=?', (ref.account_id,ref.serial)).fetchone()
        if (row is None or row[0] != ref.serial or stored is None or stored['revision'] != ref.revision
                or stored['digest'] != ref.digest or stored['observed'] != ref.observed_at
                or after is not None and ref.serial <= after):
            raise FreshSnapshotRequired('Only the latest confirmed source revision can authorize this transition')

    def assert_clear(self, account):
        account = _account(account)
        with self._transaction() as db:
            row = db.execute('SELECT active_intent FROM accounts WHERE account=?', (account,)).fetchone()
            if row is not None and row[0] is not None:
                raise IntentBlocked('This account has a prepared or unconfirmed native burst; no more spending')

    def begin(self, snapshot, intent_id, *, owner, targets, goals, reservation):
        if not isinstance(snapshot, SnapshotRef):
            raise ValueError('An observed confirmed snapshot reference is required')
        intent_id = _identity(intent_id); owner = _identity(owner)
        targets = _targets(targets); goals = _goals(goals)
        reservation = _reservation(reservation, sum(r['count'] for r in targets))
        spec = _json(dict(account=snapshot.account_id, sourceRevision=snapshot.revision,
                          sourceDigest=snapshot.digest, owner=owner, targets=targets,
                          goals=goals, reservation=reservation))
        digest = hashlib.sha256(spec.encode()).hexdigest()
        with self._transaction() as db:
            self._snapshot(db, snapshot)
            row = db.execute('SELECT * FROM accounts WHERE account=?', (snapshot.account_id,)).fetchone()
            if db.execute('SELECT 1 FROM intents WHERE account=? AND intent=?', (snapshot.account_id,intent_id)).fetchone():
                raise IntentBlocked('This intent was already recorded; no replay is allowed')
            if row['active_intent'] is not None or snapshot.serial <= row['dispatched_serial']:
                raise IntentBlocked('The account reservation is held or its source revision was already dispatched')
            if db.execute('SELECT COUNT(*) FROM intents WHERE account=?', (snapshot.account_id,)).fetchone()[0] >= self.per_account:
                raise IntentBlocked('Intent identity capacity reached; no deduplication was expired')
            db.execute('INSERT INTO intents(account,intent,owner,spec_digest,source_serial,state,spec) VALUES(?,?,?,?,?,?,?)',
                       (snapshot.account_id,intent_id,owner,digest,snapshot.serial,'prepared',spec))
            db.execute('UPDATE accounts SET active_intent=? WHERE account=?', (intent_id,snapshot.account_id))
        return IntentRef(snapshot.account_id,intent_id,owner,digest)

    def _intent(self, db, handle):
        if not isinstance(handle, IntentRef):
            raise ValueError('An exact account intent reference is required')
        row = db.execute('SELECT * FROM intents WHERE account=? AND intent=?', (handle.account_id,handle.intent_id)).fetchone()
        if row is None or row['owner'] != handle.owner or row['spec_digest'] != handle.spec_digest:
            raise IntentBlocked('The intent/account/reservation owner did not match')
        return row

    def mark_dispatched(self, handle):
        with self._transaction() as db:
            row = self._intent(db, handle)
            account = db.execute('SELECT * FROM accounts WHERE account=?', (handle.account_id,)).fetchone()
            if (row['state'] != 'prepared' or account['active_intent'] != handle.intent_id
                    or account['latest_serial'] != row['source_serial']
                    or handle.account_id not in self._observed
                    or self._observed[handle.account_id].serial != row['source_serial']):
                raise IntentBlocked('The intent is no longer dispatchable')
            db.execute('UPDATE intents SET state=? WHERE account=? AND intent=?', ('dispatched',handle.account_id,handle.intent_id))
            db.execute('UPDATE accounts SET dispatched_serial=? WHERE account=?', (row['source_serial'],handle.account_id))

    def cancel_before_send(self, handle):
        with self._transaction() as db:
            row = self._intent(db, handle)
            if row['state'] != 'prepared':
                raise IntentBlocked('A dispatched action cannot be labelled cancelled-before-send')
            db.execute('UPDATE intents SET state=?,outcome=? WHERE account=? AND intent=?',
                       ('cancelled-before-send',_json(dict(kind='not-dispatched')),handle.account_id,handle.intent_id))
            db.execute('UPDATE accounts SET active_intent=NULL WHERE account=? AND active_intent=?', (handle.account_id,handle.intent_id))

    def recover_prepared(self, account, intent_id, fresh):
        account = _account(account); intent_id = _identity(intent_id)
        with self._transaction() as db:
            row = db.execute('SELECT * FROM intents WHERE account=? AND intent=?', (account,intent_id)).fetchone()
            if row is None or row['state'] != 'prepared' or fresh.account_id != account:
                raise IntentBlocked('Only an undispatched prepared intent can be recovered this way')
            self._snapshot(db, fresh, after=row['source_serial'])
            db.execute('UPDATE intents SET state=?,outcome=? WHERE account=? AND intent=?',
                       ('cancelled-before-send',_json(dict(kind='recovered-not-dispatched',revision=fresh.revision)),account,intent_id))
            db.execute('UPDATE accounts SET active_intent=NULL WHERE account=? AND active_intent=?', (account,intent_id))

    def mark_unknown(self, handle, classification):
        if classification not in {'transport-unknown','partial','snapshot-unavailable','cancel-after-dispatch',
                                   'server-rejected','confirmation-write-failed','resource-mismatch'}:
            raise ValueError('Use a redacted bounded outcome classification')
        with self._transaction() as db:
            row = self._intent(db, handle)
            if row['state'] not in ('dispatched','unknown'):
                raise IntentBlocked('Only a dispatched outcome can be marked unknown')
            db.execute('UPDATE intents SET state=?,outcome=? WHERE account=? AND intent=?',
                       ('unknown',_json(dict(kind=classification)),handle.account_id,handle.intent_id))

    @staticmethod
    def receipt_id(handle):
        return 'smart-burst:' + hashlib.sha256((handle.account_id + ':' + handle.intent_id).encode()).hexdigest()

    def confirm(self, handle, post_snapshot, *, resource_proof, rewards=()):
        proof = _object(resource_proof, ('matched','tickets','energy'))
        if proof['matched'] is not True:
            raise ValueError('An exact native receipt/resource check is required')
        rewards = _reward_items(list(rewards))
        with self._transaction() as db:
            row = self._intent(db, handle); spec = json.loads(row['spec'])
            self._snapshot(db, post_snapshot, after=row['source_serial'])
            if post_snapshot.account_id != handle.account_id:
                raise IntentBlocked('A different account cannot confirm this intent')
            reservation = spec['reservation']
            exact = _reservation(dict(tickets=proof['tickets'],energy=proof['energy'],crystals=0), reservation['tickets'])
            if exact != reservation:
                raise IntentBlocked('Confirmed resources did not match this account reservation')
            outcome = _json(dict(kind='native-receipt-and-snapshot',revision=post_snapshot.revision,
                                 resources=exact,questProgressConfirmed=False))
            receipt = _json(dict(eventId=self.receipt_id(handle),account=handle.account_id,
                                 revision=post_snapshot.revision,items=rewards))
            if row['state'] == 'confirmed' and row['outcome'] == outcome and row['receipt'] == receipt:
                return False
            if row['state'] != 'dispatched':
                raise IntentBlocked('A replay or unknown old dispatch cannot be confirmed by a new response')
            db.execute('UPDATE intents SET state=?,outcome=?,receipt=? WHERE account=? AND intent=?',
                       ('confirmed',outcome,receipt,handle.account_id,handle.intent_id))
            db.execute('UPDATE accounts SET active_intent=NULL WHERE account=? AND active_intent=?', (handle.account_id,handle.intent_id))
            return True

    def reconcile_goals(self, account, intent_id, fresh, evidence):
        account = _account(account); intent_id = _identity(intent_id)
        evidence = _object(evidence, ('kind','sourceRevision','goals'))
        if evidence['kind'] != 'authoritative-goal-snapshot' or evidence['sourceRevision'] != fresh.revision:
            raise ValueError('Goal evidence must identify the exact fresh authoritative snapshot')
        with self._transaction() as db:
            row = db.execute('SELECT * FROM intents WHERE account=? AND intent=?', (account,intent_id)).fetchone()
            if row is None or row['state'] not in ('dispatched','unknown') or fresh.account_id != account:
                raise IntentBlocked('No matching uncertain dispatch exists')
            self._snapshot(db, fresh, after=row['source_serial'])
            expected = json.loads(row['spec'])['goals']
            if not isinstance(evidence['goals'], list) or len(evidence['goals']) != len(expected):
                raise IntentBlocked('Every original goal requires authoritative lifecycle evidence')
            observed = {}
            for value in evidence['goals']:
                item = _object(value, ('id','lifecycle','kind','current'))
                key = (_identity(item['id']),_identity(item['lifecycle']),item['kind'])
                if key in observed:
                    raise IntentBlocked('Duplicate goal evidence')
                observed[key] = _number(item['current'])
            for goal in expected:
                key = (goal['id'],goal['lifecycle'],goal['kind'])
                if goal['kind'] == 'mission-sims' or observed.get(key, -1) < goal['target']:
                    raise IntentBlocked('Balance drift or an unverified mission count cannot resolve this dispatch')
            if set(observed) != {(g['id'],g['lifecycle'],g['kind']) for g in expected}:
                raise IntentBlocked('Goal identity or lifecycle changed')
            outcome = _json(dict(kind='goals-satisfied-original-application-unknown',revision=fresh.revision,
                                 goalEvidence=evidence['goals'],questProgressConfirmed=True))
            db.execute('UPDATE intents SET state=?,outcome=? WHERE account=? AND intent=?', ('reconciled',outcome,account,intent_id))
            db.execute('UPDATE accounts SET active_intent=NULL WHERE account=? AND active_intent=?', (account,intent_id))

    def inspect(self, account, intent_id):
        account = _account(account); intent_id = _identity(intent_id)
        with self._transaction() as db:
            row = db.execute('SELECT * FROM intents WHERE account=? AND intent=?', (account,intent_id)).fetchone()
            if row is None:
                return None
            return dict(account=account,intentId=intent_id,state=row['state'],
                        spec=json.loads(row['spec']),outcome=json.loads(row['outcome']) if row['outcome'] else None)

    def pending_receipts(self, account, limit=100):
        account = _account(account); limit = _number(limit, 1, 200)
        with self._transaction() as db:
            rows = db.execute('SELECT intent,receipt FROM intents WHERE account=? AND state=? AND receipt_acked=0 ORDER BY rowid LIMIT ?',
                              (account,'confirmed',limit)).fetchall()
            return [dict(intentId=row['intent'],**json.loads(row['receipt'])) for row in rows]

    def acknowledge_receipt(self, account, intent_id, receipt_id):
        account = _account(account); intent_id = _identity(intent_id); receipt_id = _identity(receipt_id)
        with self._transaction() as db:
            row = db.execute('SELECT state,receipt FROM intents WHERE account=? AND intent=?', (account,intent_id)).fetchone()
            if row is None or row['state'] != 'confirmed' or json.loads(row['receipt'])['eventId'] != receipt_id:
                raise IntentBlocked('Only the exact confirmed receipt can be acknowledged')
            db.execute('UPDATE intents SET receipt_acked=1 WHERE account=? AND intent=?', (account,intent_id))


class DurableBurstExecutor:
    """Commit dispatch uncertainty before delegating to the ordered native runner."""
    def __init__(self, store, session, *, owner, limit=1, checkpoint=None, snapshot=None):
        from smart_burst import NativeSimBurstRunner
        self.store = store; self.session = session; self.owner = _identity(owner)
        self.runner = NativeSimBurstRunner(session,limit=limit,checkpoint=checkpoint,snapshot=snapshot)

    def observe(self, profile):
        from smart_burst import _stamp
        return self.store.observe_snapshot(_account(str(profile.get('allyCode') or '')),
            profile.get('snapshotRevision'), profile.get('syncedAt',profile.get('serverTime')),
            _stamp(self.session._initial,profile).hex())

    def execute(self, profile, targets, goals, intent_id, *, missions=None):
        from job_control import JobCancelled
        from rewards import RewardTotals
        self.store.assert_clear(str(profile.get('allyCode') or ''))
        plan = self.runner.prepare(profile,targets,missions=missions)
        source = self.observe(profile)
        reservation = dict(tickets=plan.requested_sims,crystals=0,
                           energy=[dict(type=k,quantity=n) for k,n in plan.requested_energy])
        handle = self.store.begin(source,intent_id,owner=self.owner,targets=targets,goals=goals,reservation=reservation)
        try:
            self.runner.checkpoint()
        except BaseException:
            self.store.cancel_before_send(handle)
            raise
        self.store.mark_dispatched(handle)  # committed BEFORE any possible send
        try:
            result = self.runner.execute(plan,intent_id)
            if result['status'] != 'resource-confirmed':
                self.store.mark_unknown(handle,'server-rejected' if result['status']=='server-rejected' else 'partial')
                return dict(result,durableIntentState='unknown')
            post = self.observe(result['profile'])
            totals = RewardTotals(); totals.receive({1:result['response'].get(2,[])})
            summary = totals.snapshot()
            self.store.confirm(handle,post,resource_proof=dict(matched=True,tickets=plan.requested_sims,
                energy=reservation['energy']),rewards=summary['rewards'])
            receipt_id = self.store.receipt_id(handle)
            summary['rewards'] = totals.mark_logged(summary['rewards'],receipt_id)
            return dict(result,receiptId=receipt_id,rewardSummary=summary,durableIntentState='confirmed')
        except BaseException as error:
            # If persistence itself is unavailable, the already committed
            # dispatched row still pins the account after process restart.
            try:
                self.store.mark_unknown(handle,'cancel-after-dispatch' if isinstance(error,JobCancelled) else 'confirmation-write-failed')
            except (sqlite3.Error,OSError,IntentBlocked):
                pass
            raise


_runtime_lock = threading.Lock()
_runtime_stores = {}


def runtime_store(*, required=False):
    """Owner-invoked private path resolver; never called during module import."""
    from runtime_config import data_directory
    private = data_directory()
    path = private / 'smart-burst-intents.sqlite3'
    with _runtime_lock:
        key = str(path.resolve())
        if key in _runtime_stores and not path.is_file():
            raise IntentBlocked('The previously opened private intent ledger is missing')
        if not required and not path.exists():
            return None
        if key not in _runtime_stores:
            if len(_runtime_stores) >= 4:
                raise IntentBlocked('Private intent store routing capacity reached')
            private.mkdir(parents=True,exist_ok=True,mode=0o700)
            _runtime_stores[key] = IntentStore(path,web_roots=(Path(__file__).resolve().parents[1],))
        return _runtime_stores[key]


def guard_profile(profile, *, store=None):
    """The owner calls this before ANY Smart spending, even at burst limit 1."""
    store = store or runtime_store()
    if store is not None:
        store.assert_clear(_account(str(profile.get('allyCode') or '')))


def farm_independent_nodes(session, node_ids, budget, maximum, progress, *, limit=1,
                           store=None, still_needed=None, owner=None, missions=None):
    """Opt-in later Smart Legend stage, preserving existing per-node SIM ceilings.

    Only the caller's explicit nodes are eligible, independently needed nodes
    are rechecked after every authoritative post-burst snapshot, and a partial
    outcome NEVER falls back to individual submissions. Unpackable/capped
    routes retain existing sequential farming/refill behavior after clear guard.
    """
    import farming
    import job_control
    from protocol import confirmed_account_snapshot, finish_snapshot
    from rewards import RewardTotals
    from smart_burst import _bind_confirmed
    if (not isinstance(node_ids,list) or not 1 <= len(node_ids) <= 4
            or len(set(node_ids)) != len(node_ids)):
        raise ValueError('Choose up to four distinct caller-selected routes')
    node_ids = [_identity(k) for k in node_ids]
    budget = _number(budget,0,100000); maximum = _number(maximum,1,1000)
    if type(limit) is not int or not 1 <= limit <= 3:
        raise ValueError('Choose a native SIM burst limit from 1 to 3')
    store = store or runtime_store(required=True)
    owner = _identity(owner or ('smart-farm:' + uuid.uuid4().hex))
    profile = confirmed_account_snapshot(session); guard_profile(profile,store=store)
    runner = DurableBurstExecutor(store,session,owner=owner,limit=limit)
    remaining = dict.fromkeys(node_ids,maximum); totals = RewardTotals()
    results = []; spent = 0; sims = 0; error = None; groups = 0

    def needed():
        return set(node_ids) if still_needed is None else set(still_needed(session._initial,profile))

    def summary():
        return dict(results=list(results),spent=spent,crystalsSpent=spent,crystalLimit=budget,
                    sims=sims,nativeBursts=groups,error=error,running=False,**totals.snapshot())

    for _ in range(201):
        job_control.checkpoint(); guard_profile(profile,store=store)
        _bind_confirmed(session._initial,profile)
        if runner.runner.state.needs_reconciliation:
            raise IntentBlocked('An earlier native runner outcome is still unconfirmed; no single-node fallback')
        wanted = needed()
        rows = {r['id']:r for r in farming.nodes(session._initial,profile)}
        available = {e['type']:e['current'] for e in profile.get('energy',[])}
        tickets = min(20,farming.balance(profile,15)); targets = []
        # Shape/eligibility is checked with the exact native planner before
        # dividing the finite ticket/energy reservation among distinct routes.
        for key in node_ids:
            row = rows.get(key)
            if key not in wanted or not remaining[key] or not row or row['blocked'] or len(targets)>=limit:
                continue
            if available.get(row['energyType'],0)<row['cost']:
                continue
            try:
                runner.runner.prepare(profile,[dict(nodeId=key,count=1)],missions=missions)
            except (ValueError,RuntimeError):
                continue
            # Packing three full 20-SIM rows under a 20-TOTAL cap would just
            # split work into MORE post-read boundaries. Pack complete short
            # tails only; preserve the existing deferred path for bulk rows.
            natural = min(remaining[key],20,available[row['energyType']]//row['cost'])
            if natural>=20 or natural>tickets:
                continue
            count = natural
            targets.append(dict(nodeId=row['id'],count=count)); tickets-=count
            available[row['energyType']]-=count*row['cost']
        if len(targets)<2:
            break
        goals = [dict(id=t['nodeId'],kind='mission-sims',lifecycle=owner,before=0,target=t['count']) for t in targets]
        identity = 'sim:' + hashlib.sha256(_json(dict(owner=owner,source=profile.get('snapshotRevision'),targets=targets)).encode()).hexdigest()
        outcome = runner.execute(profile,targets,goals,identity,missions=missions)
        profile = outcome.get('profile',profile)
        if outcome['status']!='resource-confirmed':
            error='Native SIM burst could not be confirmed; stopped without retrying or individual fallback'
            results.append(dict(activity='Independent native SIM burst',status='unverified',reason=error,
                                intentId=identity,targets=targets))
            break
        groups+=1; sims+=sum(t['count'] for t in targets)
        for target in targets:
            remaining[target['nodeId']]-=target['count']
        previous = totals.receipts; totals.restore(outcome['rewardSummary']); totals.receipts+=previous
        # One batch-scoped normalized receipt; never attach the full group to
        # every mission, nor add the resulting inventory delta as another grant.
        import telemetry_history
        if telemetry_history.record_grants(profile['allyCode'],outcome['receiptId'],
                                           outcome['rewardSummary']['rewards'],revision=profile.get('snapshotRevision')):
            store.acknowledge_receipt(profile['allyCode'],identity,outcome['receiptId'])
        results.append(dict(activity='Independent native SIM burst',status='resources verified',
                            sims=outcome['requestedSims'],targets=targets,receiptId=outcome['receiptId'],
                            questProgressConfirmed=False,rewards=outcome['rewardSummary']['rewards']))
        value=summary(); value.update(current='Independent native SIM burst · authoritative account check complete',running=True)
        progress(value)
    else:
        error='Native SIM burst planning bound reached; stopped without further spending'

    if not error:
        # This is the original single-node path and its original budget, not a
        # retry of any burst. Only remaining authorized work reaches it.
        for key in node_ids:
            job_control.checkpoint(); guard_profile(profile,store=store)
            if not remaining[key] or key not in needed():
                continue
            before=farming.balance(profile,2)
            profile,value=farming.run(session,dict(nodeId=key,crystalLimit=max(0,budget-spent),maxSims=remaining[key]),progress,enrich_result=False)
            spent+=max(max(0,before-farming.balance(profile,2)),value.get('spent',0))
            sims+=value.get('sims',0); results.extend(value.get('results',[]))
            previous=totals.receipts; totals.restore(value); totals.receipts+=previous
            if value.get('error') or spent>budget:
                error=value.get('error') or 'Crystal spending exceeded the original allowance; stopped'
                break
    return finish_snapshot(session,profile),summary()
