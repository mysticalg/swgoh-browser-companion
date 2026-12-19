import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import conquest

def snapshot(nodes=('N0A','N1A','N2A')):
 c=field(6,'CONQUEST_VOL25:instance')+field(7,8)+field(8,'CONQUEST_VOL25')
 c+=b''.join(field(11,field(1,5 if n=='N2A' else 4)+field(2,n)+field(3,'S0')) for n in nodes)
 return {71:[c]}

class Session:
 def __init__(self,nodes=('N0A','N1A','N2A')):
  self._initial=snapshot(nodes);self.calls=[];self.profile=dict(serverTime=1700000000,energy=[dict(type=7,current=100)])
 def account(self):return self.profile
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,decode(payload)))
  if method=='GetConquestDynamicPreview':
   sector=text(decode(payload),1);self._conquest_previews={sector+':'+n.decode():{4:[field(1,'disk')]} for n in decode(payload).get(2,[])}
  if method=='SelectArtifact':self._initial=snapshot(('N0A','N1A'))
  return {}

class ConquestTests(unittest.TestCase):
 def test_refills_respect_budget_and_price_increase(self):
  for budget,expected in ((0,0),(49,0),(50,50),(150,150),(200,150)):
   session=Session();session.done=0;session.purchases=0;session.profile['energy'][0]['current']=14;session.profile['currencies']=[dict(type=2,quantity=1000)]
   def quote(initial):
    node=f'N{session.done+2}A'
    return dict(joined=True,event='CONQUEST_VOL25:instance',definition='CONQUEST_VOL25',difficulty=8,completedNodes=session.done,frontier=[dict(id='node',sector='S0',node=node,type=1,energy=15,requirement='')])
   def refill(initial,kind,now):return dict(price=50 if session.purchases<3 else 100)
   def rpc(service,method,payload=b''):
    self.assertEqual(method,'RefreshEnergy');self.assertEqual(first(decode(payload),1),7)
    session.profile['currencies'][0]['quantity']-=refill(None,7,0)['price'];session.profile['energy'][0]['current']+=120;session.purchases+=1
    return {}
   session.rpc=rpc
   def win(s,start,battle_type):
    node=quote(None)['frontier'][0]['node'];s.done+=1;s.profile['energy'][0]['current']-=15
    s._initial[71]=[field(11,field(1,5)+field(2,node)+field(3,'S0'))]
    return s.profile,{}
   with patch.object(conquest,'overview',side_effect=quote),patch.object(conquest,'squad',return_value=b'team'),patch.object(conquest,'refill_quote',side_effect=refill),patch.object(conquest.refill_policy,'purchase',side_effect=lambda s,k:s.rpc('StoreRpc','RefreshEnergy',field(1,k))),patch.object(conquest,'refresh_previews',side_effect=lambda s,q:q),patch.object(conquest,'free_actions',return_value=[]),patch('battles.enter_and_report_win',side_effect=win):
    _,result=conquest.execute(session,dict(crystalLimit=budget),lambda _:None,'run')
   self.assertEqual(result['crystalsSpent'],expected);self.assertLessEqual(result['crystalsSpent'],budget);self.assertEqual(result['refills'],expected//50)
 def test_invalid_refill_limits_are_rejected(self):
  for value in (-1,True,1.5,100001):
   with self.assertRaises(ValueError):conquest.execute(Session(),dict(crystalLimit=value),lambda _:None,'run')
 def test_free_claim_uses_proven_battle_stars_and_threshold_id(self):
  nodes=['N2A','N3A','N4A','N5A','N7A','N8A','N9A','N10A','N11A','N13A']
  c=field(6,'CONQUEST_VOL25:instance')+field(7,8)+field(8,'CONQUEST_VOL25')+b''.join(field(11,field(1,5)+field(2,n)+field(3,'S0')) for n in nodes)
  claims=conquest.free_actions({71:[c]});self.assertEqual(len(claims),1);self.assertEqual(first(decode(claims[0]['payload']),2),10)
  self.assertNotIn(3,decode(claims[0]['payload']));self.assertEqual(conquest.free_actions({71:[c+field(18,10)]}),[])
 def test_forward_path_uses_installed_connections_and_exclusions(self):
  q=conquest.overview(snapshot());self.assertEqual(q['difficultyName'],'Easy');self.assertEqual(q['completedBattles'],1)
  self.assertEqual({r['node'] for r in q['frontier']},{'N3A','N3B'})
  self.assertTrue(all(r['energy']==15 for r in q['frontier']))
 def test_join_requires_current_entry_and_sends_combined_event_instance_id(self):
  session=Session();session._initial={}
  def rpc(service,method,payload=b''):
   if method=='JoinConquest':session.request=decode(payload);session._initial=snapshot()
   return {}
  session.rpc=rpc
  entries=[dict(event='CONQUEST_VOL25:instance',difficulties=[dict(id=8,available=True)])]
  with patch.object(conquest,'entry_options',return_value=entries):_,result=conquest.execute(session,dict(event='CONQUEST_VOL25:instance',difficulty=8),lambda _:None,'join')
  self.assertEqual(text(session.request,2),'CONQUEST_VOL25:instance');self.assertEqual(first(session.request,1),8);self.assertEqual(result['results'][0]['status'],'completed')
 def test_battle_uses_conquest_type_and_checks_persisted_node(self):
  session=Session();q=conquest.overview(session._initial);row=q['frontier'][0]
  def win(s,start,battle_type):
   request=decode(start);self.assertEqual(first(request,7),10);self.assertEqual(battle_type,10)
   self.assertEqual(text(decode(first(request,1)),5),row['node']);s._initial=snapshot(('N0A','N1A','N2A',row['node']))
   return s.profile,{1:[field(1,field(1,field(1,39)+field(2,5)))]}
  with patch.object(conquest,'squad',return_value=b'team'),patch('battles.enter_and_report_win',side_effect=win):_,result=conquest.execute(session,dict(nodeId=row['id']),lambda _:None,'step')
  self.assertEqual(result['results'][0]['status'],'completed');self.assertEqual(result['rewards'][0]['quantity'],5)
 def test_unconfirmed_win_is_not_retried(self):
  session=Session();row=conquest.overview(session._initial)['frontier'][0]
  with patch.object(conquest,'squad',return_value=b'team'),patch('battles.enter_and_report_win',return_value=(session.profile,{})) as call:
   _,result=conquest.execute(session,dict(nodeId=row['id']),lambda _:None,'step')
  self.assertEqual(call.call_count,1);self.assertEqual(result['results'][0]['status'],'unverified');self.assertTrue(result['error'])
 def test_disk_selection_is_from_fresh_preview(self):
  session=Session(('N0A',));row=conquest.overview(session._initial)['frontier'][0]
  _,result=conquest.execute(session,dict(nodeId=row['id'],choice=0),lambda _:None,'step')
  self.assertEqual(result['results'][0]['status'],'completed');self.assertTrue(any(c[1]=='SelectArtifact' for c in session.calls))
 def test_insufficient_energy_never_starts_battle(self):
  session=Session();session.profile['energy'][0]['current']=0
  with patch.object(conquest,'squad',return_value=b'team'):
   _,result=conquest.execute(session,dict(maxBattles=10),lambda _:None,'run')
  self.assertIn('energy',result['error']);self.assertFalse(any(c[1]=='BattleStart' for c in session.calls))

if __name__=='__main__':unittest.main()
