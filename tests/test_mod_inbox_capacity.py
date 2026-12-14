"""Full mod storage must not cause free reward claims or overbooked batches."""
import sys,unittest,importlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import inbox,free_rewards,modmanage

def mod(id):return field(1,id)+field(2,'fixture-definition')+field(4,1)
def mail(id,*mods,currency=False):
 raw=field(1,id)+field(3,id)+field(8,1)
 if currency:raw+=field(7,field(1,'GRIND')+field(2,3)+field(4,10))
 return raw+b''.join(field(20,mod(id)) for id in mods)
def initial(stored,*messages):
 return {5:[b''.join(field(13,mod('stored-'+str(i))) for i in range(stored))],16:[b''.join(field(1,m) for m in messages)]}

class ModInboxCapacityTests(unittest.TestCase):
 def test_full_storage_blocks_mod_mail_but_keeps_other_free_rewards(self):
  state=initial(500,mail('mods','new-mod'),mail('credits',currency=True))
  rows={r['id']:r for r in inbox.messages(state,100)}
  self.assertFalse(rows['mods']['claimable']);self.assertTrue(rows['mods']['storageBlocked'])
  self.assertIn('storage',rows['mods']['claimBlocked'])
  self.assertTrue(rows['credits']['claimable'])
  self.assertEqual([r['key'] for r in free_rewards.plan(state,100)],['inbox:credits'])
  self.assertEqual(len(modmanage.mail_mods(state,dict(serverTime=100))),1)

 def test_mail_batch_reserves_capacity_before_any_claim_is_sent(self):
  state=initial(497,mail('first','a','b'),mail('second','c','d'),mail('third','e'))
  rows=inbox.messages(state,100)
  self.assertEqual([r['id'] for r in rows if r['claimable']],['first','third'])
  self.assertEqual([r['key'] for r in free_rewards.plan(state,100)],['inbox:first','inbox:third'])
  state[5][0]+=field(13,mod('a'))+field(13,mod('b'))+field(13,mod('e'))
  state[16]=[field(1,mail('second','c','d'))]
  self.assertEqual(free_rewards.plan(state,100),[])

 def test_equipped_mods_do_not_consume_storage_capacity(self):
  state=initial(0,mail('mods','new-mod'))
  state[5][0]+=field(1,field(1,'unit')+b''.join(field(21,mod(str(i))) for i in range(500)))
  self.assertEqual(inbox.mod_slots(state),500)
  self.assertTrue(inbox.messages(state,100)[0]['claimable'])

 def test_full_storage_sends_no_inbox_claim(self):
  state=initial(500,mail('mods','new-mod'))
  class Session:
   def account(self):return dict(inbox=inbox.messages(state,100))
   def rpc(self,*args):raise AssertionError('Full mod storage must not be claimed')
  _,result=inbox.claim_all(Session())
  self.assertIsNone(result['error']);self.assertEqual(result['attempted'],0)

 def test_idle_free_rewards_reload_refreshes_inbox_capacity_planner(self):
  state=initial(500,mail('mods','new-mod'))
  with patch.object(inbox,'messages',return_value=[]):
   importlib.reload(free_rewards)
   rows=free_rewards.messages(state,100)
   self.assertEqual(len(rows),1);self.assertTrue(rows[0]['storageBlocked'])
  importlib.reload(free_rewards)

if __name__=='__main__':unittest.main()
