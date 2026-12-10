import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import modmanage as mm
from protocol import field,decode,first,text

def mod(id,definition='low',locked=0):
 return field(1,id)+field(2,definition)+field(4,1)+field(5,1)+field(9,field(1,1)+field(2,100))+field(11,locked)

class Session:
 def __init__(self,wrong=None):self.mods={'low':mod('low'),'good':mod('good','good'),'locked':mod('locked','low',1)};self.equipped={};self.mail={'mail':mod('mail-mod','good')};self.credits=1000;self.calls=[];self.wrong=wrong;self.update()
 def update(self):
  unit=field(1,'unit')+field(2,'A:SEVEN_STAR')+field(9,85)+field(19,13)+b''.join(field(21,m) for m in self.equipped.values())
  messages=b''.join(field(1,field(1,id)+field(3,'Earned Mod')+field(8,1)+field(7,field(2,15)+field(4,1)+field(5,1)+field(7,m))) for id,m in self.mail.items())
  self._initial={5:[field(1,unit)+b''.join(field(13,m) for m in self.mods.values())],16:[messages]}
 def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=50)],level=85,roster=[])
 def rpc(self,service,method,payload):
  p=decode(payload);self.calls.append((service,method))
  if method=='SellMod':
   for id in p[1]:self.mods.pop(id.decode())
   self.credits+=99 if self.wrong=='credits' else 100
  elif method=='UpdateInbox':
   m=self.mail.pop(text(p,1))
   if self.wrong!='delivery':self.mods[text(decode(m),1)]=m
  elif method=='UpdateMods':
   assert text(p,1)=='unit';assert 3 not in p
   for id in p[2]:self.equipped[id.decode()]=self.mods.pop(id.decode())
  else:raise AssertionError(method)
  self.update();return {}

class ManagementTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.dict(mm.modfarm.DATA,dict(definitions={'low':dict(rarity=4,slot=2,setId='1'),'good':dict(rarity=5,slot=2,setId='4')})))
  self.stack.enter_context(patch.object(mm.objectives,'upgrade_targets',return_value=[]))
  self.stack.enter_context(patch.dict(mm.UNITS,{'A':dict(type=1)}))
 def test_sale_preserves_locked_equipped_five_dot_and_unknown_mods(self):
  s=Session();s.mods['unknown']=mod('unknown','unknown');s.equipped['on-unit']=mod('on-unit');s.update()
  _,r=mm.run(s,dict(equip=False,claim=False),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(r['sold'],1);self.assertEqual(set(s.mods),{'good','locked','unknown'});self.assertIn('on-unit',s.equipped)
 def test_native_embedded_mod_mail_is_delivered_after_room_is_made(self):
  s=Session();self.assertEqual(mm.inbox.messages(s._initial,1)[0]['mods'],1);_,r=mm.run(s,dict(equip=False),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual((r['sold'],r['mailClaimed'],r['creditsGained']),(1,1,100));self.assertIn('mail-mod',s.mods);self.assertFalse(s.mail)
 def test_sale_cost_mismatch_stops_before_claims(self):
  s=Session('credits');_,r=mm.run(s,dict(equip=False),lambda _:None)
  self.assertIn('did not match',r['error']);self.assertEqual(s.calls,[('StatModRpc','SellMod')]);self.assertIn('mail',s.mail)
 def test_unknown_delivery_never_retries(self):
  s=Session('delivery');_,r=mm.run(s,dict(equip=False,sell=False),lambda _:None)
  self.assertIn('could not be confirmed',r['error']);self.assertEqual(s.calls,[('PlayerRpc','UpdateInbox')])
 def test_mail_waits_when_storage_is_full(self):
  s=Session()
  with patch.object(mm,'STORAGE',3):_,r=mm.run(s,dict(equip=False,sell=False),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['remainingModMail'],1)
 def test_mail_claims_share_one_verification_snapshot_per_batch(self):
  s=Session();s.mail={'one':mod('one','good'),'two':mod('two','good'),'three':mod('three','good')};s.update()
  with patch.object(s,'account',wraps=s.account) as read:_,r=mm.run(s,dict(sell=False,equip=False),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(r['mailClaimed'],3);self.assertEqual(read.call_count,2)
 def test_equipping_fills_empty_slots_and_does_not_remove_existing_mods(self):
  s=Session();s.equipped['existing']=mod('existing','unknown');s.update()
  self.assertIsNone(mm.equip_quote(s._initial,s.account())) # unknown occupied metadata is not guessed
  s.equipped={};s.update()
  with patch.object(mm,'stats',return_value={5:mm.Decimal(5)}):
   _,r=mm.run(s,dict(sell=False,claim=False),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(r['modsEquipped'],1);self.assertIn('good',s.equipped);self.assertEqual(s.credits,1000)
 def test_unrevealed_five_dot_mods_are_not_mistaken_for_junk(self):
  s=Session();self.assertIsNone(mm.equip_quote(s._initial,s.account()));self.assertEqual([r['id'] for r in mm.sell_quote(s._initial)],['low'])
 def test_invalid_options_do_not_read_account(self):
  for p in (dict(maxSold=True),dict(maxClaims=-1),dict(crystalLimit=1),dict(equip='yes')):
   with self.assertRaises(ValueError):mm.run(None,p,lambda _:None)

if __name__=='__main__':unittest.main()
