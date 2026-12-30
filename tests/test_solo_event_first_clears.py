"""Previously omitted solo event families use the guarded saved-clear route."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text,first
import events,event_first_clears as clears,journeys
from test_event_first_clears import Account,identifier,SQUAD

DROID='EVENTS:SCHEDULED:NODE_EVENT_TRAINING_DROID_SMUGGLING:4:DIFF01'
CAPITAL='SHIP_EVENTS:FLEET:FC01ACKBAR_SHP:4:DIFF01'
MASTERY='EVENTS:SHIP:CAPSHIP_7STAR_MACE:4:TIER01'

def fixture(key):
 account=Account();parent=identifier(key)[:-len(field(5,key.split(':')[-1]))]
 account._initial[62]=[field(1,identifier(key))+field(2,3)]
 account.native_events={1:[field(1,'solo-event')+field(12,2)+field(10,field(1,'solo-instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))]}
 return account

class SoloEvents(unittest.TestCase):
 def test_scheduled_capital_upgrade_and_mastery_save_three_stars(self):
  for key in (DROID,CAPITAL,MASTERY):
   with self.subTest(key=key),patch.object(events,'event_squad',return_value=SQUAD):
    account=fixture(key);_,result=clears.run(account,lambda _:None)
    self.assertIsNone(result['error']);self.assertEqual(result['battlesStarted'],1)
    self.assertEqual(result['results'][0]['serverProgressAfter'],7)
    self.assertEqual(result['crystalsSpent'],0)
    request=decode(next(p for m,p in account.calls if m=='BattleStart'))
    self.assertEqual(text(request,5),'solo-event');self.assertEqual(text(request,6),'solo-instance')
    self.assertEqual(first(request,4),SQUAD)
 def test_shared_daily_limit_and_missing_squad_prevent_entry(self):
  for reason in ('cap','squad'):
   account=fixture(DROID)
   if reason=='cap':account._initial[33]=[field(1,events.MISSIONS[DROID]['cap'])+field(2,100)+field(4,1700001000000)+field(5,1)]
   with self.subTest(reason=reason),patch.object(events,'event_squad',return_value=None if reason=='squad' else SQUAD):
    _,result=clears.run(account,lambda _:None)
    self.assertEqual(result['battlesStarted'],0)
 def test_scheduled_metadata_costs_and_journey_exclusion_remain_required(self):
  self.assertTrue(clears._supported(DROID))
  with patch.dict(events.SIM_TIERS,{},clear=True):self.assertFalse(clears._supported(DROID))
  with patch.object(journeys,'TIERS',journeys.TIERS|{DROID}):self.assertFalse(clears._supported(DROID))
  for override in ({'cost':[{'type':8}]},{'conditionalCost':True}):
   with patch.dict(events.MISSIONS,{DROID:dict(events.MISSIONS[DROID],**override)}):self.assertFalse(clears._supported(DROID))
 def test_unsaved_solo_result_is_durable_and_not_replayed(self):
  account=fixture(DROID);account.advance=False
  with patch.object(events,'event_squad',return_value=SQUAD):
   _,first_run=clears.run(account,lambda _:None);_,second=clears.run(account,lambda _:None)
  self.assertIn('not saved',first_run['error']);self.assertIn('no repeat',second['error'])
  self.assertEqual(sum(m=='BattleStart' for m,p in account.calls),1)
 def test_public_preview_directs_supported_solo_events_to_smart(self):
  for key in (DROID,CAPITAL,MASTERY):
   shown=events.public_events([dict(event='solo',mode='win',costs=[],identifier=identifier(key),squad=SQUAD)])[0]
   self.assertIn('Smart Complete',shown['reason'])
   self.assertNotIn('identifier',shown);self.assertNotIn('squad',shown)
 def test_catalogued_legacy_tiers_save_stars_with_explicit_native_gates(self):
  for key in ('EVENTS:LEGENDARY:PIECES_AND_PLANS:4:TIER02','EVENTS:PROGRESSION:GRANDMASTERS_TRAINING:4:DIFF01','EVENTS:JOURNEY:HEROJOURNEY_SCAVENGERREY:4:TIER01'):
   with self.subTest(key=key),patch.object(events,'event_squad',return_value=SQUAD),patch.object(journeys,'gate',return_value=None):
    account=fixture(key);_,result=clears.run(account,lambda _:None)
    self.assertIsNone(result['error']);self.assertEqual(result['battlesStarted'],1)
    self.assertEqual(result['results'][0]['serverProgressAfter'],7)
 def test_legacy_claimed_prerequisites_and_preview_gates_prevent_entry(self):
  key='EVENTS:LEGENDARY:PIECES_AND_PLANS:4:TIER02'
  account=fixture(key)
  with patch.object(events,'event_squad',return_value=SQUAD),patch.object(journeys,'gate',return_value='Complete and claim prerequisite'):
   # The generated gate is confirmed by native tier state, but the explicit
   # activation gate still has to pass independently.
   _,result=clears.run(account,lambda _:None)
   self.assertEqual(result['battlesStarted'],0)
  guide,tier=clears._legacy_tier(key)
  with patch.dict(guide,preview=True),patch.object(events,'event_squad',return_value=SQUAD):
   _,result=clears.run(fixture(key),lambda _:None)
   self.assertEqual(result['battlesStarted'],0)
 def test_epic_galactic_and_uncatalogued_legacy_encounters_stay_excluded(self):
  for key in ('EVENTS:EPIC:STAR_FORGE_SHOWDOWN:4:TIER01','EVENTS:GALACTIC:CAMPAIGN_EVENT_LEIAORGANA_GALACTICLEGEND:4:TIER01','EVENTS:LEGENDARY:UNKNOWN:4:TIER01'):
   self.assertFalse(clears._supported(key),key)
 def test_legacy_event_squads_exclude_active_era_units_and_keep_real_shortfalls(self):
  import activities
  key='EVENTS:PROGRESSION:EMPERORS_END:4:DIFF01'
  units={b:dict(type=1,categories=['affiliation_rebels',('release_era_live' if b=='ERA_REBEL' else 'release_era_00_legacy')]) for b in ['ERA_REBEL',*['LEGACY'+str(i) for i in range(5)]]}
  for count in (4,5):
   account=fixture(key);bases=['ERA_REBEL',*['LEGACY'+str(i) for i in range(count)]]
   account._initial[84]=[field(1,'live-era')]
   account._initial[5]=[b''.join(field(1,field(1,b)+field(2,b+':ONE_STAR')+field(8,1)+field(9,99 if b=='ERA_REBEL' else 1)+field(19,1)) for b in bases)]
   with self.subTest(legacy=count),patch.dict(activities.ERAS,{'live-era':dict(units=['ERA_REBEL'])}),patch.dict(events.UNITS,units):
    row=events.event_plan(account._initial,account.native_events,account.profile)[0]
   if count==4:
    self.assertNotIn('identifier',row)
    self.assertTrue(any('4/5' in r['requirement'] for r in row['requirements']))
   else:
    selected=[text(decode(c),2).split(':')[0] for c in decode(row['squad']).get(1,[])]
    self.assertEqual(len(selected),5);self.assertNotIn('ERA_REBEL',selected)

if __name__=='__main__':unittest.main()
