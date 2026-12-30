"""One free GW entry/explicit retreat; never a win or assumed daily credit.

Pinned Windows0.41.1 GameAssembly SHA256
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.
WarCampaignTranslator116B26B copies server War.sim_available6 unchanged.
GetCurrentWarNode11696C3 selects the first internal UNLOCKED2 (proto3).
WarPreBattle1168B94/1168B98 puts WarNodeIdentifier.ToString in instance ID;
ToString116C9E0 formats literal30611 '{0}:{1}'. Proto WarNode.id already is
that compiled key. Squad WAR6 translates to SQUADWAR8; battle WAR2 to wire3.
HandleBattleQuit19ACC30 uses the PvE early-quit121 for War.IsPvP=false;
War.OnBattleFinishRequest19A3D00 calls FinishBattle(submitResults=true).

This deliberately uses the existing minimal original-BattleData retreat
envelope. It never claims a complete native combat result or invents HP/state/
score. A present WarStatus must match; native omission retains held pools and
requires an independent unchanged-roster check at the final account snapshot.
An accepted retreat is separate from actual server ChallengeProgress. Missing
or changed state stops; no retry or inferred challenge increment is allowed.
"""
import base64
import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path

from protocol import decode,field,first,text
from battles import retreat_payload
import job_control
import war


class UnsupportedWarDaily(ValueError):pass


def _require(value,reason):
    if not value:raise UnsupportedWarDaily(reason)


def _war(initial,identity):
    rows=[decode(raw) for raw in initial.get(35,[]) if text(decode(raw),1)==identity]
    _require(len(rows)==1,'The exact current Galactic War state is required')
    return rows[0]


def _pool_state(raw):
    """Retained HP/protection/turn/cooldowns, without rewriting server bytes."""
    row=decode(raw);identity=text(row,1)
    _require(identity,'A native WarRoster unit ID is missing')
    result={}
    for tag in (8,11,12,13,16):
        values=row.get(tag,[])
        _require(len(values)<=1 and all(type(value) is int and value>=0 for value in values),
                 'Invalid native WarRoster pool or flee flag')
        result[tag]=first(row,tag,0)
    for tag in (5,9,10):
        values=row.get(tag,[])
        _require(len(values)<=1,'Repeated native WarRoster percentages')
        value=Decimal(values[0].decode('ascii')) if values else None
        _require(value is None or value.is_finite(),'Invalid native WarRoster percentage')
        result[tag]=value
    abilities={}
    for value in row.get(6,[]):
        ability=decode(value);key=text(ability,1)
        _require(key and key not in abilities,'Ambiguous native WarRoster ability state')
        abilities[key]=first(ability,2)
    result[6]=abilities
    return identity,result


def _roster(row):
    result={}
    for raw in row.get(3,[]):
        identity,state=_pool_state(raw)
        _require(identity not in result,'Repeated native WarRoster unit ID')
        result[identity]=state
    return result

def retained_roster(initial):
    """Public retained combat pools from already-held state; no account read."""
    result=[]
    for raw in initial.get(35,[]):
        row=decode(raw)
        states=_roster(row)
        result.append(dict(warId=text(row,1),units={identity:{str(tag):
            str(value) if isinstance(value,Decimal) else value for tag,value in state.items()}
            for identity,state in states.items()}))
    return result

def _fresh(state):
    # Native Factory.Get F9B880 parses health/shield percentages directly;
    # the server's fresh BattleUnitState uses 100.0, not a fraction of 1.
    return (not state[12] and state[5] in (None,100)
        and (state[11]>0 and state[8]==state[11] or state[11]==0 and state[8]==0 and state[5]==100)
        and state[16]==state[13] and state[9] in (None,100)
        and state[10] in (None,0) and all(value==0 for value in state[6].values()))

def reconcile(session):
    """Snapshot2 must independently preserve each omitted native roster."""
    expected=getattr(session,'_galactic_war_final_rosters',{})
    for identity,check in expected.items():
        pools=check['pools'];selected=check['selected']
        try:current=_roster(_war(session._initial,identity))
        except (ValueError,TypeError,KeyError,ArithmeticError):current=None
        if (current is None or any(current.get(key)!=state for key,state in pools.items())
                or any(key not in selected or not _fresh(state) for key,state in current.items() if key not in pools)):
            raise RuntimeError('Galactic War retained roster did not match the final account update')
    session._galactic_war_final_rosters={}


def _daily(profile,identity=None):
    rows=[row for row in profile.get('dailies',[]) if
          row.get('id')==identity or identity is None and 'complete_galactic_war' in row.get('id','')]
    _require(len(rows)==1,'The actual Galactic War daily progress is required')
    return rows[0]


def living_roster(initial,pools):
    """Use identical eligibility for a daily and a read-only practice lineup."""
    inventory=decode(first(initial,5,b''));eligible=[]
    for raw in inventory.get(1,[]):
        unit=decode(raw);saved=pools.get(text(unit,1))
        if saved is not None:
            if saved[11]>0 and saved[8]<=0 or saved[5] is not None and saved[5]<=0:continue
            if saved[8]<=0 and saved[5] is None:continue
            if saved[12]:continue
        eligible.append(raw)
    selected=dict(initial);selected[5]=[b''.join(field(1,raw) for raw in eligible)]
    return selected


def plan(initial,profile,*,require_daily=True):
    """A legal owned-character squad and the actual first unlocked node only."""
    from events import event_squad,legacy_entry
    daily=_daily(profile) if require_daily else {}
    _require(not require_daily or not daily.get('claimed') and daily.get('target',0)>daily.get('current',0),
             'The Galactic War daily is already complete')
    quotes=[row for row in war.war_quotes(initial,profile['serverTime']) if row['known'] and not row['invalid']]
    _require(len(quotes)==1,'Exactly one available Galactic War is required')
    quote=quotes[0]
    _require(not quote['simAvailable'] and not quote['complete'],'Use the existing eligible simulation/reset route')
    _require(not quote['claimableChests'],'Claim the available free Galactic War chests first')
    current=_war(initial,quote['id']);definition=war.WARS[quote['id']]
    brackets=[row for row in definition['brackets'] if row['min']<=first(current,5)
              and (not row['max'] or first(current,5)<=row['max'])]
    _require(len(brackets)==1,'The actual Galactic War bracket is unavailable')
    nodes=[decode(raw) for raw in current.get(2,[])]
    identifiers=[text(row,1) for row in nodes]
    _require(all(identifiers) and len(identifiers)==len(set(identifiers)),'Ambiguous Galactic War nodes')
    node=next((row for row in nodes if first(row,3,1)==3),None)
    _require(node is not None,'No native unlocked Galactic War node is available')
    identity=text(node,1)
    _require(brackets[0]['nodes'].get(identity)==1,'The first unlocked Galactic War node is not an opponent')
    _require(identity.startswith(quote['id']+':') and identity[len(quote['id'])+1:],
             'Native Galactic War compiled node ID does not match its war')
    pools=_roster(current)
    selected=living_roster(initial,pools)
    squad=event_squad(selected,legacy_entry(initial,dict(combat=1,requirements=[])),8)
    _require(bool(squad),'No living owned character squad is available for Galactic War')
    request=field(4,squad)+field(6,identity)+field(7,3)
    return dict(warId=quote['id'],nodeId=identity,squad=squad,request=request,
                dailyId=daily.get('id'),dailyCurrent=daily.get('current'),dailyTarget=daily.get('target'),
                roster=pools,warRoster=tuple(current.get(3,[])),
                selected=tuple(text(decode(raw),1) for raw in decode(squad).get(1,[])))


def _archive(initial,planned,data):
    """Private original inputs only: no auth, full snapshot or opponent profile."""
    selected={text(decode(raw),1) for raw in decode(planned['squad']).get(1,[])}
    inventory=decode(first(initial,5,b''))
    units=[raw for raw in inventory.get(1,[]) if text(decode(raw),1) in selected]
    encode=lambda raw:base64.b64encode(raw).decode('ascii')
    record=dict(schema=1,kind='galactic-war-entry-retreat',warId=planned['warId'],nodeId=planned['nodeId'],
        battleType=3,nativeBattleType=2,squad=encode(planned['squad']),battleData=encode(data),
        warRoster=[encode(raw) for raw in planned['warRoster']],
        ownedUnits=[encode(raw) for raw in units]) # Equipped StatMods are nested in each actual Unit21.
    digest=hashlib.sha256(data+planned['request']).hexdigest()
    directory=Path(os.environ['LOCALAPPDATA'])/'SWGoHBrowserCompanion'/'galactic-war-inputs'
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/(digest+'.json');path.write_text(json.dumps(record,separators=(',',':')),encoding='utf8')
    return str(path)


def attempt(session,profile=None):
    """One attempt per job/node; ambiguous entry/finish remains quarantined."""
    profile=profile or session.account();planned=plan(session._initial,profile)
    token=job_control.current() or job_control.public();scope=token.get('id') or 'session'
    attempts=getattr(session,'_galactic_war_daily_attempts',None)
    if attempts is None:attempts={};session._galactic_war_daily_attempts=attempts
    key=(scope,planned['warId'],planned['nodeId'])
    if getattr(session,'_galactic_war_pending',None):
        raise RuntimeError('A Galactic War entry still needs reconciliation; stopped before further mutations')
    _require(key not in attempts,'This Galactic War node was already attempted in this job')
    row=dict(activity='Galactic War daily',warId=planned['warId'],nodeId=planned['nodeId'],
             status='entering',dailyBefore=planned['dailyCurrent'],entryAccepted=False,retreatAccepted=False,
             dailyConfirmed=False,warRosterConfirmed=False,crystalsSpent=0)
    attempts[key]=row;session._galactic_war_pending=key
    try:
        job_control.checkpoint()
        response=session.rpc('BattleRpc','BattleStart',planned['request'])
        row['entryAccepted']=True
        data=first(response,1,b'')
        _require(type(data) is bytes and bool(data),'Galactic War entry returned no original battle data')
        archive_error=None
        try:row['inputArchive']=_archive(session._initial,planned,data)
        except (OSError,ValueError,TypeError,KeyError) as error:archive_error=type(error).__name__
        response=session.rpc('BattleRpc','BattleFinish',retreat_payload(data,3))
        row['retreatAccepted']=True
        # Finish success is not proof of quest credit or unchanged health.
        statuses=[decode(raw) for raw in response.get(17,[]) if text(decode(raw),1)==planned['warId']]
        # Native BattleService callback F94E28 skips the entire WarStatus
        # update block when response.WarStatus is null (jump F951CC).
        # Omission retains the held roster; it does not erase or replace it.
        omitted=not response.get(17)
        _require(omitted or len(statuses)==1,'Accepted Galactic War retreat has no matching native WarStatus; final reconciliation is required')
        updated={} if omitted else _roster({3:statuses[0].get(2,[])})
        for identity,state in updated.items():
            if identity in planned['roster']:
                _require(state==planned['roster'][identity],
                         'Galactic War retreat returned changed retained health, protection, turn meter or cooldowns')
            else:
                _require(identity in planned['selected'] and _fresh(state),
                    'New Galactic War roster state has no unchanged fresh-health proof')
        current=_roster(_war(session._initial,planned['warId']))
        _require(all(current.get(identity)==state for identity,state in planned['roster'].items()),
                 'Galactic War retreat changed retained health, protection, turn meter or cooldowns')
        if omitted:
            _require(current==planned['roster'],'Omitted Galactic War status changed the held roster')
            checks=getattr(session,'_galactic_war_final_rosters',{})
            checks[planned['warId']]=dict(pools=planned['roster'],selected=set(planned['selected']));session._galactic_war_final_rosters=checks
            row['rosterConfirmation']='Native omitted unchanged status; final snapshot reconciliation required'
        row['warRosterConfirmed']=True;session._galactic_war_pending=None
        profile=session.account();after=_daily(profile,planned['dailyId'])
        _require(after.get('target')==planned['dailyTarget'],'Galactic War daily target changed')
        row['dailyAfter']=after.get('current')
        row['dailyConfirmed']=bool(after.get('claimed') or after.get('current',0)>=after['target'])
        row['status']='completed' if row['dailyConfirmed'] else 'incomplete'
        if not row['dailyConfirmed']:row['reason']='Free entry and retreat were accepted; the server did not credit the Galactic War daily'
        if archive_error:raise UnsupportedWarDaily('Galactic War retreat completed but its original input archive failed: '+archive_error)
        return profile,dict(results=[dict(row)],error=None,crystalsSpent=0,battles=1)
    except Exception as error:
        row.update(status='unverified',reason=str(error))
        # The caller must stop mutations; no guessed counter/state or retry.
        return profile,dict(results=[dict(row)],error=str(error),crystalsSpent=0,battles=int(row['entryAccepted']))
