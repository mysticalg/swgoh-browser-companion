"""Current-volume route totals, unlock selection and confirmed completion."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import conquest,conquest_routes,conquest_feats
from protocol import decode,field,first,text

VOLUME='CONQUEST_VOL26';EVENT=VOLUME+':current';ROOT='CONQUEST:'+VOLUME+':I_DIFF'

class CurrentConquestTests(unittest.TestCase):
 def test_milestone_consumables_and_feat_disks_are_projected_once_and_reconciled(self):
  import smart_snapshot,smart_conquest_updates
  c=field(6,EVENT)+field(7,9)+field(8,VOLUME);initial={71:[c]}
  item=field(1,'owned-tech')+field(2,'deployablecoolingsystems_tech_overcharged')+field(4,2)
  disk=field(1,'owned-disk')+field(2,'artifact_boomingvoice_4_cost_legendary')+field(3,123)
  receipt=field(1,field(23,item)+field(24,disk))
  smart_snapshot.inventory_delta(initial,receipt);smart_snapshot.inventory_delta(initial,receipt)
  status=decode(first(initial,71,b''));self.assertEqual(status[12],[item]);self.assertEqual(status[10],[disk])
  self.assertTrue(smart_conquest_updates.matches(initial,initial));self.assertFalse(smart_conquest_updates.matches(initial,{71:[c]}))
  with self.assertRaises(ValueError):smart_conquest_updates.item_credit(initial,23,[item+field(99,1)])

 def test_earned_keycard_receipt_does_not_invent_a_wallet_balance_or_double_count(self):
  import smart_snapshot
  initial={71:[field(6,EVENT)+field(7,9)+field(8,VOLUME)]}
  smart_snapshot.inventory_delta(initial,field(1,field(22,5)))
  self.assertEqual(conquest.overview(initial)['totalKeycards'],0)
  self.assertNotIn(9,decode(first(initial,5,b'')))
  with self.assertRaises(ValueError):smart_snapshot.inventory_delta(initial,field(1,field(22,2**64-1)))
  with self.assertRaises(ValueError):smart_snapshot.inventory_delta({},field(1,field(22,5)))

 def test_live_preview_alias_is_presentation_only_in_smart_snapshot(self):
  import smart_snapshot
  initial={1:[b'account'],71:[field(6,EVENT)+field(7,9)+field(8,VOLUME)]};before={k:list(v) for k,v in initial.items()}
  kinds=smart_snapshot.dynamic_updates(initial,[field(2,'CONQUESTDYNAMICPREVIEW')+field(3,field(1,field(1,ROOT+':S0:N1A')))])
  self.assertEqual(kinds,{13});self.assertEqual(initial,before)

 def test_current_native_volume_has_all_maps_and_feats(self):
  d=conquest.DATA['definitions'][VOLUME]['difficulties']
  self.assertEqual(set(d),{'8','9','10'})
  self.assertEqual([len(d[id]['featIds']) for id in ('8','9','10')],[38,38,48])
  self.assertEqual(conquest.card_targets(VOLUME,8),(330,200,495))
  self.assertEqual(conquest.card_targets(VOLUME,9),(330,200,495))
  self.assertEqual(conquest.card_targets(VOLUME,10),(330,334,630))
  for id,meta in d.items():
   self.assertEqual(conquest_routes.battle_maximum(meta['sectors'],conquest.PATHS),330)
   for s in meta['sectors']:
    route=conquest_routes.route(s,conquest.PATHS[s['prefab']]);seen=set()
    self.assertEqual(route[0],(22,18));self.assertEqual(route[1][-1],'N30A')
    for node in route[1]:
     self.assertFalse(set(conquest.PATHS[s['prefab']][node]['exclude'])&seen)
     seen.add(node)
   self.assertTrue(all(conquest.FEATS[f].get('description') for f in meta['featIds']))

 def test_route_prefers_gold_without_counting_unvisited_alternate_branches(self):
  s=conquest.DATA['definitions'][VOLUME]['difficulties']['8']['sectors'][0]
  route=conquest_routes.route(s,conquest.PATHS[s['prefab']],{'N0A','N1A','N2A'})
  self.assertEqual(route[1][0],'N3A')
  c=field(6,EVENT)+field(7,8)+field(8,VOLUME)
  c+=b''.join(field(11,field(1,7 if n=='N2A' else 4)+field(2,n)+field(3,'S0')) for n in ('N0A','N1A','N2A'))
  q=conquest.overview({71:[c]})
  self.assertEqual(q['frontier'][0]['node'],'N3A');self.assertEqual(q['battleKeycards'],3)
  self.assertEqual(q['maximumBattleKeycards'],330);self.assertFalse(q['fullKeycardsComplete'])

 def test_final_disk_advances_sector_without_predicting_a_saved_start_record(self):
  c=field(6,EVENT)+field(7,8)+field(8,VOLUME)+field(11,field(1,4)+field(2,'N30A')+field(3,'S0'))
  initial={71:[c]};q=conquest.overview(initial)
  self.assertEqual([(n['sector'],n['node']) for n in q['frontier']],[('S1','N1A')])
  self.assertEqual(conquest.node_progress(initial,'S1','N0A'),1)
  self.assertEqual(q['completedSectors'],1);self.assertFalse(q['fullKeycardsComplete'])

 def test_full_requires_every_saved_feat_and_final_disk_in_each_sector(self):
  meta=conquest.DATA['definitions'][VOLUME]['difficulties']['8'];c=field(6,EVENT)+field(7,8)+field(8,VOLUME)
  for s in meta['sectors']:
   nodes={n['id']:n for n in s['nodes']}
   for n in conquest_routes.route(s,conquest.PATHS[s['prefab']])[1]:
    c+=field(11,field(1,7 if nodes[n]['type'] in (1,5) else 4)+field(2,n)+field(3,s['id']))
  feats=[field(1,id)+field(2,0)+field(3,1)+field(4,1)+field(6,EVENT)+field(7,ROOT) for id in meta['featIds']]
  initial={71:[c],21:feats};q=conquest.overview(initial)
  self.assertTrue(q['fullKeycardsComplete']);self.assertEqual(q['remainingKeycards'],0)
  self.assertEqual(q['completedSectors'],5)
  initial[21]=feats[:-1];q=conquest.overview(initial)
  self.assertFalse(q['fullKeycardsComplete']);self.assertEqual(len(q['unobservedFeatIds']),1)
  self.assertTrue(q['maxCrateEarned'])
  initial[21]=feats;initial[71]=[c.replace(field(11,field(1,4)+field(2,'N30A')+field(3,'S4')),b'')]
  self.assertFalse(conquest.overview(initial)['fullKeycardsComplete'])

 def test_entry_unlock_includes_next_completed_difficulty_but_not_merely_joined_next(self):
  event=field(1,VOLUME)+field(12,2)+field(37,VOLUME)+field(10,field(1,'current')+field(2,1)+field(3,9999999999999))
  class Session:
   def rpc(self,*args):return {1:[event]}
  s=Session();p=dict(serverTime=1700000000,highestGalacticPower=5000000)
  for joined,completed,allowed in ((8,0,{8}),(8,8,{8,9}),(9,8,{8,9}),(9,9,{8,9,10})):
   s._initial={2:[field(47,joined)+field(48,completed)]}
   rows=conquest.entry_options(s,p)[0]['difficulties']
   self.assertEqual({r['id'] for r in rows if r['available']},allowed)
  p['highestGalacticPower']=3999999
  self.assertFalse(conquest.entry_options(s,p)[0]['difficulties'][-1]['available'])
  p['level']=79
  self.assertFalse(any(d['available'] for d in conquest.entry_options(s,p)[0]['difficulties']))
  self.assertIn('level 85',conquest.smart_availability(s,p)['reason'])

 def test_auto_join_prefers_hard_then_normal_then_easy_and_verifies_selection(self):
  class Session:
   def __init__(self,wrong=False):self.joined=False;self.difficulty=0;self.calls=[];self._initial={};self.wrong=wrong
   def account(self):return dict(serverTime=1700000000)
   def rpc(self,service,method,payload):
    self.calls.append((method,decode(payload)));self.joined=True;self.difficulty=first(decode(payload),1)+(1 if self.wrong else 0);return {}
  def q(s):return dict(joined=s.joined,event=EVENT if s.joined else '',difficulty=s.difficulty,definition=VOLUME,completedNodes=0,frontier=[],feats=[],totalKeycards=0,maximumKeycards=0)
  for allowed,chosen in (({8,9,10},10),({8,9},9),({8},8)):
   s=Session();entry=dict(event=EVENT,difficulties=[dict(id=id,name={8:'Easy',9:'Normal',10:'Hard'}[id],available=id in allowed) for id in (8,9,10)])
   with patch.object(conquest,'overview',side_effect=lambda _:q(s)),patch.object(conquest,'entry_options',return_value=[entry]):
    _,r=conquest.execute(s,dict(maxBattles=1,crystalLimit=0),lambda _:None,'run')
   self.assertEqual(first(s.calls[0][1],1),chosen);self.assertIsNone(r['error'])
   before=len(s.calls)
   with patch.object(conquest,'overview',side_effect=lambda _:q(s)),patch.object(conquest,'entry_options',return_value=[entry]):conquest.execute(s,dict(maxBattles=1,crystalLimit=0),lambda _:None,'run')
   self.assertEqual(len(s.calls),before)
  s=Session(wrong=True)
  with patch.object(conquest,'overview',side_effect=lambda _:q(s)),patch.object(conquest,'entry_options',return_value=[entry]):
   with self.assertRaisesRegex(RuntimeError,'difficulty'):conquest.execute(s,dict(maxBattles=1,crystalLimit=0),lambda _:None,'run')
  self.assertEqual(len(s.calls),1)

 def test_multiple_unit_and_new_faction_feats_preserve_actual_requirements(self):
  f=conquest_feats.condition(dict(description='Win with Sith Assassin and Sith Marauder in your squad'))
  self.assertIsNone(f['reason']);self.assertEqual({r['id'] for r in f['rules'][0]['mandatoryRosterUnit']},{'SITHASSASSIN','SITHMARAUDER'})
  for text in ('Win with a full squad of Geonosians','Win with a full squad of Galactic Republic surviving','Win with at least 3 Imperial Troopers'):
   self.assertIsNone(conquest_feats.condition(dict(description=text))['reason'])
  f=dict(scope=ROOT,description='Defeat at least 100 enemies on the golden Challenge Path')
  self.assertFalse(conquest_feats.applies(f,dict(id=ROOT+':S0:N2A',sector='S0',style=1)))
  self.assertTrue(conquest_feats.applies(f,dict(id=ROOT+':S0:N4A',sector='S0',style=2)))

if __name__=='__main__':unittest.main()
