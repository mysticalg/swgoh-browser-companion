import sys,threading,json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_inspection as inspection

CODE='123456789'
class InspectionTests(unittest.TestCase):
 def test_cached_inspection_is_read_only_and_does_not_publish_private_fields(self):
  state={};session=SimpleNamespace(_initial={21:[b'quest'],99:[b'private-native-record']});profile=dict(allyCode=CODE,name='Alt',currencies=[dict(type=2,quantity=75)],authorization='never publish',record={'token':'secret'})
  inspection.store(state,session,profile);profile['currencies'][0]['quantity']=0
  def enrich(initial,public):public['objectives']=[dict(id='quest',current=3)];self.assertEqual(initial[21],[b'quest'])
  public=inspection.read(state,threading.Lock(),CODE,enrich=enrich)
  self.assertEqual(public['currencies'][0]['quantity'],75);self.assertTrue(public['inspectionCached']);self.assertEqual(public['objectives'][0]['current'],3)
  serialized=json.dumps(public);self.assertNotIn('secret',serialized);self.assertNotIn('authorization',serialized);self.assertNotIn('private-native-record',serialized)
 def test_missing_cache_never_opens_a_saved_session_or_requests_data(self):
  self.assertIsNone(inspection.read({},threading.Lock(),CODE,enrich=lambda *a:self.fail('No snapshot to enrich')))
 def test_normal_enrichment_is_reused_and_excludes_unknown_private_fields(self):
  class Session:
   _initial={}
   def enrich_profile(self,profile):return dict(profile,inventoryItems=[dict(id='owned')],private_record='secret')
  state={};lock=threading.Lock();session=Session();profile=dict(allyCode=CODE,name='Alt',snapshotRevision='one')
  inspection.store(state,session,profile);inspection.bind(state,lock);inspection.install_session(Session)
  try:
   returned=session.enrich_profile(profile);cached=state['_accountInspection'][CODE]['rendered']
   self.assertEqual(cached['inventoryItems'],[dict(id='owned')]);self.assertNotIn('private_record',cached)
   inspection.store(state,session,dict(profile,snapshotRevision='two'))
   self.assertEqual(state['_accountInspection'][CODE]['rendered'],cached)
   self.assertEqual(returned['private_record'],'secret')
  finally:inspection.bind(None,None)
 def test_current_profile_can_be_inspected_from_its_existing_native_snapshot(self):
  state={'profile':dict(allyCode=CODE,name='Active'),'session':SimpleNamespace(_initial={21:[b'existing']})}
  result=inspection.read(state,threading.Lock(),CODE,enrich=lambda initial,p:p.update(count=len(initial[21])))
  self.assertEqual(result['count'],1);self.assertEqual(result['name'],'Active')
 def test_old_public_roster_gets_exact_ids_from_its_held_matching_inventory(self):
  from protocol import decode,field
  native=decode(field(2,field(19,int(CODE)))+field(5,field(1,field(1,'native-instance')+field(2,'HANSOLO:SEVEN_STAR'))))
  state={};inspection.store(state,SimpleNamespace(_initial=native),dict(allyCode=CODE,name='Alt',roster=[dict(definition='HANSOLO')]))
  result=inspection.read(state,threading.Lock(),CODE,enrich=lambda *_:None)
  self.assertEqual(result['roster'][0]['instanceId'],'native-instance')
  self.assertEqual(result['roster'][0]['definitionId'],'HANSOLO:SEVEN_STAR')
  self.assertNotIn('instanceId',state['_accountInspection'][CODE]['profile']['roster'][0])
 def handler(self,path,origin='http://127.0.0.1:5185',allowed=True,saved=True):
  class Handler:
   def do_GET(self):return 'original'
   def allowed(self):return allowed
   def reply(self,data,code=200):return code,data
  state=dict(busy=True);inspection.install(Handler,state,threading.Lock(),lambda:[dict(allyCode=CODE)] if saved else [])
  obj=Handler();obj.path=path;obj.headers={'Origin':origin};return Handler,obj,state
 def test_endpoint_is_available_while_a_job_runs_without_changing_that_job(self):
  _,handler,state=self.handler('/api/accounts/inspect?allyCode='+CODE)
  with patch.object(inspection,'read',return_value=dict(name='Alt')) as read:
   self.assertEqual(handler.do_GET(),(200,{'profile':{'name':'Alt'}}));read.assert_called_once()
  self.assertTrue(state['busy'])
 def test_endpoint_rejects_bad_host_origin_query_and_unknown_account_before_reading(self):
  for path,options,expected in [('/api/accounts/inspect?allyCode='+CODE,dict(allowed=False),403),('/api/accounts/inspect?allyCode='+CODE,dict(origin='https://example.com'),403),('/api/accounts/inspect?allyCode='+CODE+'&allyCode='+CODE,{},400),('/api/accounts/inspect?allyCode=bad',{},400),('/api/accounts/inspect?allyCode='+CODE,dict(saved=False),404)]:
   with self.subTest(path=path,options=options),patch.object(inspection,'read') as read:
    _,handler,_=self.handler(path,**options);self.assertEqual(handler.do_GET()[0],expected);read.assert_not_called()
 def test_unknown_cache_has_a_clear_response_and_unrelated_routes_are_unchanged(self):
  cls,handler,state=self.handler('/api/accounts/inspect?allyCode='+CODE)
  with patch.object(inspection,'read',return_value=None):self.assertEqual(handler.do_GET()[0],409)
  before=cls.do_GET;inspection.install(cls,state,threading.Lock(),lambda:[]);self.assertIs(cls.do_GET,before)
  handler.path='/api/status';self.assertEqual(handler.do_GET(),'original')

if __name__=='__main__':unittest.main()
