import sys,unittest,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import territory

class Session:
 def __init__(self):
  self._initial={5:[field(1,field(1,'u1')+field(2,'BADBATCHECHO:SEVEN_STAR')+field(8,7)+field(9,85))]};self.calls=[]
 def rpc(self,*args):self.calls.append(args);return {}

def fake_scan(session,avoid=False,available=True):
 units=[dict(id='u1',base='BADBATCHECHO',name='Echo',type=1,alignment=2,level=85,stars=7)]
 zone=dict(id='zone',name='Target',available=available and not avoid,reason='Guild officers marked this zone to avoid' if avoid else 'Not open',command='Avoid' if avoid else 'Priority',message='Deploy here',state=2,score=0,combat=1,unitType=1,alignment=2)
 meta=dict(combat=1,unitType=1,alignment=2,rules={},maxUnits=100);rawzones=[field(5,field(1,'zone')+field(6,3 if avoid else 2))]
 session._territory_scan={'map':({},dict(zones={'zone':meta}),set(),'tb',rawzones)}
 return {},[dict(id='map',name='Guild battle',mode='tb',round=1,zones=[zone],units=units)]

class TerritoryTests(unittest.TestCase):
 def test_player_below_native_tb_unlock_level_is_skipped_without_deployment(self):
  s=Session()
  with patch.object(territory,'scan',return_value=({'level':40},fake_scan(s)[1])):
   _,r=territory.auto_deploy_tb(s,{},lambda _:None)
  self.assertIsNone(r['error']);self.assertIn('level 65',r['results'][0]['reason']);self.assertFalse(s.calls)
 def test_parent_map_alignment_filters_neutral_zone_without_deployment(self):
  s=Session();s._initial[5][0]+=field(1,field(1,'dark')+field(2,'VADER:SEVEN_STAR')+field(8,7)+field(9,85))
  profile,maps=fake_scan(s);maps[0]['units'].append(dict(id='dark',base='VADER',type=1,alignment=3))
  raw,definition,used,mode,zones=s._territory_scan['map'];definition['alignment']=2;definition['zones']['zone']['alignment']=1
  _,plan,request=territory.build_plan(s,dict(mapId='map',zoneId='zone',allAvailable=True),snapshot=(profile,maps))
  self.assertEqual([u['id'] for u in plan['units']],['u1'])
  with self.assertRaises(ValueError):territory.build_plan(s,dict(mapId='map',zoneId='zone',unitIds=['dark']),snapshot=(profile,maps))
  self.assertFalse(s.calls)
 def test_native_map_alignments_preserve_light_dark_and_mixed_tb(self):
  self.assertEqual([territory.DATA['tb'][k]['alignment'] for k in ('t01D','t02D','t05D')],[2,3,1])
  with self.assertRaises(ValueError):territory.zone_alignment({'alignment':2},{'alignment':3})
 def test_active_era_units_are_not_submitted_for_legacy_tb(self):
  s=Session();s._initial[84]=[field(1,'ERA11_ROGUEONE')]
  s._initial[5][0]+=field(1,field(1,'era')+field(2,'GENERALMERRICK:THREE_STAR')+field(8,3)+field(9,15))
  profile,maps=fake_scan(s);maps[0]['units'].append(dict(id='era',base='GENERALMERRICK',type=1,alignment=2,level=15,stars=3))
  _,plan,_=territory.build_plan(s,dict(mapId='map',zoneId='zone',allAvailable=True),snapshot=(profile,maps))
  self.assertEqual([r['id'] for r in plan['units']],['u1'])
  with self.assertRaises(ValueError):territory.build_plan(s,dict(mapId='map',zoneId='zone',unitIds=['era']),snapshot=(profile,maps))
  self.assertFalse(s.calls)
 def test_no_order_fleet_and_character_targets_are_both_deployed(self):
  s=Session();s._initial[5][0]+=field(1,field(1,'ship')+field(2,'SITHINFILTRATOR:SEVEN_STAR')+field(8,7)+field(9,85))
  def scan(session,modes):
   profile,maps=fake_scan(session);m=maps[0];m['zones'][0]['command']='No order';m['zones'].append(dict(m['zones'][0],id='other'))
   m['zones'].append(dict(m['zones'][0],id='fleet',combat=2,unitType=2,alignment=1))
   m['units'].append(dict(id='ship',base='SITHINFILTRATOR',name='Scimitar',type=2,alignment=3,level=85,stars=7))
   raw,definition,used,mode,zones=session._territory_scan['map'];definition['zones']['fleet']=dict(combat=2,unitType=2,alignment=1,rules={},maxUnits=100);zones.append(field(5,field(1,'fleet')+field(6,1)))
   definition['zones']['other']=dict(definition['zones']['zone']);zones.append(field(5,field(1,'other')+field(6,1)))
   assigned={text(decode(v),1):text(decode(args[2]),2) for args in session.calls for v in decode(args[2]).get(4,[])}
   m['units']=[u for u in m['units'] if u['id'] not in assigned]
   if assigned:raw={8:[b''.join(field(2,field(1,id)+field(2,zone)) for id,zone in assigned.items())]}
   session._territory_scan['map']=(raw,definition,used,mode,zones);return profile,maps
  with patch.object(territory,'scan',side_effect=scan):_,result=territory.auto_deploy_tb(s,{},lambda _:None)
  self.assertEqual(len(s.calls),2);self.assertEqual({text(decode(args[2]),2) for args in s.calls},{'fleet','other'})
  self.assertTrue(all(r['status']=='deployed' for r in result['results']))

 def test_auto_tb_deploys_once_and_verifies_the_native_unit_assignment(self):
  for confirmed in (True,False):
   s=Session()
   def scan(session,modes):
    self.assertEqual(modes,('tb',));profile,maps=fake_scan(session)
    if session.calls and confirmed:
     raw,definition,used,mode,zones=session._territory_scan['map'];raw={8:[field(2,field(1,'u1')+field(2,'zone'))]}
     session._territory_scan['map']=(raw,definition,{'u1'},mode,zones);maps[0]['units']=[]
    return profile,maps
   with self.subTest(confirmed=confirmed),patch.object(territory,'scan',side_effect=scan):
    _,result=territory.auto_deploy_tb(s,{},lambda _:None)
   self.assertEqual(len(s.calls),1);self.assertEqual(s.calls[0][:2],('TerritoryRpc','DeployUnits'))
   request=decode(s.calls[0][2]);self.assertEqual(first(request,5),9);self.assertEqual(first(request,7),2)
   self.assertEqual(result['results'][0]['status'],'deployed' if confirmed else 'unverified');self.assertEqual(bool(result['error']),not confirmed)

 def test_auto_tb_skips_closed_or_avoided_targets_without_writing(self):
  for options in (dict(available=False),dict(avoid=True)):
   s=Session()
   def scan(session,modes):
    return fake_scan(session,**options)
   with self.subTest(options=options),patch.object(territory,'scan',side_effect=scan):_,result=territory.auto_deploy_tb(s,{},lambda _:None)
   self.assertFalse(s.calls);self.assertIsNone(result['error']);self.assertIn(result['results'][0]['status'],('blocked','skipped'))

 def test_no_order_fallback_prefers_scoring_zone_but_officer_priority_wins(self):
  for priority,expected in ((False,'zone'),(True,'other')):
   s=Session()
   def scan(session,modes):
    profile,maps=fake_scan(session);m=maps[0];m['zones'][0].update(command='No order',score=100)
    m['zones'].append(dict(m['zones'][0],id='other',score=0,command='Priority' if priority else 'No order'))
    raw,definition,used,mode,zones=session._territory_scan['map'];definition['zones']['other']=dict(definition['zones']['zone']);zones[:]=[field(5,field(1,'zone')+field(6,1)),field(5,field(1,'other')+field(6,2 if priority else 1))]
    if session.calls:
     raw={8:[field(2,field(1,'u1')+field(2,expected))]};m['units']=[]
    session._territory_scan['map']=(raw,definition,used,mode,zones);return profile,maps
   with self.subTest(priority=priority),patch.object(territory,'scan',side_effect=scan):_,r=territory.auto_deploy_tb(s,{},lambda _:None)
   self.assertEqual(len(s.calls),1);self.assertEqual(text(decode(s.calls[0][2]),2),expected);self.assertIsNone(r['error'])

 def test_war_preview_encodes_defensive_squad_and_user_selected_leader(self):
  s=Session()
  def scan(session):
   profile,maps=fake_scan(session);m=maps[0];m['mode']='tw';m['zones'][0]['alignment']=1
   raw,definition,used,_,zones=session._territory_scan['map'];definition['zones']['zone']['rules']=dict(minimumRequiredUnitQuantity=1,maximumAllowedUnitQuantity=5)
   session._territory_scan['map']=(raw,definition,used,'tw',[field(1,field(1,'zone')+field(6,2))])
   return profile,maps
  with patch.object(territory,'scan',side_effect=scan):_,plan,request=territory.build_plan(s,dict(mapId='map',zoneId='zone',unitIds=['u1']))
  request=decode(request);self.assertEqual(first(request,5),8);self.assertNotIn(4,request)
  squad=decode(first(request,6));self.assertEqual(first(squad,4),54);unit=decode(first(squad,1));self.assertEqual(text(unit,1),'u1');self.assertEqual(first(unit,12),2)
 def test_preview_encodes_selected_target_and_guild_command_without_deploying(self):
  s=Session()
  with patch.object(territory,'scan',side_effect=fake_scan):_,r=territory.execute(s,dict(mapId='map',zoneId='zone',allAvailable=True),lambda _:None,'preview')
  request=decode(s._territory_plan['request']);self.assertEqual(text(request,1),'map');self.assertEqual(first(request,5),9);self.assertEqual(first(request,7),2)
  self.assertEqual(text(decode(first(request,4)),1),'u1');self.assertEqual(r['plan']['count'],1);self.assertFalse(s.calls)
 def test_avoid_orders_and_closed_phases_block_preview(self):
  for options in (dict(avoid=True),dict(available=False)):
   s=Session()
   with patch.object(territory,'scan',side_effect=lambda session:fake_scan(session,**options)):
    with self.assertRaises(ValueError):territory.build_plan(s,dict(mapId='map',zoneId='zone',allAvailable=True))
   self.assertFalse(s.calls)
 def test_changed_preview_is_not_committed(self):
  s=Session()
  with patch.object(territory,'scan',side_effect=fake_scan):_,r=territory.execute(s,dict(mapId='map',zoneId='zone',allAvailable=True),lambda _:None,'preview')
  with patch.object(territory,'scan',side_effect=lambda session:fake_scan(session,avoid=True)):
   with self.assertRaises(ValueError):territory.execute(s,dict(token=r['token']),lambda _:None,'deploy')
  self.assertFalse(s.calls)
 def test_expired_preview_cannot_deploy(self):
  s=Session();s._territory_plan=dict(token='expired',expires=time.time()-1)
  with self.assertRaises(ValueError):territory.execute(s,dict(token='expired'),lambda _:None,'deploy')
  self.assertFalse(s.calls)
 def test_light_side_alignment_comes_from_actual_unit_categories(self):
  self.assertEqual(territory.alignment(territory.UNITS['BADBATCHECHO']),2)

if __name__=='__main__':unittest.main()
