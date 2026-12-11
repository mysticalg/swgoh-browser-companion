import sys,unittest,copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import activities
from protocol import decode,first

def profile(qid='daily_spend_100_energy',current=94,tickets=10):
 return dict(dailies=[dict(id=qid,current=current,target=100,claimed=False)],currencies=[dict(type=15,quantity=tickets)])

class Session:
 def __init__(self,p,advance=True):self.p=p;self._initial={};self.calls=[];self.advance=advance
 def account(self):return copy.deepcopy(self.p)
 def rpc(self,service,method,request):
  count=first(decode(first(decode(request),1)),2);self.calls.append(count)
  if self.advance:self.p['dailies'][0]['current']+=count*6
  return {}

def option(kind):return dict(energyType=kind,balance=120,cost=6,identifier=b'node',mission=dict(campaign='C01L',map='M01',mission='Mi01'))

class DailyEnergyLevelTests(unittest.TestCase):
 def test_native_daily_descriptions_match_admitted_energy_types(self):
  for qid,kinds in activities.DAILY_ENERGY_TYPES.items():
   desc=activities.localize(activities.DATA['challenges'][qid]['descKey'])
   self.assertEqual(6 in kinds,'Mod Energy' in desc)
   self.assertEqual(3 in kinds,'Ship Energy' in desc)
   self.assertIn('Cantina Energy',desc)
 def test_low_level_daily_ignores_mod_energy_and_verifies_regular_progress(self):
  s=Session(profile())
  with patch.object(activities,'sim_options',return_value=[option(6),option(1)]):_,r=activities.run_resource_dailies(s)
  self.assertEqual(s.calls,[1]);self.assertEqual(r[0]['status'],'completed');self.assertEqual(r[0]['questId'],'daily_spend_100_energy')
 def test_no_irrelevant_mod_farm_for_low_level_daily(self):
  s=Session(profile())
  with patch.object(activities,'sim_options',return_value=[option(6)]):_,r=activities.run_resource_dailies(s)
  self.assertEqual(s.calls,[]);self.assertEqual(r[0]['status'],'blocked')
 def test_ticket_limit_bounds_later_batches(self):
  s=Session(profile(current=0,tickets=2))
  with patch.object(activities,'sim_options',return_value=[option(1)]):activities.run_resource_dailies(s)
  self.assertTrue(all(c<=2 for c in s.calls))
 def test_stalled_counter_stops_without_retry(self):
  s=Session(profile(),advance=False)
  with patch.object(activities,'sim_options',return_value=[option(1)]):_,r=activities.run_resource_dailies(s)
  self.assertEqual(s.calls,[1]);self.assertEqual(r[0]['status'],'unverified')
 def test_no_tickets_or_claimed_objective_never_spends(self):
  for p in (profile(tickets=0),profile(current=100)):
   s=Session(p)
   with patch.object(activities,'sim_options',return_value=[option(1)]):activities.run_resource_dailies(s)
   self.assertEqual(s.calls,[])

if __name__=='__main__':unittest.main()
