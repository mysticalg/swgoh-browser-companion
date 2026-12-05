import sys,unittest,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import traincraft,events,coliseum,fleet,shop
class FleetEraTests(unittest.TestCase):
 def test_marquee_uses_exact_supplied_squad_before_owned_era_selection(self):
  entry=events.ENTRY['EVENTS:MARQUEE:MOROFF_L80:4:TIER01']
  result=decode(events.event_squad({},entry,4));cells=[decode(c) for c in result[1]]
  self.assertEqual([text(c,1) for c in cells],['SAWGERRERA:SEVEN_STAR:0','MOROFF:SEVEN_STAR:1','EDRIOTWOTUBES:SEVEN_STAR:2'])
  self.assertTrue(all(first(c,19)==135 for c in cells));self.assertEqual(first(result,4),4)
 def test_ship_promotion_checks_blueprint_use_and_ship_currency_debit(self):
  base=next(iter(fleet.SHIPS))
  class Session:
   calls=[];promoted=False
   def account(self):
    self._initial={5:[field(1,field(1,'owned')+field(2,base+':TWO_STAR')+field(8,3 if self.promoted else 2))+field(5,field(1,'shards')+field(2,0 if self.promoted else 10))]}
    return dict(level=85,serverTime=1,roster=[dict(definition=base)],currencies=[dict(type=19,quantity=100)])
   def rpc(self,service,method,payload):self.calls.append(method);self.promoted=True;return {}
  row=dict(kind='star',target=3,credits=0,materials=[dict(id='shards',quantity=10)],equipment=[])
  s=Session()
  with patch.object(fleet,'blueprints',return_value=[]),patch.object(fleet.unlocks,'unlock_quote',return_value={'units':[]}),patch.object(fleet.traincraft,'promotion',return_value=row):
   _,r=fleet.run(s,dict(shipCreditLimit=0,maxUpgrades=1),lambda _:None)
  self.assertEqual(s.calls,['PromoteUnit']);self.assertEqual(r['shipCreditsSpent'],0);self.assertIsNone(r['error']);self.assertEqual(r['results'][0]['status'],'upgraded')
 def test_ship_training_uses_ship_material_and_multiplier(self):
  base=next(b for b,t in traincraft.DATA['unitXpTables'].items() if t=='standard-ship-xp-table')
  quote=traincraft.training(decode(field(9,1)),base,85,{'ship-xp-mat-one-star':1,'xp-mat-seven-star':100})
  self.assertEqual(quote['materials'],[dict(id='ship-xp-mat-one-star',quantity=1)]);self.assertEqual(quote['credits'],285)
 def test_blueprint_scope_skips_characters_and_seven_star_ships(self):
  base=next(iter(fleet.SHIPS));rows=[dict(kind='shipment',iconType=7,iconId='unitshard_'+base),dict(kind='shipment',iconType=7,iconId='unitshard_MOROFF')]
  with patch.object(shop,'offers',return_value=rows):
   self.assertEqual(len(fleet.blueprints({},dict(roster=[]))),1)
   self.assertEqual(fleet.blueprints({},dict(roster=[dict(definition=base,stars=7)])),[])
 def test_era_requires_owned_featured_unit_and_unexpired_loans(self):
  from activities import ERAS
  era=dict(units=['MOROFF'],loaned=[dict(id='BAZEMALBUS',expireTime=str(int((time.time()+1000)*1000)))])
  initial={84:[field(1,'test')],5:[field(1,field(1,'owned')+field(2,'MOROFF:THREE_STAR')+field(8,3)+field(9,1))]}
  entry=dict(requirements=[dict(eraExclusive=True,minimumOwnedUnitQuantity=1,minimumRequiredUnitQuantity=2,maximumAllowedUnitQuantity=2,mandatoryRosterUnit=[dict(id='MOROFF',slot=0)])])
  with patch.dict(ERAS,{'test':era}):
   squad=events.era_squad(initial,entry,4);self.assertEqual(len(decode(squad)[1]),2)
   self.assertEqual(text(decode(decode(squad)[1][1]),1),'BAZEMALBUS:LOANED')
   self.assertIsNone(events.era_squad({84:initial[84],5:[b'']},entry,4))
   era['loaned'][0]['expireTime']='1';self.assertIsNone(events.era_squad(initial,entry,4))
 def test_coliseum_episode_runs_even_when_daily_claimed(self):
  q=dict(claimed=False,progressComplete=False,description='Complete 3 Coliseum battles',tasks=[])
  with patch.object(coliseum,'overview',return_value=[q]):self.assertTrue(coliseum.needed({},dict(serverTime=1,dailies=[dict(description='Coliseum',claimed=True)])))
 def test_coliseum_stops_if_no_quest_counter_advances(self):
  class Session:
   _initial={};calls=[]
   def account(self):return dict(serverTime=1)
   def rpc(self,service,method,payload):self.calls.append(method);return {1:[field(10,1)]} if method=='BattleStart' else {}
  session=Session()
  with patch.object(coliseum,'needed',return_value=True),patch.object(coliseum,'coliseum_plan',return_value=b'x'):
   _,r=coliseum.run(session,dict(maxBattles=10),lambda _:None)
  self.assertEqual(session.calls,['BattleStart','BattleFinish']);self.assertEqual(r['results'][0]['status'],'no quest progress')
if __name__=='__main__':unittest.main()
