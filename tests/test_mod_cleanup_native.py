"""Projection and final confirmation for stat review and ownership changes."""
import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from test_mod_cleanup import piece,unit,TABLE,GOOD
from protocol import field,decode,first,text
import smart,account_updates,modmanage as mm,mod_reveal as reveal,questmodlevels as levels,inbox

class CleanupServer(NativeFixture):
 def __init__(self,*,mistake='',keeper=False):
  super().__init__()
  self.credits=2_000_000;self.items={'a':piece('a')};self.mail={'b':piece('b')}
  self.attached=[];self.hero=False;self.mistake=mistake;self.keeper=keeper
 def char(self):
  return unit('hero')+b''.join(field(21,m) for m in self.attached)
 def initial(self):
  result=super().initial();inv=result[5][0]+field(9,field(1,1)+field(2,self.credits))
  if self.hero:inv+=field(1,self.char())
  inv+=b''.join(field(13,m) for m in self.items.values())
  if self.mistake=='ghost' and 'a' not in self.items:inv+=field(13,piece('a',level=12))
  if self.mistake=='moved' and self.attached:inv+=field(13,self.attached[0])
  result[5]=[inv]
  result[16]=[b''.join(field(1,field(1,k)+field(3,'Delivery')+field(8,1)+field(20,v)) for k,v in self.mail.items())]
  return result
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData':return super().rpc(service,method,payload)
  self._last_rpc_updates=[];self.calls.append(method);args=decode(payload)
  if method=='GetMetadata':
   version='different' if self.mistake=='version' else levels.DATA['version']
   return {1:[field(1,k)+field(2,'2250') for k in levels.XP_KEYS.values()],10:[version.encode()]}
  if method=='LevelMod':
   ident=text(args,1);old=self.items[ident];count=first(args,4);price=1150*count
   xp=first(decode(old),14)+count*2250
   level=max(n for n,v in TABLE.items() if v<=xp)
   self.credits-=price
   new=piece(ident,level=level,xp=xp,rolls=GOOD if self.keeper else None)
   self.items[ident]=piece(ident,level=level,xp=xp,rolls=[(5,8)]) if self.mistake=='changed' else new
   return {1:[field(2,field(1,field(1,1)+field(2,price))+field(16,old))+field(1,field(16,new))]}
  if method=='SellMod':
   ident=text(args,1);old=self.items.pop(ident);self.credits+=9500
   return {1:[field(2,field(16,old))+field(1,field(1,field(1,1)+field(2,9500)))]}
  if method=='UpdateInbox':
   ident=text(args,1);self.items[ident]=self.mail.pop(ident)
   return {1:[field(1,field(16,self.items[ident]))]}
  if method=='UpdateMods':
   assert text(args,1)=='hero' and set(args)=={1,2}
   selected=[self.items.pop(x.decode()) for x in args[2]]
   self.attached+=selected
   return {1:[field(2,b''.join(field(16,m) for m in selected))+field(1,field(2,self.char()))]}
  raise AssertionError(method)

class NativeCleanupTests(unittest.TestCase):
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),
                  patch.object(account_updates,'operation_scope',return_value='mod-cleanup-fixture'),
                  patch.object(mm.modquests,'credit_reserve',return_value=0),
                  patch.object(mm.objectives,'upgrade_targets',return_value=[]),
                  patch.dict(mm.UNITS,{'TEST':dict(type=1,categories=['role_attacker'])}),patch.object(inbox,'MOD_TARGET',1)):
   context.start();self.addCleanup(context.stop)
 def execute(self,s):
  return smart.run(s,dict(steps=['manageMods'],autoUpgrades=True,upgradeCreditLimit='balance',
                   modOptions=dict(sellFiveDot=True,revealCreditLimit=1_000_000)),lambda _:None)[1]
 def test_complete_verified_lifecycle_and_no_extra_snapshots(self):
  s=CleanupServer();r=self.execute(s)
  self.assertFalse(r['error'],r)
  self.assertTrue(r['modSummary']['verified'],r)
  self.assertEqual(s.calls,['GetInitialData','GetMetadata',*(['LevelMod']*4),'SellMod','UpdateInbox','GetInitialData'])
  self.assertEqual(r['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(r['snapshotStats']['fallbacks'],0)
  self.assertEqual((r['modSummary']['sold'],r['modSummary']['mailbox'],r['modSummary']['creditsSpent']),(1,0,86250))
 def test_empty_slot_is_filled_before_mail(self):
  s=CleanupServer();s.hero=True;r=self.execute(s)
  self.assertTrue(r['modSummary']['verified'],r)
  self.assertEqual(s.calls,['GetInitialData','UpdateMods','UpdateInbox','GetInitialData'])
  self.assertEqual((r['modSummary']['modsEquipped'],r['modSummary']['stored']),(1,1))
 def test_current_xp_version_required(self):
  s=CleanupServer(mistake='version');r=self.execute(s)
  self.assertEqual(s.calls,['GetInitialData','GetMetadata','GetInitialData'])
  self.assertIn('do not match',r['details']['Stored and mailbox mods']['reason'])
 def test_discrepancies_on_final_snapshot_never_report_success(self):
  for fault in ('ghost','moved','changed'):
   with self.subTest(fault=fault):
    s=CleanupServer(mistake=fault,keeper=fault=='changed');s.hero=fault=='moved';r=self.execute(s)
    self.assertFalse(r['modSummary']['verified'],r);self.assertTrue(r['error'])
    self.assertTrue(any(i['domain']=='modReview' for i in r.get('reconciliationIssues',[])),r)
    self.assertEqual(s.calls.count('GetInitialData'),2)

def game_tables():
 data=levels.DATA
 definitions=[field(1,k)+field(2,r['slot'])+field(3,r['setId'])+field(4,r['rarity'])+field(10,r['xpTable']) for k,r in data['definitions'].items()]
 tables=[field(1,k)+b''.join(field(2,field(1,int(i))+field(2,v)) for i,v in t.items()) for k,t in data['tables'].items()]
 return {29:definitions,3:tables}

class TableQualificationTests(unittest.TestCase):
 def test_pin_every_threshold_and_definition_and_cache_only_the_verdict(self):
  version='0.41.1:ExampleCurrentVersion12'
  class Session:
   def __init__(self):self.calls=[];self._initial={}
   def rpc(self,service,method,payload):
    self.calls.append(method)
    if method=='GetMetadata':return {1:[field(1,k)+field(2,'2250') for k in levels.XP_KEYS.values()],10:[version.encode()]}
    request=decode(payload)
    if service!='GameRpc' or method!='GetGameData' or text(request,1)!=version or first(request,5)!=32|33554432:raise AssertionError('missing version or item filter')
    return game_tables()
  s=Session();self.assertEqual(levels.runtime_config(s)[5],2250);self.assertEqual(levels.runtime_config(s)[5],2250)
  self.assertEqual(s.calls,['GetMetadata','GetGameData'])
  self.assertEqual(set(s._mod_level_config),{'version','config','qualified','loadedAt'})
 def test_reject_mismatched_levels_missing_definitions_and_duplicate_rows(self):
  for change in ('xp','definition','duplicate','truncated','empty'):
   with self.subTest(change=change):
    rows=game_tables()
    if change=='xp':
     key='statmodlevelexperience_FIVE_STAR_DEFAULT'
     index=next(i for i,v in enumerate(rows[3]) if text(decode(v),1)==key)
     rows[3][index]=field(1,key)+b''.join(field(2,field(1,int(i))+field(2,v+int(i=='11'))) for i,v in levels.DATA['tables'][key].items())
    if change=='definition':rows[29].pop()
    if change=='duplicate':rows[3].append(rows[3][0])
    if change=='truncated':rows[3][0]=b'\xff'
    if change=='empty':rows={}
    self.assertFalse(levels._matching_tables(rows))
