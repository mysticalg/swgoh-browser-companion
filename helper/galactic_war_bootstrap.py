"""Start the first free native war when its unlocked daily has no map yet."""
from protocol import decode,field,first,text


def quote(initial,profile):
 import activities,war
 if initial.get(35) or not activities.remaining(profile,'complete_galactic_war') or len(war.WARS)!=1:return None
 identity,definition=next(iter(war.WARS.items()))
 cap=war.CAPS.get(definition.get('cap'),{})
 if cap.get('purchaseCost')!=[] or cap.get('maxActions')!=1:return None
 matches=[decode(raw) for raw in initial.get(33,[]) if text(decode(raw),1)=='WAR:'+identity]
 if len(matches)>1:return None
 if matches:
  row=matches[0];used=first(row,2);expires=first(row,5,1);expiry=war.seconds(first(row,4))
  if (any(len(row.get(tag,[]))>1 for tag in (1,2,4,5)) or type(used) is not int or used<0
      or expires not in (0,1) or expires and expiry<=0):return None
  if used and (not expires or expiry>profile['serverTime']):return None
 return identity


def start(session,profile):
 import war
 identity=quote(session._initial,profile)
 if identity is None:return profile,[]
 if getattr(session,'_galactic_war_bootstrap_pending',None):
  raise RuntimeError('The first Galactic War start needs confirmation; no repeat sent')
 owner=str(profile.get('allyCode') or '');before=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
 session._galactic_war_bootstrap_pending=(owner,identity)
 session.rpc('BattleRpc','ResetWar',field(1,identity))
 profile=session.account()
 rows=war.war_quotes(session._initial,profile['serverTime'])
 after=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
 if (str(profile.get('allyCode') or '')!=owner or after!=before or len(rows)!=1
     or rows[0]['id']!=identity or not rows[0]['known'] or rows[0]['invalid'] or rows[0]['complete']):
  raise RuntimeError('The first Galactic War map or its free cost could not be confirmed; no repeat sent')
 session._galactic_war_bootstrap_pending=None
 return profile,[dict(activity='Start first Galactic War',status='completed',crystalsSpent=0)]
