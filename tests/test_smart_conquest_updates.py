"""Native Conquest receipts update held state without account requests."""
import copy,sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text,field
import smart_conquest_updates as updates

EVENT='CONQUEST_VOL25:instance'
NODE='CONQUEST:CONQUEST_VOL25:I_DIFF:S0:N1A'

def initial():
 status=field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL25')+field(18,10)
 status+=field(11,field(1,4)+field(2,'N0A')+field(3,'S0'))
 return {71:[status],5:[b'wallet-unchanged']}

class ConquestUpdateTests(unittest.TestCase):
 def apply(self,initial,method,payload,response):
  self.assertTrue(updates.apply(initial,('ConquestRpc',method),payload,response))
  return decode(initial[71][0])
 def test_join_publishes_exact_status_and_resets_only_returned_store_counters(self):
  data=initial();data[19]=[field(1,field(1,'reset')+field(2,3))+field(1,field(1,'keep')+field(2,4))]
  status=field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL25')
  result=self.apply(data,'JoinConquest',field(1,8)+field(2,EVENT),{1:[status],2:[b'reset']})
  self.assertEqual(text(result,6),EVENT);self.assertEqual(data[71],[status]);self.assertEqual(data[5],[b'wallet-unchanged'])
  rows=decode(data[19][0])[1];self.assertEqual([text(decode(row),1) for row in rows],['keep'])
 def test_claim_tracks_regular_and_premium_ranks_but_leaves_delta_for_inventory_owner(self):
  data=initial();delta=field(1,field(1,field(1,1)+field(2,25)))
  response={1:[delta]};pair=('ConquestRpc','ClaimImmediateReward')
  status=self.apply(data,pair[1],field(2,10)+field(2,20)+field(3,30),response)
  self.assertEqual(status[18],[10,20]);self.assertEqual(status[20],[30]);self.assertEqual(data[5],[b'wallet-unchanged'])
  self.assertEqual(updates.inventory_deltas(pair,response),(delta,))
 def test_disk_selection_adds_artifact_choice_and_completes_only_the_selected_node(self):
  data=initial();artifact=field(1,'owned-disk')+field(2,'disk-definition')
  status=self.apply(data,'SelectArtifact',field(1,NODE)+field(2,1),{1:[artifact],3:[field(1,NODE)+field(2,1)]})
  self.assertEqual(status[10],[artifact]);selection=decode(status[17][0]);self.assertEqual((text(selection,1),first(selection,2)),(NODE,1))
  nodes={text(decode(raw),2):first(decode(raw),1) for raw in status[11]};self.assertEqual(nodes,{'N0A':4,'N1A':4})
 def test_disk_choice_can_be_derived_from_accepted_request_if_optional_selection_omitted(self):
  data=initial();status=self.apply(data,'SelectArtifact',field(1,NODE)+field(2,0),{1:[field(1,'owned')+field(2,'definition')]})
  self.assertEqual(first(decode(status[17][0]),2),0)
 def test_merchant_requires_the_returned_node_and_preserves_other_progress(self):
  data=initial();status=self.apply(data,'SelectMerchantNode',field(1,NODE),{1:[NODE.encode()]})
  self.assertEqual(len(status[11]),2);self.assertNotIn(10,status)
 def test_status_observation_replaces_conquest_energy_preserving_other_energy(self):
  data=initial();regular=field(1,1)+field(3,120);data[2]=[field(19,123)+field(4,regular)+field(4,field(1,7)+field(3,144)+field(6,1))]
  energy=field(1,7)+field(3,144)+field(6,20)
  self.apply(data,'GetConquestStatus',b'',{1:list(data[71]),2:[energy]})
  player=decode(data[2][0]);self.assertEqual(first(player,19),123);self.assertEqual(player[4],[regular,energy])
 def test_invalid_receipts_do_not_partially_change_state(self):
  cases=[('JoinConquest',field(1,9)+field(2,EVENT),{1:initial()[71]}),
   ('ClaimImmediateReward',field(2,10),{}),
   ('SelectMerchantNode',field(1,NODE),{1:[b'wrong-node']}),
   ('SelectArtifact',field(1,NODE)+field(2,0),{1:[field(1,'id')+field(2,'def')],3:[field(1,NODE)+field(2,1)]}),
   ('SelectMerchantNode',field(1,NODE),{1:[NODE.encode()],99:[b'unknown']}),
   ('GetConquestStatus',b'',{2:[field(1,1)+field(3,120)]})]
  for method,payload,response in cases:
   with self.subTest(method=method):
    data=initial();before=copy.deepcopy(data)
    with self.assertRaises(ValueError):updates.apply(data,('ConquestRpc',method),payload,response)
    self.assertEqual(data,before)
 def test_unrelated_rpc_is_not_handled(self):
  data=initial();before=copy.deepcopy(data)
  self.assertFalse(updates.apply(data,('GuildRpc','ClaimImmediateReward'),b'',{}));self.assertEqual(data,before)

 def test_battle_finish_publishes_returned_node_and_stamina_without_inventing_stars(self):
  data=initial();before=decode(data[71][0]);before[14]=[field(1,'unit-a')+field(2,100),field(1,'unit-b')+field(2,60)]
  data[71]=[updates._encode(before)]
  identifier=field(1,'CONQUEST')+field(2,'CONQUEST_VOL25')+field(3,'S0')+field(4,8)+field(5,'N1A')
  response={25:[field(1,6)+field(2,'N1A')+field(3,'S0')],24:[field(1,'unit-a')+field(2,90)+field(4,123)]}
  self.assertTrue(updates.apply_battle_finish(data,field(7,10),response,identifier))
  status=decode(data[71][0]);nodes={text(decode(raw),2):first(decode(raw),1) for raw in status[11]}
  self.assertEqual(nodes,{'N0A':4,'N1A':6})
  self.assertEqual({text(decode(raw),1):first(decode(raw),2) for raw in status[14]},{'unit-a':90,'unit-b':60})
  self.assertEqual(data[5],[b'wallet-unchanged'])

 def test_bad_stamina_or_wrong_node_does_not_partially_apply_battle_receipt(self):
  identifier=field(1,'CONQUEST')+field(2,'CONQUEST_VOL25')+field(3,'S0')+field(4,8)+field(5,'N1A')
  for response in ({25:[field(1,7)+field(2,'wrong')+field(3,'S0')]},
                   {25:[field(1,7)+field(2,'N1A')+field(3,'S0')],24:[field(1,'unit')+field(2,101)]}):
   data=initial();before=copy.deepcopy(data)
   with self.assertRaises(ValueError):updates.apply_battle_finish(data,field(7,10),response,identifier)
   self.assertEqual(data,before)

 def test_conquest_cost_uses_native_mission_and_exact_event_context(self):
  import conquest
  data=initial();identifier=field(1,'CONQUEST')+field(2,'CONQUEST_VOL25')+field(3,'S0')+field(4,8)+field(5,'N1A')
  request=field(1,identifier)+field(5,'CONQUEST_VOL25')+field(6,'instance')+field(7,10)
  catalogue={'definitions':{'CONQUEST_VOL25':{'difficulties':{'8':{'sectors':[{'id':'S0','nodes':[{'id':'N1A','conquestMissionId':'mission'}]}]}}}},
             'missions':{'mission':{'cost':[{'type':8,'id':'CONQUEST','minQuantity':15,'maxQuantity':15}]}}}
  with patch.object(conquest,'DATA',catalogue):
   self.assertEqual(updates.cost(data,request),(7,15))
   self.assertEqual(updates.cost(data,decode(request)),(7,15))
   self.assertIsNone(updates.cost(data,request.replace(field(6,'instance'),field(6,'old-instance'))))
   catalogue['missions']['mission']['cost'][0]['maxQuantity']=20
   self.assertIsNone(updates.cost(data,request))

 def test_final_matching_accepts_stamina_regeneration_and_detects_lost_progress(self):
  expected=initial();status=decode(expected[71][0]);status[14]=[field(1,'unit')+field(2,80)]
  status[10]=[field(1,'disk')+field(2,'definition')];status[17]=[field(1,NODE)+field(2,0)];expected[71]=[updates._encode(status)]
  actual=copy.deepcopy(expected);fresh=decode(actual[71][0]);fresh[14]=[field(1,'unit')+field(2,81)];fresh[9]=fresh.pop(10);actual[71]=[updates._encode(fresh)]
  self.assertTrue(updates.matches(expected,actual))
  for tag in (18,11,9,17):
   altered=copy.deepcopy(actual);row=decode(altered[71][0]);row.pop(tag,None);altered[71]=[updates._encode(row)]
   self.assertFalse(updates.matches(expected,altered),tag)

if __name__=='__main__':unittest.main()
