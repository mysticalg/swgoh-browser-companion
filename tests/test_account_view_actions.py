import io,json,sys,threading,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_view_actions as views
import job_control

FIRST='123456789';SECOND='987654321'
class AccountViewActionsTests(unittest.TestCase):
 def handler(self,body=None,origin='http://127.0.0.1:5185',nonce='test',allowed=True,busy=False):
  class Handler:
   def allowed(self):return allowed
   def reply(self,data,code=200):return code,data
   def do_POST(self):return 'original-post'
   def do_GET(self):return self.reply({'savedAccounts':[],'profile':state['profile']})
  foreground=object();state=dict(connected=True,busy=busy,session=foreground,profile={'allyCode':FIRST},multiRun={'lastGroup':'preserve'})
  pending=[];lock=threading.Lock()
  views.install(Handler,state,lock,lambda:[dict(allyCode=FIRST,name='First'),dict(allyCode=SECOND,name='Second')],lambda worker,args:pending.append((worker,args)),'test')
  handler=Handler();handler.path='/api/accounts/action'
  raw=json.dumps(body if body is not None else dict(allyCode=SECOND,path='/api/refresh',payload={})).encode()
  handler.headers={'Origin':origin,'X-Companion-Nonce':nonce,'Content-Length':str(len(raw))};handler.rfile=io.BytesIO(raw)
  return handler,state,pending,foreground
 def test_selected_job_does_not_switch_foreground_or_replace_group_history(self):
  handler,state,pending,foreground=self.handler()
  self.assertEqual(handler.do_POST(),(202,dict(running=True,allyCode=SECOND)))
  self.assertEqual(pending[0][1],(SECOND,'/api/refresh',{},dict(allyCode=SECOND,name='Second')))
  def run(path,payload,accounts,progress):
   self.assertEqual(accounts,[dict(allyCode=SECOND,name='Second')]);progress(SECOND,dict(name='Second',current='Refreshed'))
   return dict(path=path,running=False,accounts=[dict(allyCode=SECOND,ok=True,result={'refreshed':True})],crystalsSpent=0,error=None)
  with patch('multi_account.run',side_effect=run):pending[0][0](*pending[0][1])
  self.assertEqual(state['profile'],dict(allyCode=FIRST));self.assertIs(state['session'],foreground)
  self.assertEqual(state['multiRun'],{'lastGroup':'preserve'});self.assertFalse(state['busy']);self.assertFalse(state['accountRuns'][SECOND]['running'])
 def test_rejected_requests_cannot_start_a_worker_or_change_accounts(self):
  cases=[(dict(origin='https://example.com'),403),(dict(nonce='wrong'),403),(dict(allowed=False),403),(dict(busy=True),409),(dict(body=dict(allyCode='000000000',path='/api/refresh',payload={})),404),(dict(body=dict(allyCode=SECOND,path='/api/session/link',payload={})),400),(dict(body=dict(allyCode=SECOND,path='/api/refresh',payload={},extra=True)),400)]
  for options,code in cases:
   with self.subTest(options=options):
    handler,state,pending,_=self.handler(**options);self.assertEqual(handler.do_POST()[0],code);self.assertEqual(pending,[]);self.assertEqual(state['profile']['allyCode'],FIRST)
 def test_explicit_budget_reaches_only_chosen_account_and_internal_actions_are_rejected(self):
  actions={'smart.run':{},'private.run':{'internal':True}}
  for action,expected in [('smart.run',202),('private.run',400),('missing.run',400)]:
   handler,state,pending,_=self.handler(body=dict(allyCode=SECOND,path='/api/action/'+action,payload={'crystalLimit':17}))
   with patch.dict(sys.modules,actions=type('Actions',(),dict(ACTIONS=actions))):self.assertEqual(handler.do_POST()[0],expected)
   if pending:self.assertEqual(pending[0][1][2],{'crystalLimit':17})
 def test_cancellation_finishes_the_selected_run_without_resubmitting(self):
  handler,state,pending,_=self.handler();handler.do_POST()
  with patch('multi_account.run',side_effect=job_control.JobCancelled('Cancelled')):pending[0][0](*pending[0][1])
  self.assertFalse(state['busy']);self.assertTrue(state['accountRuns'][SECOND]['cancelled']);self.assertFalse(state['accountRuns'][SECOND]['running'])
 def test_status_exposes_public_scoped_results_and_install_is_idempotent(self):
  handler,state,_,_=self.handler();handler.path='/api/status'
  result=handler.do_GET()[1];self.assertTrue(result['accountScopedActions']);self.assertEqual(result['accountRuns'],{});self.assertNotIn('session',result)
  previous=type(handler).do_POST;views.install(type(handler),state,threading.Lock(),lambda:[],lambda *a:None,'test');self.assertIs(type(handler).do_POST,previous)
  handler.path='/api/session/link';self.assertEqual(handler.do_POST(),'original-post')

if __name__=='__main__':unittest.main()
