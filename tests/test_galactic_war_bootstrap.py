"""First free map admission, saved native response and no uncertain retries."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import galactic_war_bootstrap as bootstrap
import test_war as fixture

DAILY='daily_complete_galactic_war_battle_under_level_85'
class Session:
 def __init__(self):
  self._initial={};self.calls=[];self.omit=False
  self.profile=dict(allyCode='fixture',level=40,serverTime=fixture.NOW,currencies=[dict(type=2,quantity=100)],dailies=[dict(id=DAILY,current=0,target=1,claimed=False)])
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if not self.omit:self._initial=fixture.snapshot(sim=False)
  return {}

class FirstWar(unittest.TestCase):
 def test_unlocked_daily_starts_one_free_native_map(self):
  session=Session();profile,rows=bootstrap.start(session,session.account())
  self.assertEqual(len(session.calls),1);service,method,payload=session.calls[0]
  self.assertEqual((service,method),('BattleRpc','ResetWar'));self.assertEqual(text(decode(payload),1),fixture.ID)
  self.assertEqual(rows[0]['status'],'completed');self.assertEqual(rows[0]['crystalsSpent'],0)
  bootstrap.start(session,profile);self.assertEqual(len(session.calls),1)
 def test_existing_maps_locked_daily_or_used_free_start_are_never_reset(self):
  for case in ('existing','locked','used','duplicate','malformed'):
   with self.subTest(case=case):
    session=Session()
    if case=='existing':session._initial=fixture.snapshot(sim=False)
    if case=='locked':session.profile['dailies']=[]
    if case in ('used','duplicate','malformed'):
     cap=field(1,'WAR:'+fixture.ID)+field(2,1 if case=='used' else 0)+field(4,(fixture.NOW+1000)*1000)
     session._initial[33]=[cap]*(2 if case=='duplicate' else 1)
     if case=='malformed':session._initial[33][0]+=field(2,0)
    bootstrap.start(session,session.account());self.assertEqual(session.calls,[])
 def test_missing_accepted_map_stops_without_repeating_start(self):
  session=Session();session.omit=True
  with self.assertRaisesRegex(RuntimeError,'could not be confirmed'):bootstrap.start(session,session.account())
  with self.assertRaisesRegex(RuntimeError,'no repeat'):bootstrap.start(session,session.account())
  self.assertEqual(len(session.calls),1)

if __name__=='__main__':unittest.main()
