"""Native symbolic dynamic-message kinds must share their numeric handlers."""
import unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW,IDENTIFIER
import account_updates,smart_snapshot as local
from protocol import field,account_snapshot,decode,first

def message(kind,data):return field(2,kind)+field(3,data)

class DynamicUpdateTests(unittest.TestCase):
 def test_identical_challenge_and_cap_records_are_applied_once(self):
  for kind,target in (('CHALLENGEUPDATE',21),('DAILYACTIONCAPSTATUSUPDATE',33)):
   with self.subTest(kind=kind):
    old=field(1,'updated')+field(2,0);other=field(1,'untouched')+field(2,7)
    new=field(1,'updated')+field(2,1)
    initial={target:[old,other]}
    local.dynamic_updates(initial,[message(kind,field(1,new)+field(1,new))])
    self.assertEqual(initial[target],[new,other])
 def test_conflicting_duplicate_native_records_are_never_guessed(self):
  a=field(1,'same-id')+field(2,1);b=field(1,'same-id')+field(2,2)
  initial={21:[a]}
  with self.assertRaisesRegex(ValueError,'Conflicting duplicate'):
   local.dynamic_updates(initial,[message('CHALLENGEUPDATE',field(1,a)+field(1,b))])
  self.assertEqual(initial[21],[a])
 def test_known_native_symbols_and_live_aliases_match_numeric_updates(self):
  # Names/numbers are from the recovered 0.41.1 DynamicMessageType enum.
  # The live StoreRpc reply additionally uses DAILYACTIONCAPSTATUSUPDATE.
  cases=[
   (1,['CONTEXTUALMESSAGE','CONTEXTUALMESSAGEGROUPSET','contextual_message_group_set'],b''),
   (2,['CAMPAIGNSTATUSUPDATE'],field(1,IDENTIFIER)+field(2,7)),
   (3,['STOREUPDATE','STOREDYNAMICUPDATE'],field(1,field(1,'offer')+field(7,1))),
   (4,['INBOXUPDATE'],field(1,field(1,'mail'))),
   (7,['CHALLENGEUPDATE'],field(1,field(1,'quest')+field(2,1))),
   (9,['DAILYACTIONCAPSTATUS','DAILYACTIONCAPSTATUSUPDATE','daily_action_cap_status_update'],field(1,field(1,'cap')+field(2,1))),
   (10,['COOLDOWNSTATUS','COOLDOWNSTATUSUPDATE'],field(1,field(1,'cooldown')+field(2,NOW+100))),
   (13,['CONQUESTPREVIEWINFO'],b''),
   (17,['EPISODESTATUS','EPISODESTATUSUPDATE','episode_status'],field(1,'episode')+field(2,5)),
   (19,['ERASTATUSUPDATE'],field(1,'era')+field(7,5)),
  ]
  for number,names,data in cases:
   expected={};self.assertEqual(local.dynamic_updates(expected,[message(number,data)]),{number})
   for name in [*names,str(number)]:
    with self.subTest(name=name):
     actual={};self.assertEqual(local.dynamic_updates(actual,[message(name,data)]),{number})
     self.assertEqual(actual,expected)

 def test_unknown_or_unsupported_symbolic_kinds_are_not_ignored(self):
  for name in ['DAILYACTIONCAPSTATUSUPDATEUNKNOWN','SUSPENSIONDETAILS','INVENTORYUPDATE','999']:
   with self.subTest(name=name),self.assertRaisesRegex(ValueError,'Unsupported dynamic state update'):
    local.dynamic_updates({},[message(name,b'')])

 def test_contextual_group_set_preserves_exact_dialog_bytes_and_native_add_then_remove_order(self):
  keep=field(1,'keep')+field(2,'intro')+field(3,field(1,'intro')+field(4,'DIALOG_TEXT'))
  another=field(1,'keep')+field(2,'next')+field(3,field(1,'next')+field(19,field(1,'opaque-ui-action')))+field(4,5)+field(5,1)+field(6,NOW)+field(7,NOW+100)+field(8,1)
  remove=field(1,'remove')+field(3,field(1,'old'))
  new=field(1,'new')+field(3,field(1,'new-dialog'))
  payload=field(1,another)+field(1,remove)+field(1,new)+field(2,'remove')
  for kind in [1,'1','CONTEXTUALMESSAGE','CONTEXTUALMESSAGEGROUPSET']:
   with self.subTest(kind=kind):
    inventory=[b'unchanged-inventory'];quests=[b'unchanged-quests'];initial={17:[keep,remove,remove],5:inventory,21:quests}
    self.assertEqual(local.dynamic_updates(initial,[message(kind,payload)]),{1})
    self.assertEqual(initial[17],[keep,another,new]);self.assertIs(initial[5],inventory);self.assertIs(initial[21],quests)
    local.dynamic_updates(initial,[message(kind,field(2,'new'))]);self.assertEqual(initial[17],[keep,another])

 def test_contextual_group_validation_is_atomic_and_unknown_pushes_still_stop(self):
  import copy
  good=field(1,'good')+field(3,field(1,'dialog'))
  for payload in [field(1,good)+field(99,1),field(1,good)+field(1,field(2,'no-id')),field(1,good)+field(2,b'\xff'),field(1,good)+field(1,field(1,'bad')+field(9,1)),field(1,good)+field(1,field(1,'bad')+field(1,'duplicate')),field(1,good)+field(1,field(1,'bad')+field(5,2)),field(1,7)]:
   initial={17:[field(1,'original')],5:[b'unchanged-inventory']};before=copy.deepcopy(initial)
   with self.subTest(payload=payload),self.assertRaises(ValueError):local.dynamic_updates(initial,[message('CONTEXTUALMESSAGEGROUPSET',payload)])
   self.assertEqual(initial,before)
  with self.assertRaisesRegex(ValueError,'Unsupported dynamic state update'):local.dynamic_updates({},[message('CONTEXTUALMESSAGEGROUPSETUNKNOWN',b'')])

 def test_claim_challenge_with_contextual_group_push_continues_with_exactly_two_snapshots(self):
  old=field(1,'previous-tutorial')+field(2,'old-dialog')
  new=field(1,'challenge-tutorial')+field(2,'next-dialog')+field(3,field(1,'next-dialog')+field(4,'CHALLENGE_COMPLETE'))
  class ContextualReceipt(NativeFixture):
   def __init__(self):super().__init__();self.groups=[old]
   def initial(self):return super().initial()|{17:list(self.groups)}
   def rpc(self,service,method,payload=b''):
    returned=super().rpc(service,method,payload)
    if method=='ClaimChallenge':
     self.groups=[new];self._last_rpc_updates=[message('CONTEXTUALMESSAGEGROUPSET',field(1,new)+field(2,'previous-tutorial'))]
    return returned
  session=ContextualReceipt()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rpc('ChallengeRpc','ClaimChallenge',field(1,'fixture-quest'));profile=account_snapshot(session)
   self.assertEqual(session._initial[17],[new]);self.assertEqual(first(decode(session._initial[21][0]),4),1)
   return profile,dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='contextual-group-fixture'):
   _,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,['GetInitialData','ClaimChallenge','GetInitialData']);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['localUpdates'],1);self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_live_campaign_message_set_applies_each_native_status(self):
  a=field(1,IDENTIFIER)+field(2,7)+field(5,10)
  b=field(1,b'another-identifier')+field(2,5)
  initial={62:[field(1,IDENTIFIER)+field(2,5)]}
  kinds=local.dynamic_updates(initial,[message('CAMPAIGNSTATUSUPDATEMESSAGESET',field(1,a)+field(1,b))])
  self.assertEqual(kinds,{2});self.assertEqual(initial[62],[a,b])

 def test_direct_campaign_status_with_omitted_default_progress_keeps_its_identifier_nesting(self):
  status=field(1,IDENTIFIER) # Native default progress is HIDDEN=1.
  for kind in (2,'2','CAMPAIGNSTATUSUPDATE'):
   with self.subTest(kind=kind):
    initial={62:[field(1,IDENTIFIER)+field(2,7)]}
    self.assertEqual(local.dynamic_updates(initial,[message(kind,status)]),{2})
    self.assertEqual(initial[62],[status])
    self.assertEqual(first(decode(initial[62][0]),1),IDENTIFIER)
    self.assertNotIn(IDENTIFIER,initial[62])

 def test_numeric_and_symbolic_campaign_wrappers_keep_default_hidden_statuses(self):
  other_identifier=field(1,'C01D')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'mission')
  statuses=[field(1,IDENTIFIER),field(1,other_identifier)]
  wrapped=b''.join(field(1,status) for status in statuses)
  for kind in (2,'2','CAMPAIGNSTATUSUPDATE','CAMPAIGNSTATUSUPDATEMESSAGESET'):
   with self.subTest(kind=kind):
    initial={}
    self.assertEqual(local.dynamic_updates(initial,[message(kind,wrapped)]),{2})
    self.assertEqual(initial[62],statuses)
    self.assertEqual([first(decode(raw),1) for raw in initial[62]],[IDENTIFIER,other_identifier])
    self.assertNotIn(IDENTIFIER,initial[62]);self.assertNotIn(other_identifier,initial[62])

 def test_explicit_campaign_set_name_remains_authoritative_for_opaque_legacy_identifiers(self):
  status=field(1,b'legacy-identifier')
  initial={}
  local.dynamic_updates(initial,[message('CAMPAIGNSTATUSUPDATEMESSAGESET',field(1,status))])
  self.assertEqual(initial[62],[status])

 def test_player_membership_metadata_preserves_resources_and_rejects_guild_change(self):
  initial={40:[field(1,field(1,'guild')+field(2,'My Guild'))],5:[b'inventory']}
  self.assertEqual(local.dynamic_updates(initial,[message('PLAYERUPDATE',field(1,'guild')+field(2,1)+field(3,'type'))]),{11})
  self.assertEqual(initial[5],[b'inventory'])
  with self.assertRaisesRegex(ValueError,'Guild membership changed'):
   local.dynamic_updates(initial,[message('PLAYERUPDATE',field(1,'another-guild'))])

 def test_store_dynamic_update_keeps_returned_purchase_flags_and_subscription_changes(self):
  from protocol import decode,first
  old=field(1,2)+field(2,field(12,'shipment')+field(17,0))
  new=field(1,2)+field(2,field(12,'shipment')+field(17,1))
  initial={18:[field(10,old)],36:[field(1,'expired')+field(2,1)]}
  local.dynamic_updates(initial,[message('STOREDYNAMICUPDATE',field(13,new)+field(10,field(1,'active')+field(2,2))+field(11,'expired'))])
  self.assertEqual(decode(initial[18][0])[10],[new])
  self.assertEqual(initial[36],[field(1,'active')+field(2,2)])

 def test_store_claim_with_live_cap_symbol_updates_locally_and_keeps_two_reads(self):
  cap=field(1,'STORE:fixture-free:FREE')+field(2,1)+field(4,NOW+3600)+field(5,1)
  class StoreReceipt(NativeFixture):
   bought=False
   def initial(self):
    initial=super().initial()
    if self.bought:initial.setdefault(33,[]).append(cap)
    return initial
   def rpc(self,service,method,payload=b''):
    if method!='BuyItem':return super().rpc(service,method,payload)
    self.calls.append(method);self.bought=True;self.wallet+=1
    self._last_rpc_updates=[message('DAILYACTIONCAPSTATUSUPDATE',field(1,cap))]
    return {1:[field(1,field(1,field(1,2)+field(2,1)))]}
  session=StoreReceipt()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('StoreRpc','BuyItem',field(1,'fixture-free')+field(2,13)+field(9,1))
   profile=account_snapshot(session)
   self.assertIn(cap,session._initial[33])
   self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==2),2001)
   return profile,dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='symbolic-dynamic-fixture'):
   _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','BuyItem','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual(result['snapshotStats']['localUpdates'],1)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

if __name__=='__main__':unittest.main()
