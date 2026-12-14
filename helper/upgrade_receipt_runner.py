"""Small sequential, response-confirmed gear bursts with a final full read."""
import copy,functools
import upgrade_batch as batches
from protocol import decode,first
from upgrade_receipt_projection import project

def managed(function):
 @functools.wraps(function)
 def run(session,*args,**kwargs):
  previous=getattr(session,'_upgrade_receipt_scope',None);scope={};session._upgrade_receipt_scope=scope
  try:return function(session,*args,**kwargs)
  finally:
   runner=scope.get('runner')
   if runner:runner.abort()
   if previous is None:del session._upgrade_receipt_scope
   else:session._upgrade_receipt_scope=previous
 return run

class DeferredGearRunner(batches.NativeGearBatchRunner):
 def __init__(self,session,*,snapshot=None,checkpoint=None,max_pending=6):
  super().__init__(session,snapshot=snapshot,checkpoint=checkpoint)
  if type(max_pending) is not int or not 1<=max_pending<=6:raise ValueError('Choose 1–6 sequential gear requests')
  self.max_pending=max_pending;self.pending=[];self.profile=None;self.full_profile=None;self.expected=None;self.origin=None
  self.fallbacks=set()
  scope=getattr(session,'_upgrade_receipt_scope',None)
  if scope is not None:scope['runner']=self

 def accept_fresh_baseline(self,profile):
  if self.pending:raise batches.UpgradeBatchBlocked('Confirm the pending gear burst first')
  super().accept_fresh_baseline(profile);self.profile=copy.deepcopy(profile);self.full_profile=copy.deepcopy(profile)

 def execute(self,plan,intent_id):
  profile,result=super().execute(plan,intent_id)
  if profile is not None:self.profile=copy.deepcopy(profile)
  return profile,result

 def _pending_units(self,initial,skip=None):
  issues=[]
  for identity in {p.row['unitId'] for p in self.pending}-{skip}:
   try:
    _,expected=batches._unit(self.expected,identity);_,actual=batches._unit(initial,identity)
    for tag in (1,2,8,9,10,16,19,21,22):
     if expected.get(tag,[])!=actual.get(tag,[]):issues.append('receipt-unit-field-'+str(tag))
    if batches._slots(expected)!=batches._slots(actual):issues.append('receipt-equipment-slots-mismatch')
   except (ValueError,TypeError,KeyError):issues.append('receipt-unit-confirmation-incomplete')
  return issues

 def _expected_issues(self,profile):
  try:
   if batches._account(self.session._initial,profile)!=self.pending[0].account_key:return ['receipt-account-changed']
   issues=self._pending_units(self.session._initial)
   if batches._wallet(self.profile)!=batches._wallet(profile):issues.append('receipt-currencies-mismatch')
   expected_inventory=decode(first(self.expected,5,b''));actual_inventory=decode(first(self.session._initial,5,b''))
   for label,tag in (('materials',5),('equipment',10)):
    expected=batches._counts(expected_inventory,tag);actual=batches._counts(actual_inventory,tag)
    touched=set().union(*(set(p.material_debits) if tag==5 else set(p.equipment_debits)|set(p.equipment_credits) for p in self.pending))
    if any(actual.get(k,0)!=expected.get(k,0) for k in touched):issues.append('receipt-'+label+'-mismatch')
    if any(actual.get(k,0)<v for k,v in expected.items() if k not in touched):issues.append('receipt-unexpected-'+label+'-spending')
   return issues
  except (ValueError,KeyError,TypeError):return ['receipt-confirmation-incomplete']

 def _clear(self):self.pending=[];self.expected=None;self.origin=None

 def _confirmation(self,plan,response,initial_before):
  diagnostic={};projection=project(plan,initial_before,self.profile,response,diagnostic)
  if projection is not None:
   if not self.pending:self.origin=copy.deepcopy(initial_before)
   self.session._initial,self.profile=projection;self.expected=copy.deepcopy(self.session._initial);self.pending.append(plan)
   self.session._account_read_cache=None;self.session._account_enriched_cache=None
   if len(self.pending)<self.max_pending:return self.profile,[],'response'
   profile=self.snapshot();issues=self._expected_issues(profile);self.full_profile=copy.deepcopy(profile);self._clear()
   return profile,issues,'batch-snapshot'
  reason=diagnostic.get('reason','unsupported-receipt')
  if reason not in self.fallbacks:
   from operation_log import emit
   emit('Gear response requires one account snapshot · '+reason);self.fallbacks.add(reason)
  profile=self.snapshot();issues=batches.verify(plan,self.session._initial,profile)
  if self.pending:issues+=self._pending_units(self.session._initial,skip=plan.row['unitId'])
  self.full_profile=copy.deepcopy(profile);self._clear()
  return profile,issues,'snapshot'

 def settle(self):
  if not self.pending:return self.profile,[]
  if not self.state.lock.acquire(blocking=False):raise batches.UpgradeBatchBlocked('Another gear request is in flight')
  try:
   self.checkpoint();profile=self.snapshot();issues=self._expected_issues(profile)
   self._clear();self.profile=copy.deepcopy(profile);self.full_profile=copy.deepcopy(profile)
   if issues:self.state.blocked=True
   return profile,issues
  finally:self.state.lock.release()

 def abort(self):
  if self.pending:
   # Restore the last full native baseline. Receipt facts remain in the task
   # report; they must not masquerade as a complete post-error quest snapshot.
   self.session._initial=self.origin;self.session._account_read_cache=None;self.session._account_enriched_cache=None
   self.state.blocked=True;self._clear();self.profile=copy.deepcopy(self.full_profile)
  return copy.deepcopy(self.full_profile)
