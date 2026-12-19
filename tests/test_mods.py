import unittest,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import mods

def stat(kind,value,rolls=1):
 value=value/100 if kind in mods.PERCENT else value
 return field(2,field(3,kind)+field(6,round(value*100000000)))+field(4,rolls)
def raw(id='a',definition='154',level=15,tier=5,locked=False,secondary=None,primary=42):
 secondary=secondary or [(41,20),(42,5),(17,1),(53,1)]
 return field(1,id)+field(2,definition)+field(4,level)+field(5,tier)+field(11,int(locked))+field(9,field(1,1)+field(2,9500))+field(12,stat(primary,30))+b''.join(field(13,stat(k,v)) for k,v in secondary)
def initial(items,equipped=None):
 inv=b''.join(field(13,m) for m in items)
 if equipped:inv+=field(1,field(2,'UNIT')+field(21,equipped))
 from protocol import decode
 return decode(field(5,inv))
class Fake:
 def __init__(self,items):self._initial=initial(items);self.calls=[];self.keep=False;self.fail=False
 def account(self):return {'allyCode':'123','serverTime':time.time()}
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if self.fail:raise RuntimeError('timeout')
  if not self.keep:self._initial=initial([])

class ModTests(unittest.TestCase):
 def assess(self,**kwargs):return mods.assess(mods.parse(raw(**kwargs)),mods.DEFAULTS)
 def test_wire_fields_and_scaling(self):
  m=mods.parse(raw(secondary=[(5,15),(48,3.5),(55,2),(28,450)]))
  self.assertEqual(m['slot'],'Triangle');self.assertEqual(m['dots'],5)
  self.assertEqual(m['secondary'][0]['value'],15);self.assertEqual(m['secondary'][1]['value'],3.5)
  self.assertEqual(m['sellCredits'],9500)
 def test_hard_protection(self):
  for kw in ({'level':1},{'locked':True},{'definition':'164'},{'definition':'unknown'},{'secondary':[(5,1)]}):self.assertEqual(self.assess(**kw)['status'],'protected')
  m=mods.parse(raw(),'UNIT');self.assertEqual(mods.assess(m,mods.DEFAULTS)['status'],'protected')
 def test_speed_and_slicing_potential(self):
  for speed,tier in ((10,5),(3,3)):
   self.assertEqual(self.assess(tier=tier,secondary=[(5,speed),(41,20),(42,5),(53,1)])['status'],'keep')
 def test_roles_and_niche_primaries(self):
  for kw in ({'definition':'254','secondary':[(41,20),(48,1),(42,5),(53,1)]},{'primary':16},{'definition':'152'},{'definition':'854','secondary':[(18,1),(41,10),(53,1),(5,1)]}):self.assertEqual(self.assess(**kw)['status'],'keep')
 def test_weak_finished_mod_is_candidate(self):
  self.assertEqual(self.assess(definition='454')['status'],'candidate')
 def test_preview_never_sells_and_includes_equipped(self):
  s=Fake([raw(definition='454')]);s._initial=initial([raw(definition='454')],raw(id='eq'))
  _,p=mods.preview(s,{},lambda x:None)
  self.assertEqual(p['candidateCount'],1);self.assertEqual(len(p['mods']),2);self.assertFalse(s.calls)
 def plan(self):
  s=Fake([raw(definition='454')]);_,p=mods.preview(s,{},lambda x:None)
  return s,{'ids':['a'],'token':p['token'],'confirm':'SELL REVIEWED MODS'}
 def test_confirmation_selection_and_expiry(self):
  for change in ({'confirm':''},{'ids':['unknown']},{'ids':['a','a']},{'token':'bad'}):
   s,p=self.plan();p.update(change)
   with self.assertRaises(ValueError):mods.sell(s,p,lambda x:None)
   self.assertFalse(s.calls)
  s,p=self.plan();s._mod_preview['expires']=0
  with self.assertRaises(ValueError):mods.sell(s,p,lambda x:None)
 def test_lock_or_inventory_change_aborts(self):
  s,p=self.plan();s._initial=initial([raw(definition='454',locked=True)])
  with self.assertRaises(ValueError):mods.sell(s,p,lambda x:None)
  self.assertFalse(s.calls)
 def test_sale_requires_refreshed_removal(self):
  for remains in (True,False):
   s,p=self.plan();s.keep=remains;_,r=mods.sell(s,p,lambda x:None)
   self.assertEqual(r['soldCount'],0 if remains else 1)
   self.assertEqual(s.calls[0],('StatModRpc','SellMod',field(1,'a')))
   with self.assertRaises(ValueError):mods.sell(s,p,lambda x:None)
 def test_ambiguous_failure_not_retried(self):
  s,p=self.plan();s.fail=True;_,r=mods.sell(s,p,lambda x:None)
  self.assertEqual(r['soldCount'],0);self.assertEqual(len(s.calls),1);self.assertEqual(r['results'][0]['status'],'unverified')
 def test_bad_rules(self):
  for p in ({'minSpeed':-1},{'minSpeed':True},{'minSpeed':float('nan')},{'protectSpecialists':'false'}):
   with self.assertRaises(ValueError):mods.rules(p)
if __name__=='__main__':unittest.main()
