import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import campaigns,farming

MODES=[('C01L','PVE',1),('C01D','PVE',1),('C01H','CANTINAPVE',5),('C01SP','SHIPPVE',3),('C01MB','MOD',6)]
def identifier(mode):return field(1,mode)+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
CATALOGUE={f'{mode}:M01:N01:4:Mi01':dict(campaign=mode,map='M01',node='N01',difficulty=4,mission='Mi01',nameKey='fixture',grind=True,conditionalCost=[],cap='',cooldown='',cost=[dict(id=currency,type=8,minQuantity=6,maxQuantity=6)]) for mode,currency,_ in MODES}

class Session:
 def __init__(self,rating=7):
  self._initial={62:[field(1,identifier(mode))+field(2,rating) for mode,_,_ in MODES]};self.calls=[]
  self.profile=dict(allyCode='123456789',serverTime=1700000000,currencies=[dict(type=2,quantity=500),dict(type=15,quantity=10)],energy=[dict(type=k,current=60) for k in (1,3,5,6)])
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  if method!='RedeemGrindTicketsMulti':raise AssertionError('Only native SIM is permitted in this fixture')
  request=decode(first(decode(payload),1));key=campaigns.mission_key(decode(first(request,1)));count=first(request,2);m=CATALOGUE[key]
  kind=next(k for mode,_,k in MODES if mode==m['campaign'])
  next(e for e in self.profile['energy'] if e['type']==kind)['current']-=count*6
  self.profile['currencies'][1]['quantity']-=count;self.calls.append((key,count));return {}

class CampaignBrowserTests(unittest.TestCase):
 def setUp(self):
  for module in (campaigns,farming):
   p=patch.object(module,'MISSIONS',CATALOGUE);p.start();self.addCleanup(p.stop)
 def test_all_five_campaigns_are_listed_with_saved_stars_and_energy(self):
  s=Session();rows=campaigns.mission_browser(s._initial,s.account())
  self.assertEqual(len(rows),5);self.assertTrue(all(r['stars']==3 and r['simReady'] and r['cost']==6 for r in rows));self.assertEqual(s.calls,[])
 def test_hidden_parent_overrides_saved_three_star_child(self):
  s=Session();s._initial[62].append(field(1,field(1,'C01L')+field(2,'M01'))+field(2,2))
  row=next(r for r in campaigns.mission_browser(s._initial,s.account()) if r['campaign']=='C01L')
  self.assertFalse(row['simReady']);self.assertIn('locked',row['reason'])
  node=next(r for r in farming.nodes(s._initial,s.account()) if r['id']==row['id']);self.assertIn('locked',node['blocked'])
  with self.assertRaises(ValueError):campaigns.simulate(s,dict(nodeId=row['id']),lambda _:None)
  self.assertEqual(s.calls,[])
 def test_first_clears_and_unknown_nodes_never_submit_battle_results(self):
  for rating in (1,2,3,5,6):
   s=Session(rating);key=next(iter(CATALOGUE))
   self.assertFalse(any(r['simReady'] for r in campaigns.mission_browser(s._initial,s.account())))
   with self.assertRaises(ValueError):campaigns.simulate(s,dict(nodeId=key),lambda _:None)
   self.assertEqual(s.calls,[])
  s=Session();s._initial[62]=[];self.assertTrue(all('not been returned' in r['reason'] for r in campaigns.mission_browser(s._initial,s.account())))
 def test_real_sim_request_and_energy_ticket_debits_for_each_mode(self):
  for key in CATALOGUE:
   s=Session();profile,result=campaigns.simulate(s,dict(nodeId=key,maxSims=2),lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(result['sims'],2);self.assertEqual(result['spent'],0);self.assertEqual(result['accountId'],'123456789');self.assertEqual(s.calls,[(key,2)])
   self.assertEqual(farming.balance(profile,15),8)
 def test_limited_energy_caps_batch_without_refill(self):
  s=Session();s.profile['energy'][0]['current']=6
  _,result=campaigns.simulate(s,dict(nodeId='C01L:M01:N01:4:Mi01',maxSims=20),lambda _:None)
  self.assertEqual(result['sims'],1);self.assertEqual(result['spent'],0);self.assertEqual(len(s.calls),1)
 def test_changed_account_during_preflight_stops_before_any_sim(self):
  s=Session();original=s.account;calls=0
  def account():
   nonlocal calls
   calls+=1;value=original()
   if calls>1:value['allyCode']='987654321'
   return value
  s.account=account
  with self.assertRaisesRegex(ValueError,'Account changed before'):campaigns.simulate(s,dict(nodeId=next(iter(CATALOGUE))),lambda _:None)
  self.assertEqual(s.calls,[])
 def test_no_tickets_or_energy_or_daily_attempts_prevents_execution(self):
  for missing in ('tickets','energy','attempts'):
   s=Session();key='C01L:M01:N01:4:Mi01'
   if missing=='tickets':s.profile['currencies'][1]['quantity']=0
   if missing=='energy':s.profile['energy'][0]['current']=0
   limit=patch('events.entry_limit',return_value=dict(reason='Daily attempts used') if missing=='attempts' else None)
   with limit:
    with self.assertRaises(ValueError):campaigns.simulate(s,dict(nodeId=key),lambda _:None)
   self.assertEqual(s.calls,[])
 def test_invalid_counts_unknown_options_or_events_fail_before_account_read(self):
  key=next(iter(CATALOGUE))
  for payload in (dict(nodeId=key,maxSims=True),dict(nodeId=key,maxSims=0),dict(nodeId=key,maxSims=21),dict(nodeId=key,crystalLimit=50),dict(nodeId='EVENTS:M01:N01:4:Mi01')):
   with self.assertRaises(ValueError):campaigns.simulate(None,payload,lambda _:None)

if __name__=='__main__':unittest.main()
