"""Shared Smart routines handle changing reward events on arbitrary alt IDs."""
import unittest
from unittest.mock import patch
from test_smart_two_snapshots import MixedFixture,KEY,nodes
from test_mod_farming import Session as ModSession
from protocol import field,decode,first
import smart,smart_snapshot as local,account_updates,farming

SCOPED=dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,
            crystalLimit=0,autoEnergyRefills=False,autoResources=False,autoUpgrades=False)

class ResourceServer(MixedFixture):
 def __init__(self,code):
  self.code=code;self.multiplier=1;self.materials=0;super().__init__()
 def player(self):
  p=decode(super().player());p[19]=[int(self.code)];return local.encode(p)
 def initial(self):
  initial=super().initial();initial[5][0]+=field(5,field(1,'mat')+field(2,self.materials));return initial
 def rpc(self,service,method,payload=b''):
  result=super().rpc(service,method,payload)
  if method=='RedeemGrindTicketsMulti':
   count=first(decode(first(decode(payload),1,b'')),2)
   delta=decode(result[2][0]);credit=decode(first(delta,1,b''));factor=self.multiplier
   for tag in (1,13):
    item=decode(credit[tag][0]);amount=first(item,2)
    item[2]=[amount*factor];item[3]=[amount*(factor-1)];credit[tag]=[local.encode(item)]
   self.credits+=10*count*(factor-1);self.gear+=count*(factor-1)
   self.materials+=2*count*factor
   credit[4]=[field(1,'mat')+field(2,2*count*factor)+field(3,2*count*(factor-1))]
   delta[1]=[local.encode(credit)];result[2]=[local.encode(delta)]
  return result

class AccountMods(ModSession):
 def __init__(self,code):self.code=code;super().__init__(energy=40)
 def account(self):
  p=super().account();p['allyCode']=self.code;return p

class BonusRewardsEveryRun(unittest.TestCase):
 def test_resource_bonuses_apply_automatically_to_all_alts_on_repeated_smart_runs(self):
  mission=dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='every-alt-bonus-test'),patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:mission}):
   for index in range(11):
    session=ResourceServer(str(100000001+index));total=0
    for factor in (1,2,3,1):
     with self.subTest(alt=index,multiplier=factor):
      session.multiplier=factor;session.stored[1]=600;session.tickets=200
      p,r=smart.run(session,dict(SCOPED,steps=['farming'],autoFarming=True,farmNode=KEY),lambda _:None)
      total+=1000*factor
      self.assertIsNone(r['error'],r);self.assertFalse(r.get('stageFailures'));self.assertFalse(r.get('reconciliationIssues'))
      self.assertEqual(p['allyCode'],session.code);self.assertEqual(r['crystalsSpent'],0)
      wallet=next(c for c in p['currencies'] if c['type']==1)
      self.assertEqual((wallet['quantity'],wallet['bonus']),(total,0))
      reward=next(x for x in r['rewards'] if x['category']=='Currencies' and str(x['id'])=='1')
      self.assertEqual((reward['quantity'],reward['bonus']),(1000*factor,1000*(factor-1)))
      held=decode(session._initial[5][0]);material=decode(held[5][0]);gear=decode(held[10][0])
      self.assertEqual((first(material,2),first(material,3)),(session.materials,0))
      self.assertEqual((first(gear,2),first(gear,3)),(session.gear,0))
 def test_mod_drop_changes_are_automatic_for_all_alts_and_return_to_normal(self):
  for index in range(11):
   session=AccountMods(str(200000001+index));total=0
   for factor in (1,2,3,1):
    with self.subTest(alt=index,multiplier=factor):
     session.drops=factor;session.energy=40;session.tickets=100;session.update()
     p,r=smart.run(session,dict(SCOPED,steps=['mods'],autoFarming=False),lambda _:None)
     self.assertIsNone(r['error'],r);self.assertFalse(r.get('stageFailures'))
     self.assertEqual(p['allyCode'],session.code);self.assertEqual(r['crystalsSpent'],0)
     result=r['details']['Five-dot mod farming'];self.assertEqual(result['sims'],4)
     self.assertEqual(sum(x['quantity'] for x in result['rewards'] if x['category']=='Mods'),4*factor)
     total+=4*factor;self.assertEqual(len(session.owned),total)

if __name__=='__main__':unittest.main()
