"""Retain native Coliseum combat inputs from one free entry and retreat."""
import base64
import hashlib
import json
import os
import uuid

import coliseum_journal
import coliseum_roster
import job_control
from battles import retreat_payload
from protocol import account_snapshot, decode, field, first, text, RpcError
from operation_log import emit


def capture_settings(session,profile,progress):
    """Read current native combat settings without entering a battle."""
    import coliseum_settings
    from dataclasses import asdict
    metadata=coliseum_settings._read_metadata(session)
    initial=session._initial
    constants=coliseum_settings.resolve(metadata,initial)
    source_damage=coliseum_settings.resolve_source_damage_settings(metadata,initial)
    combat=coliseum_settings.resolve_combat_settings(metadata,initial)
    finish=coliseum_settings.resolve_finish_settings(metadata,initial)
    return profile,dict(results=[dict(activity='Coliseum combat configuration',status='verified',
        selectedSettingsSchema=metadata['schema'],metadataVersion=metadata['metadataVersion'],playerTargeting=constants.player_auto_targeting_tactic_type,
        playerWeightSet=constants.player_auto_targeting_weight_set_id,reduceRandomness=constants.reduce_coliseum_random,
        segmentedContentVersion=metadata.get('segmentedContentVersion'),sourceDamage=asdict(source_damage),
        combatSettings=combat.values,finishSettings=finish.values)],
        running=False,error=None,crystalsSpent=0,battles=0)


def capture_catalogue(session,profile,progress):
    """Read native public unit definitions without entering a battle."""
    import journey_combat
    from protocol import ALLOWED_METHODS
    version=journey_combat.catalogue()['version']
    ALLOWED_METHODS.add(('GameRpc','GetGameData'))
    emit('Coliseum: reading native unit and skill definitions for the combat constructor')
    response=session.rpc('GameRpc','GetGameData',field(2,'StandaloneWindows64')+field(5,137438953472))
    raw_units=response.get(1,[]);raw_skills=response.get(14,[])
    if not raw_units:raise RuntimeError('Native unit catalogue was not returned')
    loaned=[raw for raw in raw_units if first(decode(raw),90)]
    from runtime_config import data_directory
    folder=data_directory()/'coliseum-combat-inputs';folder.mkdir(parents=True,exist_ok=True)
    encode=lambda value:base64.b64encode(value).decode('ascii')
    record=dict(schema=1,kind='coliseum-unit-catalogue',requestedVersion=None,helperCatalogueVersion=version,
                units=[encode(raw) for raw in raw_units],skills=[encode(raw) for raw in raw_skills])
    payload=json.dumps(record,separators=(',',':')).encode('utf8');digest=hashlib.sha256(payload).hexdigest()
    path=folder/('catalogue-'+digest+'.json');temporary=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        with temporary.open('xb') as stream:
            stream.write(payload);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:temporary.unlink(missing_ok=True)
    return profile,dict(results=[dict(activity='Coliseum native unit definitions',status='captured',captureFile=str(path),
                                     unitDefinitions=len(raw_units),loanedDefinitions=len(loaned),skillDefinitions=len(raw_skills))],
                        running=False,error=None,crystalsSpent=0,battles=0)


def save_inputs(initial, profile, plan, battle_data):
    """Retain combat records without login data or account identifiers."""
    identities = {text(decode(raw), 1) for raw in decode(plan['squad']).get(1, [])}
    inventory = decode(first(initial, 5, b''))
    owned = [raw for raw in inventory.get(1, []) if text(decode(raw), 1) in identities]
    if not battle_data or not decode(battle_data).get(4):
        raise ValueError('Native Coliseum encounters were absent')
    encoded = lambda raw: base64.b64encode(raw).decode('ascii')
    record = dict(schema=1, kind='coliseum-combat-inputs', mission=plan['mission'],
                  serverTime=profile['serverTime'], playerLevel=profile['level'],
                  initial={'5': [encoded(b''.join(field(1, raw) for raw in owned))],
                           '84': [encoded(raw) for raw in initial.get(84, [])]},
                  squad=encoded(plan['squad']), battleData=encoded(battle_data))
    from runtime_config import data_directory
    folder = data_directory() / 'coliseum-combat-inputs'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (hashlib.sha256(battle_data).hexdigest() + '.json')
    temporary = path.with_suffix('.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf8') as stream:
            json.dump(record, stream, separators=(',', ':'))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def capture(session, profile, progress):
    plan = coliseum_roster.plan(session._initial, profile['serverTime'])
    if plan is None:
        return profile, dict(results=[dict(activity='Coliseum combat inputs', status='blocked',
                                          reason='No verified free Coliseum entry and squad')], error=None)
    context = dict(player=text(session._initial, 1), eraId=plan['eraId'], boss=plan['status']['boss'],
                   tier=plan['status']['tier'], dayIndex=plan['dayIndex'], closesAt=plan['closesAt'],
                   runId=(job_control.current() or {}).get('id', ''),
                   fingerprint=hashlib.sha256(plan['request'] + b'coliseum-combat-inputs-v1').hexdigest())
    journal = coliseum_journal.for_session(session)
    token = journal.begin(context, plan['request'])
    row = dict(activity='Coliseum combat inputs', status='entering', boss=plan['status']['boss'],
               tier=plan['status']['tier'], usedBefore=plan['status']['used'])
    report = dict(results=[row], running=False, error=None, crystalsSpent=0, battles=0)
    started = False
    try:
        job_control.checkpoint()
        emit('Coliseum: capturing original combat inputs from one free entry')
        progress(dict(report, current='Coliseum combat input capture', running=True))
        response = session.rpc('BattleRpc', 'BattleStart', plan['request'])
        started = True
        data = first(response, 1, b'')
        archive_error = None
        try:
            path = save_inputs(session._initial, profile, plan, data)
            row['captureFile'] = str(path)
        except Exception:
            archive_error = 'Native combat inputs could not be saved'
        journal.update(token, 'finishing', receiptHash=hashlib.sha256(data).hexdigest())
        session.rpc('BattleRpc', 'BattleFinish', retreat_payload(data, 11))
        journal.update(token, 'submitted')
        row['status'] = 'retreated; awaiting final account update'
        report.update(battles=1, captureSaved=archive_error is None, error=archive_error)
        session._coliseum_capture_pending = dict(context=context, row=row, journal=journal, token=token)
        profile = account_snapshot(session)
    except job_control.JobCancelled:
        try:journal.update(token, 'uncertain')
        except ValueError:pass
        raise
    except RpcError as failure:
        journal.update(token, 'uncertain' if started else 'rejected', responseCode=failure.code)
        row.update(status='unverified' if started else 'blocked', reason=f'Native entry returned code {failure.code}')
        report['error'] = row['reason']
    except Exception:
        journal.update(token, 'uncertain')
        row.update(status='unverified', reason='Combat input entry or retreat could not be confirmed')
        report['error'] = row['reason']
    return profile, report


def reconcile(session, profile):
    pending = getattr(session, '_coliseum_capture_pending', None)
    if pending is None:
        return
    current = coliseum_roster.status(session._initial, profile['serverTime'])
    context, row = pending['context'], pending['row']
    same = text(session._initial, 1) == context['player'] and all(
        current.get(key) == context[key] for key in ('eraId', 'boss', 'dayIndex', 'closesAt'))
    verified = same and type(current.get('used')) is int and current['used'] > row['usedBefore']
    pending['journal'].update(pending['token'], 'verified' if verified else 'uncertain')
    row.update(status='inputs captured and retreat verified' if verified else 'unverified',
               retreatConfirmed=bool(verified), usedAfter=current.get('used'))
    session._coliseum_capture_pending = None
    if not verified:
        raise RuntimeError('Coliseum retreat did not match the final attempt counter; no repeat sent')
