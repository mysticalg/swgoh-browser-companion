"""Offline parent admission/queue integration; no transport or private files."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from test_gac_auto_setup import Session,status,layout,locked_roster,BASES
from protocol import decode,field,first,text
import gac_auto_setup as setup
import grand_arena

class IntegrationTests(unittest.TestCase):
 def test_ship_zones_stay_empty_and_ships_cannot_become_character_defenders(self):
  initial={76:[layout('3v3')+field(2,field(1,2)+field(3,1))]}
  locked,used,_=setup._locked_roster({8:[field(3,b'')]})
  locked,used,_=setup._locked_roster(decode(status()[4][0]))
  locked.append(dict(base='TIEFIGHTERIMPERIAL',instanceId='ship',level=999,tier=999,stars=7,relic=99))
  plan,error=setup._plan_config(setup._saved_layouts(initial)['3v3'],locked,used,'3v3')
  self.assertIsNone(error);self.assertTrue(plan['unsupportedZones']);self.assertTrue(all(a['zoneNumber']!=2 for a in plan['additions']))
  self.assertFalse(any(u['base']=='TIEFIGHTERIMPERIAL' for a in plan['additions'] for u in a['squad']['units']))
  payload=decode(first(decode(setup._encode_config(plan)),1));fleet=next(decode(z) for z in payload[2] if first(decode(z),1)==2)
  self.assertEqual(first(fleet,3),1);self.assertFalse(fleet.get(2))
 def test_unknown_zone_number_cannot_be_saved_as_characters(self):
  locked,used,_=setup._locked_roster(decode(status()[4][0]))
  unknown=setup._saved_layouts({76:[field(1,'3v3')+field(2,field(1,99)+field(3,1))]})['3v3']
  plan,error=setup._plan_config(unknown,locked,used,'3v3');self.assertIsNone(plan);self.assertIn('combat type',error)
 def test_joined_attack_phase_does_not_send_defense_save(self):
  session=Session();original=session.rpc
  session.rpc=lambda service,method,payload=b'':status(state=2) if method=='GetTerritoryMapStatuses' else original(service,method,payload)
  _,result=setup.run(session);self.assertEqual(session.saved,[]);self.assertTrue(any('phase is closed' in r['reason'] for r in result['results']))
 def test_native_account_requires_durable_identity_and_storage(self):
  session=Session()
  with patch('protocol.native_session',return_value=True):
   with self.assertRaises(setup.SetupBlocked):setup._journal_for(session)
   session._initial[1]=[b'offline-player']
   with patch('runtime_config.data_directory',side_effect=RuntimeError('offline')):
    with self.assertRaises(setup.SetupBlocked):setup._journal_for(session)
 def test_native_legend_and_big_unit_limits_survive_faction_synergy(self):
  a=dict(base='LORDVADER');b=dict(base='SITHPALPATINE')
  self.assertFalse(setup._fits([a],b,dict(legendLimit=1)))
  self.assertTrue(setup._fits([],b,dict(legendLimit=1)))
 def test_setup_action_rejects_attack_or_spending_options(self):
  with self.assertRaises(ValueError):grand_arena.auto_setup(Session(),dict(maxLosses=1),lambda _:None)

if __name__=='__main__':unittest.main()
