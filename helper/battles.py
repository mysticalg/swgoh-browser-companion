"""Native battle entry and explicitly requested client outcome submissions."""
from protocol import decode,first,text,field,RpcError

def retreat_payload(battle_data,battle_type):
 data=decode(battle_data)
 state=field(3,first(data,10))+field(4,battle_data)
 return field(2,state)+field(3,3)+field(7,battle_type)+field(13,1)

def enter_and_retreat(session,start_payload,battle_type=1):
 try:response=session.rpc('BattleRpc','BattleStart',start_payload)
 except RpcError as failure:
  failure.battle_started=False;raise
 battle_data=first(response,1,b'')
 if not battle_data:raise RuntimeError('Battle entry returned no battle data. Stopped without submitting an outcome.')
 try:session.rpc('BattleRpc','BattleFinish',retreat_payload(battle_data,battle_type))
 except RpcError as failure:
  failure.battle_started=True;raise
 return session.account()

def win_payload(battle_data,battle_type=1,stars=1,*,player_states=()):
 if stars not in (1,2,3):raise ValueError('Choose 1–3 battle stars')
 data=decode(battle_data)
 encounters=[int(text(decode(raw),3)) for raw in data.get(4,[]) if text(decode(raw),3).isdigit()]
 last=max(encounters,default=first(data,10));minimal=field(1,first(data,1))+field(10,last)
 state=field(3,max(0,last-1))+field(4,minimal)
 if player_states:
  state+=b''.join(field(tag,raw) for tag in (6,7) for raw in player_states)
 return field(2,state)+field(3,1)+field(7,battle_type)+field(11,4+stars)+field(13,1)

def enter_and_report_win(session,start_payload,battle_type=1,stars=1,refresh=True,*,criteria=None,player_states=()):
 if criteria is not None and not callable(criteria):raise ValueError('Battle criteria must be an internal builder')
 if type(player_states) is not tuple or player_states and (battle_type!=10 or stars!=3 or not 1<=len(player_states)<=5 or any(type(raw) is not bytes or not raw for raw in player_states)):
  raise ValueError('Owned survivor states require the explicit three-star Conquest report')
 try:response=session.rpc('BattleRpc','BattleStart',start_payload)
 except RpcError as failure:
  failure.battle_started=False;raise
 battle_data=first(response,1,b'')
 if not battle_data:raise RuntimeError('Battle entry returned no data; no win was submitted.')
 # Keep the native entry packet available to the caller.  Campaign quest
 # routing uses the server's returned enemy definitions to learn which
 # already-cleared node can actually advance a faction-defeat counter; it
 # never guesses an enemy composition from the node name or reward table.
 session._last_battle_start_data=battle_data
 session._last_battle_start_payload=start_payload
 finish=win_payload(battle_data,battle_type,stars,player_states=player_states)
 if criteria is not None:
  statistics=criteria(battle_data)
  if statistics:finish+=field(10,statistics)
 response=session.rpc('BattleRpc','BattleFinish',finish)
 return (session.account() if refresh else None),response
