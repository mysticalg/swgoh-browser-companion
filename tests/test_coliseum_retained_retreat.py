"""Recovery dispatches one exact retreat, never the unconfirmed score result."""
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_history_reconcile import initial
import test_coliseum_combat_plan as fixture
from protocol import decode,field,first
import coliseum_combat_driver as driver
import coliseum_journal as journals
import coliseum_retained_retreat as recovery


class Account:
 def __init__(self,source,*,lost=False,changed_read=0):
  self.source=source;self._initial=deepcopy(source);self.calls=[];self.reads=0
  self.lost=lost;self.changed_read=changed_read
 def account(self):
  self.reads+=1;self._initial=deepcopy(self.source)
  profile=dict(serverTime=fixture.NOW,currencies=[dict(type=2,quantity=100)])
  if self.reads==self.changed_read:profile['currencies'][0]['quantity']=99
  return profile
 def rpc(self,service,method,payload):
  self.calls.append((service,method,payload))
  if self.lost:raise OSError('response lost')
  return {}


class RetainedRetreatTests(unittest.TestCase):
 def setUp(self):
  self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
  self.root=Path(self.folder.name)
  source=initial(0,250,3);self.account=Account(source)
  self.plan=fixture.plans.plan(source,fixture.NOW)
  self.context=driver._context(SimpleNamespace(_initial=source),self.plan,'prior-run')
  self.journal=journals.Journal();self.tokens=[]
  data=field(1,123)+field(4,field(3,'native-encounter'))
  for index in range(3):
   token=self.journal.begin(self.context,self.plan['request'],acknowledged=tuple(self.tokens),account_wide=True)
   self.journal.update(token,'started',receiptHash=sha256(data).hexdigest())
   self.journal.update(token,'finishing' if index==2 else 'acknowledged',**({} if index==2 else {'finishAcknowledged':True}))
   self.tokens.append(token)
  for token in self.tokens[:2]:self.journal.update(token,'uncertain')
  folder=self.root/'coliseum-combat-inputs';folder.mkdir()
  self.archive=folder/(sha256(data).hexdigest()+'.json')
  self.record=dict(schema=1,kind='coliseum-combat-inputs',mission=self.plan['mission'],serverTime=fixture.NOW-10,
      battleData=base64.b64encode(data).decode(),squad=base64.b64encode(self.plan['squad']).decode())
  self.archive.write_text(json.dumps(self.record))
 def run_recovery(self,account=None):
  with patch.object(journals,'for_session',return_value=self.journal),patch.object(recovery,'data_directory',return_value=self.root):
   return recovery.run(account or self.account,dict(attemptId=self.tokens[-1]),lambda _:None)[1]
 def test_exact_retreat_and_two_final_reads_release_only_the_known_batch(self):
  report=self.run_recovery();self.assertIsNone(report['error'],report)
  self.assertEqual(len(self.account.calls),1);service,method,payload=self.account.calls[0]
  self.assertEqual((service,method),('BattleRpc','BattleFinish'))
  self.assertEqual(set(decode(payload)),{2,3,7,13});self.assertEqual(first(decode(payload),3),3)
  self.assertEqual(self.account.reads,4);self.assertTrue(report['savedAccountConfirmed'])
  self.assertEqual(report['acknowledgedResultsRecovered'],2)
  rows=self.journal._read();self.assertEqual([r['state'] for r in rows.values()],['verified','verified','finished'])
  self.assertTrue(rows[self.tokens[-1]]['recoveryClosed'])
  self.assertIsNone(self.journal.blocked(self.context,account_wide=True))
  repeated=self.run_recovery();self.assertIsNotNone(repeated['error']);self.assertEqual(len(self.account.calls),1)
 def test_lost_reply_persists_once_only_dispatch_guard(self):
  self.account.lost=True;report=self.run_recovery()
  self.assertIn('response lost',report['error']);self.assertTrue(self.journal._read()[self.tokens[-1]]['recoveryAttempted'])
  self.account.lost=False;self.run_recovery();self.assertEqual(len(self.account.calls),1)
  self.assertIsNotNone(self.journal.blocked(self.context,account_wide=True))
 def test_changed_pre_read_prevents_retreat(self):
  self.account.changed_read=2;before=self.journal._read();report=self.run_recovery()
  self.assertIsNotNone(report['error']);self.assertFalse(self.account.calls);self.assertEqual(self.journal._read(),before)
 def test_changed_final_read_keeps_acknowledged_prefix_quarantined(self):
  self.account.changed_read=4;report=self.run_recovery()
  self.assertIsNotNone(report['error']);self.assertEqual(len(self.account.calls),1)
  self.assertIsNotNone(self.journal.blocked(self.context,account_wide=True))
 def test_altered_archive_request_or_receipt_is_never_sent(self):
  for key,value in (('squad',base64.b64encode(b'other').decode()),('battleData',base64.b64encode(b'other').decode())):
   with self.subTest(key=key):
    record=dict(self.record);record[key]=value;self.archive.write_text(json.dumps(record))
    report=self.run_recovery();self.assertIsNotNone(report['error']);self.assertFalse(self.account.calls)
 def test_another_unacknowledged_entry_cannot_be_cleared(self):
  self.journal.memory[self.tokens[0]].pop('finishAcknowledged')
  report=self.run_recovery();self.assertIsNotNone(report['error']);self.assertFalse(self.account.calls)


if __name__=='__main__':unittest.main()
