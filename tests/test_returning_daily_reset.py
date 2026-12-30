"""Daily bundle renewal cannot admit permanent progress or claimed reward loss."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import activities
from protocol import field,decode
from smart_reset_periods import NativeDailyPeriod,confirmed_reset_pause
PARENT='RETURNING_USER_QUEST_R_DAILY_1';TASK=PARENT+'_TASK';NOW=100000;RESET=NOW+100;NEXT=RESET+86400
def row(identity,progress=0,target=1,claimed=False):
 return field(1,identity)+field(2,progress)+field(3,target)+field(4,int(claimed))

class ReturningDailyReset(unittest.TestCase):
 def setUp(self):
  self.definition=copy.deepcopy(activities.DATA['challenges'][PARENT])
  self.start={22:[RESET],21:[row(PARENT),row(TASK,1),row('synthetic-daily',1)]}
  self.end={22:[NEXT],21:[row(PARENT),row(TASK),row('synthetic-daily')]}
  self.catalogue=patch.dict(activities.DATA['challenges'],{'synthetic-daily':dict(type=1)})
  self.catalogue.start();self.addCleanup(self.catalogue.stop)
 def accepts(self,start=None,end=None,expected=None,actual=None,now=RESET+1):
  return NativeDailyPeriod(start or self.start,NOW).renewed_challenge(decode(expected or row(TASK,1)),decode(actual or row(TASK)),end or self.end,now)
 def test_exact_native_returning_daily_bundle_can_renew(self):self.assertTrue(self.accepts())
 def test_claimed_progress_changed_targets_and_same_period_fail(self):
  self.assertFalse(self.accepts(expected=row(TASK,1,claimed=True)))
  self.assertFalse(self.accepts(actual=row(TASK,target=2)))
  self.assertFalse(self.accepts(now=RESET-1))
  self.assertFalse(self.accepts(end={**self.end,22:[RESET]}))
 def test_missing_parent_duplicate_task_or_no_native_daily_reset_fail(self):
  for rows in ([row(TASK),row('synthetic-daily')],self.end[21]+[row(TASK)],
               [row(PARENT,claimed=True),row(TASK),row('synthetic-daily')],
               [row(PARENT),row(TASK),row('synthetic-daily',1)]):
   self.assertFalse(self.accepts(end={22:[NEXT],21:rows}))
  self.assertFalse(self.accepts(start={22:[RESET],21:[row(TASK,1),row('synthetic-daily')]}))
 def test_changed_native_definition_and_unrelated_returning_task_fail(self):
  changed=copy.deepcopy(self.definition);changed['task'][0]['actionLinkDef']['link']='PVP'
  with patch.dict(activities.DATA['challenges'],{PARENT:changed}):self.assertFalse(self.accepts())
  self.assertFalse(self.accepts(expected=row('RETURNING_OTHER',1),actual=row('RETURNING_OTHER')))
 def test_pause_requires_native_confirmation_and_preserves_actual_failures(self):
  result=dict(stoppedForDailyReset=True,dailyReset=dict(crossed=True,nativePeriodAdvanced=True,finalAccountConfirmed=True))
  self.assertTrue(confirmed_reset_pause(result))
  for key,value in dict(error='failure',reconciliationIssues=[{}],stageFailures=[{}],warnings=['failure'],spendingUncertain=True,accountUnavailable=True).items():
   self.assertFalse(confirmed_reset_pause(dict(result,**{key:value})))
  self.assertFalse(confirmed_reset_pause(dict(result,dailyReset=dict(crossed=True,finalAccountConfirmed=True))))
