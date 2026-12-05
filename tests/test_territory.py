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
