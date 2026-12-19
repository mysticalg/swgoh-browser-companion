"""One budgeted native cap refill for an outstanding daily; never retry.

0.41.1 StoreService.ResetDailyActionCap1D5CA30: request.id1;
ResetDailyActionCapResponse.inventory_delta2. Native cap-status update9
supplies the actual remaining attempts; no counters are predicted here.
"""
import coliseum_roster as roster
from protocol import ALLOWED_METHODS,decode,field,first,text
from farming import balance

ALLOWED_METHODS.add(('StoreRpc','ResetDailyActionCap'))

def quote(initial,profile,limit):
    if type(limit) is not int or limit<0:raise ValueError('Invalid daily refill budget')
    try:
        _,_,_,_,mission,_,status=roster._context(initial,profile['serverTime'])
        if status['remaining'] or status['reason']!='All free Coliseum attempts are used':return None
        if status['boss']!='TERENTATEK' or status['tier'] not in (1,2,3):return None
        usage=roster.attempts(initial,mission,profile['serverTime'])
        aliases={usage['scope'],usage['scope'].rsplit(':',1)[0],usage['capId']}
        caps=[decode(raw) for raw in initial.get(33,[]) if text(decode(raw),1) in aliases
              and (not first(decode(raw),5,1) or roster._seconds(first(decode(raw),4))>profile['serverTime'])]
        if len(caps)!=1:return None
        cap=caps[0];purchases=first(cap,3)
        if type(purchases) is not int or purchases<0:return None
        costs=roster.CAPS[usage['capId']].get('purchaseCost',[])
        if purchases>=len(costs):return None
        cost=costs[purchases]
        if not (cost.get('id')=='PREMIUM' and cost.get('type')==3
                and cost.get('minQuantity')==cost.get('maxQuantity')==250):return None
        if min(limit,balance(profile,2))<250:return None
        return dict(id=text(cap,1),purchases=purchases,price=250,crystals=balance(profile,2))
    except (ValueError,KeyError,TypeError,IndexError):return None

def quote_era_arena(initial,profile,limit):
    import era_arena
    if type(limit) is not int or limit<0:raise ValueError('Invalid daily refill budget')
    state=era_arena.status(initial,profile['serverTime'])
    if state['remaining'] or not state['counterKnown'] or state.get('cooldownUntil'):return None
    caps=[decode(raw) for raw in initial.get(33,[]) if 'ERAARENA' in text(decode(raw),1).replace('_','').upper()
          and (not first(decode(raw),5,1) or roster._seconds(first(decode(raw),4))>profile['serverTime'])]
    if len(caps)!=1 or any(len(values)!=1 for values in caps[0].values()):return None
    cap=caps[0];purchases=first(cap,3)
    costs=roster.CAPS['ERA_ARENA_BATTLE_CAP'].get('purchaseCost',[])
    if type(purchases) is not int or not 0<=purchases<len(costs):return None
    cost=costs[purchases]
    if (cost.get('id')!='PREMIUM' or cost.get('type')!=3
            or cost.get('minQuantity')!=250 or cost.get('maxQuantity')!=250
            or min(limit,balance(profile,2))<250):return None
    return dict(id=text(cap,1),purchases=purchases,price=250,crystals=balance(profile,2))

def _purchase(session,profile,offer,status,activity):
    if not offer:return profile,None
    # The caller must stop if any submission/receipt or exact cost is uncertain.
    session.rpc('StoreRpc','ResetDailyActionCap',field(1,offer['id']))
    fresh=session.account()
    rows=[decode(raw) for raw in session._initial.get(33,[]) if text(decode(raw),1)==offer['id']]
    if (len(rows)!=1 or first(rows[0],3)!=offer['purchases']+1 or first(rows[0],2)!=0
            or offer['crystals']-balance(fresh,2)!=offer['price']
            or status(session._initial,fresh['serverTime'])['remaining']<1):
        raise RuntimeError(activity+' refill could not be confirmed; do not retry')
    return fresh,dict(activity=activity+' daily attempt refill',status='verified',crystalsSpent=offer['price'])

def purchase(session,profile,limit):
    return _purchase(session,profile,quote(session._initial,profile,limit),roster.status,'Coliseum')

def purchase_era_arena(session,profile,limit):
    import era_arena
    return _purchase(session,profile,quote_era_arena(session._initial,profile,limit),era_arena.status,'Era Arena')
