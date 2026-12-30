"""Exercise the real mod planner against synthetic accounts. No network access."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import modmanage as mm,mod_reveal as reveal,mods,questmodlevels as levels,inbox,smart
from protocol import decode,field,first,text
from test_mods import stat

TABLE={int(k)+1:v for k,v in levels.DATA['tables']['statmodlevelexperience_FIVE_STAR_DEFAULT'].items()}
BAD=[(41,20),(42,5),(17,1),(18,1)]
GOOD=[(5,4),*BAD[1:]]
def piece(identity,definition='454',level=1,tier=1,rolls=None,locked=False,price=1150,xp=None,primary=55):
 values=(BAD if rolls is None else rolls)[:min(4,tier-1+level//3)]
 return (field(1,identity)+field(2,definition)+field(4,level)+field(5,tier)+field(11,int(locked))+
         field(9,field(1,1)+field(2,9500))+field(15,field(1,1)+field(2,price))+
         field(14,TABLE[level] if xp is None else xp)+field(12,stat(primary,3))+
         b''.join(field(13,stat(k,v)) for k,v in values))

def unit(identity,level=85,gear=13,stars=7):
 return field(1,identity)+field(2,'TEST:SEVEN_STAR')+field(8,stars)+field(9,level)+field(19,gear)

class Account:
 def __init__(self,items=(),units=(),mail=(),fault='',credits=3_000_000):
  self.mods={text(decode(m),1):m for m in items};self.units={text(decode(u),1):u for u in units}
  self.mail={text(decode(m),1):m for m in mail};self.credits=credits;self.crystals=50
  self.calls=[];self.owners={};self.rolls={};self.fault=fault;self.account_id='111111111';self.update()
 def update(self):
  inv=b''.join(field(13,m) for i,m in self.mods.items() if i not in self.owners)
  for ident,raw in self.units.items():
   inv+=field(1,raw+b''.join(field(21,self.mods[i]) for i,u in self.owners.items() if u==ident))
  mail=b''.join(field(1,field(1,k)+field(3,'Mod delivery')+field(8,1)+field(20,v)) for k,v in self.mail.items())
  self._initial={5:[inv],16:[mail]}
 def account(self):
  return dict(allyCode=self.account_id,serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=self.crystals)],
              level=85,dailies=[],roster=[],energy=[])
 def rpc(self,service,method,payload):
  d=decode(payload);self.calls.append((method,first(d,4),text(d,1)))
  if method=='LevelMod':
   assert service=='StatModRpc' and set(d)=={1,3,4} and text(d,3)
   i=text(d,1);m=decode(self.mods[i]);count=first(d,4);xp=first(m,14)+count*2250
   lvl=max(n for n,value in TABLE.items() if value<=xp)
   self.credits-=count*1150+int(self.fault=='price')
   if self.fault=='timeout':raise RuntimeError('unknown response')
   if self.fault=='crystals':self.crystals-=1
   if self.fault=='account':self.account_id='222222222'
   rolls=self.rolls.get(i,BAD)
   if self.fault=='missing':rolls=[]
   if self.fault=='stat' and lvl>=6:rolls=[(53,1),*BAD[1:]]
   if self.fault=='extra':self.mods['extra']=piece('extra')
   self.mods[i]=piece(i,text(m,2),lvl,first(m,5,1),rolls,locked=self.fault=='lock',xp=xp-int(self.fault=='xp'))
  elif method=='UpdateMods':
   assert set(d)=={1,2} and text(d,1) in self.units
   for raw in d[2]:
    i=raw.decode();assert i not in self.owners
    if self.fault!='equip':self.owners[i]=text(d,1)
  elif method=='SellMod':
   assert set(d)=={1}
   for raw in d[1]:
    i=raw.decode();assert i not in self.owners and not first(decode(self.mods[i]),11)
    self.mods.pop(i);self.credits+=9500-int(self.fault=='sale')
  elif method=='UpdateInbox':
   i=text(d,1);self.mods[i]=self.mail.pop(i)
   if self.fault=='mail':self.mods[i]=piece(i,'151')
  else:raise AssertionError(method)
  self.update();return {}

def manage(s,**options):
 opts=dict(equipBest=True,sellFiveDot=True,revealCreditLimit=1_000_000)
 return mm.run(s,opts|options,lambda r:None)[1]

class ModCleanupTests(unittest.TestCase):
 def setUp(self):
  stack=ExitStack();self.addCleanup(stack.close)
  stack.enter_context(patch.dict(mm.UNITS,{'TEST':dict(type=1,categories=['role_attacker'])}))
  stack.enter_context(patch.object(mm.objectives,'upgrade_targets',return_value=[]))
  stack.enter_context(patch.object(mm.modquests,'credit_reserve',return_value=0))
  self.config=stack.enter_context(patch.object(levels,'runtime_config',return_value={5:2250}))
  stack.enter_context(patch.object(inbox,'MOD_TARGET',1))
 def test_equip_before_selling_even_a_mod_that_would_fail_quality(self):
  s=Account([piece('bad',level=12),piece('slow','452'),piece('low','443')],[unit('hero')])
  result=manage(s)
  self.assertIsNone(result['error']);self.assertEqual((result['modsEquipped'],result['sold']),(3,0))
  self.assertEqual([op for op,*_ in s.calls],['UpdateMods']);self.assertEqual(len(s.owners),3)
 def test_best_speed_and_existing_build_are_preserved(self):
  s=Account([piece('built','451'),piece('slow'),piece('better',tier=2,rolls=GOOD),piece('fast',tier=2,rolls=[(5,6)])],[unit('hero')])
  s.owners['built']='hero';s.update()
  result=manage(s,revealCreditLimit=0)
  self.assertEqual(set(s.owners),{'built','fast'});self.assertEqual(result['modsEquipped'],1)
 def test_reserves_regular_mod_for_five_dot_only_unit(self):
  for lower in (unit('junior',gear=11),unit('junior',gear=12,stars=6)):
   s=Account([piece('six','464'),piece('five',tier=2,rolls=GOOD)],[unit('senior'),lower])
   self.assertEqual(mm.storage_summary(s._initial,s.account())['canEquipBest'],2)
   self.assertEqual(manage(s)['modsEquipped'],2)
   self.assertEqual(s.owners,{'six':'senior','five':'junior'})
 def test_unconfirmed_equipment_or_limit_prevents_sale(self):
  for setting,fault in ((0,''),(1,'equip')):
   s=Account([piece('bad',level=12),piece('low','441')],[unit('hero')],fault=fault)
   result=manage(s,maxUnits=setting)
   self.assertEqual(result['sold'],0);self.assertEqual(len(s.calls),setting)
   self.assertEqual(bool(result['error']),bool(fault))
 def test_fills_again_after_mail_with_real_room_for_each_batch(self):
  s=Account([piece('a','451')],[unit('hero')],[piece('b','452'),piece('c','453')])
  r=manage(s)
  self.assertEqual([k for k,*_ in s.calls],['UpdateMods','UpdateInbox','UpdateMods','UpdateInbox','UpdateMods'])
  self.assertEqual((r['modsEquipped'],r['mailClaimed'],r['stored'],r['sold']),(3,2,0,0))
 def test_duplicate_ids_fail_before_any_operation(self):
  s=Account([piece('a',level=12)],[unit('hero')]);s._initial[5][0]+=field(13,piece('a'))
  self.assertTrue(manage(s)['error']);self.assertFalse(s.calls)
 def test_keep_thresholds_and_protections_for_automatic_sales(self):
  items=[piece('ok',level=12),piece('ok15',level=15),piece('eleven',level=11,tier=4),
         piece('hidden',level=12,rolls=BAD[:3]),piece('locked',level=12,locked=True),piece('six','464',12),
         piece('speed',level=12,rolls=GOOD),piece('specialist','452',12),piece('crit','454',12,primary=16),
         piece('unknown','000',12),piece('wrongstat',level=12,rolls=[(111,1),*BAD[1:]]),
         piece('dupe',level=12,rolls=[BAD[1],*BAD[1:]]),piece('strong',level=12,rolls=[(48,4),*BAD[1:]])]
  s=Account(items)
  self.assertEqual(mm.sell_quote(s._initial),[])
  r=manage(s,revealCreditLimit=0)
  self.assertFalse(r['error']);self.assertEqual(r['fiveDotSold'],2);self.assertEqual(r['creditsGained'],19000)
  self.assertEqual(set(s.mods),{text(decode(m),1) for m in items[2:]})
 def test_manual_low_dot_sale_never_expands_to_five(self):
  s=Account([piece('weak',level=15),piece('low','441')])
  _,r=mm.run(s,dict(equip=False,claim=False),lambda _:None)
  self.assertEqual(r['sold'],1);self.assertEqual(set(s.mods),{'weak'})
 def test_reveals_one_roll_at_a_time_then_sells_and_collects(self):
  s=Account([piece('a')],mail=[piece('b')])
  r=manage(s)
  self.assertIsNone(r['error'],r)
  self.assertEqual([n for k,n,_ in s.calls if k=='LevelMod'],[6,10,17,42])
  self.assertEqual([k for k,*_ in s.calls][-2:],['SellMod','UpdateInbox'])
  self.assertEqual((r['statsRevealed'],r['creditsSpent'],r['sold'],r['waitingMods'],r['stored']),(4,86250,1,0,1))
  self.assertEqual(r['crystalsSpent'],0)
 def test_speed_hit_stops_early_and_preserves_a_keeper(self):
  s=Account([piece('a')],mail=[piece('b')]);s.rolls['a']=GOOD
  r=manage(s)
  self.assertIsNone(r['error'],r);self.assertEqual(r['creditsSpent'],6900);self.assertEqual(r['keptAfterReview'],1)
  self.assertEqual((r['statsRevealed'],r['sold'],r['spaceNeeded']),(1,0,1));self.assertEqual(len(s.calls),1)
 def test_no_respend_on_existing_keep_and_no_partial_roll(self):
  for item,limit in ((piece('x',tier=2,rolls=GOOD),1_000_000),(piece('x'),6899),(piece('x',price=0),1_000_000)):
   s=Account([item],mail=[piece('b')]);r=manage(s,revealCreditLimit=limit)
   self.assertEqual((r['sold'],r['creditsSpent']),(0,0));self.assertFalse(s.calls)
 def test_only_buy_rolls_when_there_is_a_shortage(self):
  s=Account([piece('a')]);r=manage(s)
  self.assertIsNone(r['error']);self.config.assert_not_called();self.assertFalse(s.calls)
 def test_bad_metadata_cannot_purchase_rolls(self):
  self.config.side_effect=levels.ModDataUnavailable('No verified XP configuration')
  s=Account([piece('a')],mail=[piece('b')]);r=manage(s)
  self.assertIn('No verified XP',r['reason']);self.assertFalse(s.calls);self.assertEqual(r['creditsSpent'],0)
 def test_credit_limit_is_gross_and_per_account(self):
  s=Account([piece(str(i)) for i in range(20)])
  r=manage(s);self.assertIsNone(r['error'],r)
  self.assertLessEqual(r['creditsSpent'],1_000_000);self.assertGreater(r['creditsSpent'],950_000)
  self.assertEqual((r['sold'],r['fiveDotSold']),(11,11))
  self.assertEqual(s.credits,3_000_000-r['creditsSpent']+r['creditsGained'])
  self.assertTrue(all(first(decode(m),4)<12 for m in s.mods.values()))
 def test_credit_reserve_and_balance(self):
  s=Account([piece('a')],mail=[piece('b')],credits=10_000)
  with patch.object(mm.modquests,'credit_reserve',return_value=3500):r=manage(s)
  self.assertEqual(r['creditsSpent'],0);self.assertFalse(s.calls)
 def test_mismatches_stop_before_any_sale_or_next_roll(self):
  for fault in ('timeout','price','xp','crystals','missing','lock','extra','account','stat'):
   with self.subTest(fault=fault):
    s=Account([piece('a')],mail=[piece('b')],fault=fault);r=manage(s)
    self.assertTrue(r['error']);self.assertTrue(r['spendingUncertain'])
    self.assertEqual([k for k,*_ in s.calls],['LevelMod']*(2 if fault=='stat' else 1))
 def test_no_ambiguous_sales_followed_by_mail(self):
  s=Account([piece('bad',level=12)],mail=[piece('b')],fault='sale')
  r=manage(s);self.assertTrue(r['error']);self.assertEqual([k for k,*_ in s.calls],['SellMod'])
 def test_smart_respects_apply_upgrades_switch_and_lower_credit_limit(self):
  for auto,cap,expected in ((False,1_000_000,0),(True,0,0),(True,6900,6900),(True,6899,0)):
   s=Account([piece('a')],mail=[piece('b')])
   _,r=smart.run(s,dict(steps=['manageMods'],autoUpgrades=auto,upgradeCreditLimit=cap,
                   modOptions=dict(sellFiveDot=True,revealCreditLimit=1_000_000)),lambda _:None)
   self.assertIsNone(r['error'],r);self.assertEqual(r['creditsSpent'],expected);self.assertEqual(len(s.calls),int(bool(expected)))
 def test_shared_upgrade_credit_reserve_protects_a_smaller_manual_budget(self):
  s=Account([piece('a')],mail=[piece('b')])
  with patch.object(mm.modquests,'credit_reserve',return_value=3500):
   _,r=smart.run(s,dict(steps=['manageMods'],autoUpgrades=True,upgradeCreditLimit=10000,
                 modOptions=dict(sellFiveDot=True,revealCreditLimit=1_000_000)),lambda _:None)
  self.assertEqual(r['creditsSpent'],0);self.assertFalse(s.calls)
 def test_failed_config_read_does_not_send_a_paid_request(self):
  self.config.side_effect=TimeoutError('offline')
  s=Account([piece('a')],mail=[piece('b')]);r=manage(s)
  self.assertIn('No reveal credits spent',r['reason']);self.assertFalse(s.calls)
 def test_smart_reruns_cleanup_only_on_changed_mod_state_and_reuses_budget(self):
  s=Account([piece('a')],mail=[piece('b')])
  def farm(*args,**kwargs):
   s.mods['new']=piece('new');s.update()
   return s.account(),dict(results=[],sims=1)
  with patch.object(smart.modfarm,'run',side_effect=farm):
   _,r=smart.run(s,dict(steps=['manageMods','mods'],autoUpgrades=True,upgradeCreditLimit=999999,
                   modOptions=dict(sellFiveDot=True,revealCreditLimit=6900)),lambda _:None)
  self.assertEqual(r['creditsSpent'],6900);self.assertIn('New mods and newly eligible slots',r['details'])
  self.assertEqual([k for k,*_ in s.calls],['LevelMod'])
 def test_reject_invalid_user_limits_before_read(self):
  for opts in (dict(revealCreditLimit=1_000_001),dict(revealCreditLimit=True),dict(maxReveals=-1),dict(sellFiveDot='yes'),dict(qualityRules=dict(minSpeed=101))):
   with self.assertRaises(ValueError):mm.run(None,opts,lambda _:None)
