"""Native Fleet receipts and the lock/attempt/energy gates for Smart Complete."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from snapshot_native_fixture import NativeFixture,NOW
from test_fleet_progression import Inventory,needed,RECIPES
from protocol import field,decode,first,text
import fleet,farming,events,smart,account_updates,smart_snapshot,campaigns

HARD='C01SP:M01:SHPH01:5:Mi01'
SOFT='C01SP:M01:SHP01:4:Mi01'
TARGET='ARC170CLONESERGEANT'
PILOT=events.UNITS[TARGET]['crew'][0]
TARKIN='SHIP_EVENTS:PRELUDE:PR02TARKIN_GND_A:4:TIER_04'
WINDU='SHIP_EVENTS:PRELUDE:PR03WINDU_GND_A:4:TIER_05'
def identifier(key):
 c,m,n,d,i=key.split(':')
 return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)
def mission(key,rating=7):return field(1,identifier(key))+field(2,rating)
def material(amount):return field(1,'unitshard_'+TARGET)+field(2,amount)
def unit(base):return field(1,'owned_'+base)+field(2,base+':ONE_STAR')+field(8,1)+field(9,1)
def cap(used):return field(1,'PVE:C01SP:M01:HARD_DIFF:SHPH01:Mi01')+field(2,used)+field(4,NOW+3600)
def coin(quantity):return field(1,15)+field(2,quantity)

class FleetServer(NativeFixture):
 def __init__(self):
  super().__init__();self.level=64;self.tickets=10;self.stored[3]=143
  self.used=4;self.shards=needed(TARGET)-1;self.activated=False;self.sims=[];self.return_cap=True
  self.missions=[mission(SOFT),mission(HARD)]
 def player(self):
  values=field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fleet Fixture')
  for kind,amount in self.stored.items():
   values+=field(4,field(1,kind)+field(2,NOW+max(0,100-amount)*360)+field(3,100)+field(4,360)+field(6,max(0,amount-100)))
  return values
 def initial(self):
  initial=super().initial()
  initial[62]=self.missions;initial[33]=[cap(self.used)]
  inv=initial[5][0]+field(1,unit(PILOT))+field(9,coin(self.tickets))
  if self.shards:inv+=field(5,material(self.shards))
  if self.activated:inv+=field(1,unit(TARGET))
  initial[5]=[inv];return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('RedeemGrindTicketsMulti','Craft'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='Craft':
   assert text(decode(payload),1)==RECIPES[TARGET]['recipe'] and not self.activated
   assert self.shards>=needed(TARGET)
   self.shards-=needed(TARGET);self.activated=True
   return {1:[field(1,field(2,unit(TARGET)))+field(2,field(4,material(needed(TARGET))))]}
  request=decode(payload);inner=decode(first(request,1))
  assert first(request,2)==1
  key=events.mission_key(decode(first(inner,1)));count=first(inner,2)
  assert key in (HARD,SOFT) and self.tickets>=count
  self.sims.append((key,count));self.tickets-=count
  delta=field(2,field(1,coin(count)))
  if key==HARD:
   assert count==1 and self.used<5
   self.used+=1;self.shards+=1;self.stored[3]-=16
   delta+=field(1,field(4,material(1)))
   if self.return_cap:self._last_rpc_updates=[field(2,'DAILYACTIONCAPSTATUSUPDATE')+field(3,field(1,cap(self.used)))]
  else:self.stored[3]-=8*count
  return {2:[delta],3:[self.player()]}

class FleetEnergyTests(unittest.TestCase):
 def setUp(self):
  for ctx in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='fleet-energy-fixture')):
   ctx.start();self.addCleanup(ctx.stop)
 def run_smart(self,s):
  with patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False,autoFarming=False),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertFalse(r.get('stageFailures'),r)
  self.assertEqual(r['snapshotStats']['remoteSnapshots'],2)
  self.assertNotIn('RefreshEnergy',s.calls);self.assertEqual(r['crystalsSpent'],0)
  return r
 def test_genuine_sim_receipts_enable_zero_credit_activation_at_end(self):
  s=FleetServer();r=self.run_smart(s)
  self.assertEqual(s.calls,['GetInitialData','RedeemGrindTicketsMulti','RedeemGrindTicketsMulti','Craft','GetInitialData'])
  self.assertEqual(s.sims,[(HARD,1),(SOFT,9)])
  self.assertEqual(s.tickets,0);self.assertEqual(s.stored[3],55)
  self.assertTrue(s.activated)
  self.assertEqual(r['details']['Activate ships after farming']['unlocked'],1)
  self.assertEqual(r['details']['Fleet energy and blueprints']['energyUsed'],88)
 def test_attempt_cap_falls_back_to_normal_nodes_without_a_purchase(self):
  s=FleetServer();s.tickets=500;s.used=5
  r=self.run_smart(s)
  self.assertEqual(s.sims,[(SOFT,17)]);self.assertFalse(s.activated);self.assertEqual(s.stored[3],7)
  self.assertEqual(r['details']['Fleet energy and blueprints']['energyRemaining'],7)
 def test_unconfirmed_hard_attempt_counter_does_not_repeat(self):
  s=FleetServer();s.used=0;s.return_cap=False
  self.run_smart(s)
  self.assertEqual(s.sims,[(HARD,1),(SOFT,9)])
 def test_no_sim_on_blocked_parents_uncleared_nodes_or_no_tickets(self):
  for why in ('parent','uncleared','tickets','locked'):
   with self.subTest(why=why):
    s=FleetServer()
    if why=='parent':s.missions.append(field(1,field(1,'C01SP'))+field(2,2))
    if why=='uncleared':s.missions=[mission(SOFT,6)]
    if why=='tickets':s.tickets=0
    if why=='locked':s.missions=[]
    r=self.run_smart(s)
    self.assertEqual(s.calls,['GetInitialData','GetInitialData'])
    self.assertTrue(r['details']['Fleet energy and blueprints']['reason'])
 def test_commander_training_and_first_clear_reasons(self):
  s=FleetServer()
  for key,words in [(TARKIN,'Grand Moff Tarkin, tier 4'),(WINDU,'Mace Windu, tier 5'),(SOFT,'1-A')]:
   s.missions=[mission(key,3)]
   q=fleet.readiness(s.initial(),dict(serverTime=NOW,level=64),nodes=[])
   self.assertIn(words,q['reason'])
 def test_changing_account_cannot_begin_a_sim(self):
  s=Inventory([]);s._initial[62]=[mission(SOFT)]
  old=s.account;calls=[]
  def swap():
   calls.append(1);return dict(old(),allyCode='other' if len(calls)>1 else 'first')
  s.account=swap
  with self.assertRaisesRegex(ValueError,'Account changed'):fleet.spend_energy(s,lambda _:None)
  self.assertFalse(s.calls)
