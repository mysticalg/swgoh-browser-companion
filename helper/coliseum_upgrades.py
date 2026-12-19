"""Plan and verify owned Era levels for the selected Coliseum squad.

The caller checks the active boss, available attempts and Apply upgrades.
Each assessment sends at most one full-chain request per selected unit. Smart's account
adapter projects its receipt, so this stage needs no intermediate download.
No ordinary roster upgrades, loaned unit changes or purchases are requested.
"""
import job_control
import questera
from operation_log import emit
from protocol import RpcError, account_snapshot, decode, field, first, text


def resource_fingerprint(initial):
    """Relevant held quantities/bonuses only; no account read or quote.

    Normalize absent/zero rows and sort materials so unrelated rewards or
    inventory ordering cannot trigger another full-chain assessment.
    """
    if len(initial.get(5, [])) != 1:
        raise ValueError('Ambiguous Era upgrade inventory')
    inventory = decode(initial[5][0])
    currency, materials = None, {}
    for tag in (9, 5):
        for raw in inventory.get(tag, []):
            row = decode(raw)
            identity = first(row, 1, 1) if tag == 9 else text(row, 1)
            if not (identity == 50 if tag == 9 else identity.startswith('era_upgrade_')):
                continue
            if (len(row.get(1, [])) != 1 or any(len(row.get(key, [])) > 1 for key in (2, 3))
                    or any(type(first(row, key)) is not int or not 0 <= first(row, key) < 2**63
                           for key in (2, 3))):
                raise ValueError('Ambiguous Era upgrade resources')
            amounts = first(row, 2), first(row, 3)
            if tag == 9:
                if currency is not None:
                    raise ValueError('Duplicate Era upgrade currency')
                currency = amounts
            else:
                if identity in materials:
                    raise ValueError('Duplicate Era upgrade material')
                materials[identity] = amounts
    return currency or (0, 0), tuple(sorted((key, *amounts) for key, amounts in materials.items() if any(amounts)))


def _counts(pairs):
    values = {}
    for key, amount in pairs:
        if not key or key in values or type(amount) is not int or not 0 <= amount < 2**63:
            raise ValueError('Ambiguous Era upgrade inventory')
        values[key] = amount
    return values


def _state(initial, profile, bases):
    era, levels = questera.levels(initial)
    status = decode(first(initial, 84, b''))
    if (len(initial.get(84, [])) != 1 or len(status.get(1, [])) != 1
            or len(levels) != len(status.get(3, [])) or len(initial.get(5, [])) != 1):
        raise ValueError('Ambiguous Era status')
    for row in map(decode, status.get(3, [])):
        if (not text(row, 1) or len(row[1]) != 1 or len(row.get(2, [])) > 1
                or type(first(row, 2)) is not int):
            raise ValueError('Ambiguous Era level')
    player = decode(first(initial, 2, b''))
    if 19 in player and str(first(player, 19)) != str(profile.get('allyCode')):
        raise ValueError('Account identity does not match')
    inventory = decode(first(initial, 5, b''))
    owned = {}
    for raw in inventory.get(1, []):
        unit = decode(raw)
        definition = text(unit, 2)
        base = definition.split(':')[0]
        if base not in bases:
            continue
        if (base in owned or not text(unit, 1) or not 1 <= first(unit, 8) <= 7
                or definition.endswith(':LOANED') or text(unit, 1).endswith(':LOANED')
                or any(identity[0] == text(unit, 1) for identity in owned.values())):
            raise ValueError('Ambiguous Era unit')
        owned[base] = (text(unit, 1), definition, first(unit, 8))
    items = [decode(raw) for raw in inventory.get(5, [])]
    materials = _counts((text(row, 1), first(row, 2)) for row in items)
    currencies = _counts((c['type'], c['quantity']) for c in profile['currencies'])
    # A stale profile must never authorize a write against another wallet.
    # The Smart adapter projects both quantity and bonus amounts from receipts.
    wallet = [decode(raw) for raw in inventory.get(9, [])]
    if (wallet or 1 in initial) and _counts((first(c, 1, 1), first(c, 2)) for c in wallet) != currencies:
        raise ValueError('Held native currency and profile balances disagree')
    bonuses = ({first(c, 1, 1): first(c, 3) for c in wallet if first(c, 3)},
               {text(row, 1): first(row, 3) for row in items if first(row, 3)})
    identity = (first(initial, 1, b''), profile.get('allyCode'), era, owned, bonuses)
    return identity, levels, currencies, materials


def _plan(initial, profile, bases, state):
    """Allocate one shared wallet, then collapse each unit's steps into one write."""
    (_, _, era, owned, _), levels, currencies, materials = state
    choices = [base for base in bases if base in owned and base in questera.DATA['eras'][era]['eraUnitId']]
    if not choices:
        return []
    # Quoting every candidate against thousands of unrelated inventory records
    # is expensive. Recheck the final quote against the full account before use.
    inventory = decode(first(initial, 5))
    relevant = b''.join(field(1, raw) for raw in inventory.get(1, [])
                        if text(decode(raw), 2).split(':')[0] in choices)
    relevant += b''.join(field(5, raw) for raw in inventory.get(5, [])
                         if text(decode(raw), 1).startswith('era_upgrade_'))
    source = {5: [relevant], 84: initial[84]}
    wallet, stock = dict(currencies), dict(materials)
    planned = {}

    def reserve(base, target):
        quote = questera.quote(source, profile, dict(base=base, level=target))
        if not quote:
            return False
        previous = planned.get(base, {})
        changes = [(pool, k, qty - previous.get(key, {}).get(k, 0))
                   for key, pool in (('costs', wallet), ('materials', stock))
                   for k, qty in quote[key].items()]
        if any(amount < 0 or amount > pool.get(k, 0) for pool, k, amount in changes):
            return False
        for pool, key, amount in changes:
            pool[key] -= amount
        planned[base] = quote
        return True

    def current(base):
        return planned[base]['level'] if base in planned else levels.get(base, 0)

    # Prioritize affordable named objectives on this squad only. Generic
    # objectives need no extra write. Ties retain the caller's preferred order.
    for lesson in questera.plans(initial, profile):
        base, target = lesson['base'], lesson['level']
        if base in choices and target is not None and target > current(base):
            reserve(base, target)
    while choices:
        job_control.checkpoint()
        base = min(choices, key=current)
        if not reserve(base, current(base) + 1):
            choices.remove(base)
    return list(planned.values())


def _matches(before, after, costs):
    return all(before.get(k, 0) - after.get(k, 0) == costs.get(k, 0)
               for k in before.keys() | after.keys() | costs.keys())


def run(session, profile, bases, progress):
    """Use only selected owned Era units and held materials, never buy inputs."""
    results, spent = [], {}
    report = dict(results=results, error=None, upgraded=0, spent=spent, crystalsSpent=0, running=False)
    try:
        era, _ = questera.levels(session._initial)
        allowed = questera.DATA['eras'].get(era, {}).get('eraUnitId', [])
        selected = list(dict.fromkeys(base for base in bases if base in allowed))[:5]
        if not selected:
            return profile, report
        state = _state(session._initial, profile, selected)
        plan = _plan(session._initial, profile, selected, state)
    except (ValueError, KeyError, TypeError, IndexError):
        report['error'] = 'Coliseum roster or Era resources could not be verified. No upgrade sent.'
        return profile, report
    for row in plan:
        job_control.checkpoint()
        base, target = row['base'], row['level']
        label = f"Coliseum · {row['name']} · Era level {row['beforeLevel']} → {target}"
        result = dict(activity=label, base=base, beforeLevel=row['beforeLevel'], level=target)
        if questera.quote(session._initial, profile, dict(base=base, level=target)) != row:
            results.append(dict(result, status='blocked', reason='Era eligibility or recipe changed'))
            break
        emit(f"{label} · {row['costs'].get(50, 0)} Era upgrade currency")
        try:
            session.rpc('SagaRpc', 'LevelUpEraUnit', field(1, base) + field(2, target))
        except RpcError as failure:
            reason = f'Coliseum Era upgrade declined (server code {failure.code}). No retry.'
            results.append(dict(result, status='server-declined', reason=reason))
            report['error'] = reason
            break
        except job_control.JobCancelled:
            raise
        except Exception:
            reason = 'Coliseum Era upgrade reply could not be confirmed. No retry.'
            results.append(dict(result, status='unverified', reason=reason))
            report['error'] = reason
            break
        try:
            updated = account_snapshot(session)
            after = _state(session._initial, updated, selected)
            if (after[0] != state[0] or after[1] != {**state[1], base: target}
                    or not _matches(state[2], after[2], row['costs'])
                    or not _matches(state[3], after[3], row['materials'])):
                raise ValueError('Era upgrade receipt mismatch')
        except Exception:
            reason = 'Coliseum Era upgrade identity, level or resource costs could not be confirmed. No retry.'
            results.append(dict(result, status='unverified', reason=reason))
            report['error'] = reason
            break
        profile, state = updated, after
        expected = dict(getattr(session, '_coliseum_expected_levels', {}))
        expected[base] = target
        session._coliseum_expected_levels = expected
        for kind, quantity in row['costs'].items():
            spent[kind] = spent.get(kind, 0) + quantity
        report['upgraded'] += 1
        results.append(dict(result, status='verified', costs=row['costs'], materials=row['materials']))
        emit(f'{label} · level and costs verified', 'success')
        progress(dict(report, current=label, running=True, results=list(results), spent=dict(spent)))
    return profile, report
