"""Recovery never reads the real vault or transports real account requests."""
import ast,copy,json,sys,unittest,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import session_recovery as recovery
from protocol import field,RpcError
from job_control import JobCancelled

CODE='227215368'
RECORD=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='fixture-private-auth',token='fixture-private-token')


def initial(code=CODE,identity=b'fixture-native-player'):
 return {1:[identity],2:[field(19,int(code))+field(7,'Shahnit Sleemo')]}


class Store:
 def __init__(self):self.calls=[];self.loads=[];self.rows={'111222333':dict(name='Other account')}
 def load(self,code):self.loads.append(code);return copy.deepcopy(self.rows.get(code,{}).get('record'))
 def save(self,record,code,name):self.calls.append((copy.deepcopy(record),code,name));self.rows[code]=dict(record=copy.deepcopy(record),name=name)
 def save_if_absent(self,record,code,name):
  existing=self.load(code)
  if existing is not None:return 'already-saved' if existing==record else 'different'
  self.save(record,code,name);return 'created'


class Connected:
 def __init__(self):
  self.endpoint=RECORD['endpoint'];self._authid=RECORD['authid'];self._token=RECORD['token'];self._initial=initial();self.saved_session=False;self.connection_source='linked-client-session'
  self._account_read_cache=object();self._account_enriched_cache=object();self._smart_final_scope='old-final';self.calls=[];self.is_active=True;self.fresh_initial=initial();self.fresh_profile=dict(allyCode=CODE,name='Shahnit Sleemo')
 def active(self):self.calls.append('active');return self.is_active
 def account(self,compact=False):
  self.calls.append(('account',compact))
  if any(value is not None for value in (self._account_read_cache,self._account_enriched_cache,self._smart_final_scope)):raise AssertionError('Recovery reused cached identity')
  self._initial=copy.deepcopy(self.fresh_initial);return dict(self.fresh_profile)


class SessionRecoveryTests(unittest.TestCase):
 def test_exact_current_account_is_verified_then_saved_without_exposing_credentials(self):
  session=Connected();store=Store();updates=[];other=copy.deepcopy(store.rows)
  profile,result=recovery.restore_current(session,{'allyCode':CODE},updates.append,store=store)
  self.assertEqual(session.calls,['active',('account',True)]);self.assertEqual(store.loads,[CODE]);self.assertEqual(store.calls,[(RECORD,CODE,'Shahnit Sleemo')]);self.assertEqual(store.rows['111222333'],other['111222333'])
  self.assertTrue(session.saved_session);self.assertTrue(profile['sessionSaved']);self.assertTrue(result['restored']);self.assertEqual(result['allyCode'],CODE);self.assertEqual(updates,[result])
  public=json.dumps([profile,result,updates]);self.assertNotIn(RECORD['authid'],public);self.assertNotIn(RECORD['token'],public);self.assertNotIn('endpoint',public)
 def test_default_store_is_mocked_and_receives_only_the_exact_per_account_target(self):
  session=Connected()
  with patch.object(recovery.session_store,'save_if_absent',return_value='created') as atomic,patch.object(recovery.session_store,'load') as load,patch.object(recovery.session_store,'save') as save:
   recovery.restore_current(session,{'allyCode':CODE},lambda value:None)
  atomic.assert_called_once_with(RECORD,CODE,'Shahnit Sleemo');load.assert_not_called();save.assert_not_called()
 def test_same_saved_sign_in_is_reused_without_rewriting_and_different_one_is_never_overwritten(self):
  for same in (True,False):
   session=Connected();store=Store();existing=dict(RECORD)
   if not same:existing['token']='newer-fixture-private-token'
   store.rows[CODE]=dict(record=existing,name='Existing saved name');before=copy.deepcopy(store.rows)
   with self.subTest(same=same):
    if same:
     _,result=recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
     self.assertTrue(result['alreadySaved']);self.assertTrue(session.saved_session)
    else:
     with self.assertRaisesRegex(ValueError,'different saved sign-in') as raised:recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
     self.assertNotIn(existing['token'],str(raised.exception));self.assertFalse(session.saved_session)
    self.assertEqual(store.loads,[CODE]);self.assertEqual(store.calls,[]);self.assertEqual(store.rows,before)
 def test_wrong_target_invalid_options_or_unconfirmed_identity_never_verify_or_save(self):
  for payload in ({},{'allyCode':'111222333'},{'allyCode':CODE,'token':'injected'},{'allyCode':'227-215-368'},{'allyCode':227215368}):
   session=Connected();store=Store()
   with self.subTest(payload=payload),self.assertRaises(ValueError):recovery.restore_current(session,payload,lambda value:None,store)
   self.assertEqual(session.calls,[]);self.assertEqual(store.calls,[])
  for held in (None,{},initial(identity=b''),{1:[b'one',b'two'],2:initial()[2]}):
   session=Connected();session._initial=held;store=Store()
   with self.subTest(held=held),self.assertRaises(ValueError):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   self.assertEqual(session.calls,[]);self.assertEqual(store.calls,[])
 def test_smart_scope_and_unapproved_endpoint_are_blocked_before_any_request(self):
  for key,value in (('_smart_snapshot',object()),('endpoint','https://unapproved.invalid/rpc'),('_token','')):
   session=Connected();setattr(session,key,value);store=Store()
   with self.subTest(key=key),self.assertRaises(ValueError):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   self.assertEqual(session.calls,[]);self.assertEqual(store.calls,[])
 def test_expired_or_auth_rejected_current_session_requires_relink_without_saving(self):
  for failure in (None,RpcError(4),RpcError(5)):
   session=Connected();session.is_active=False;store=Store()
   with self.subTest(failure=failure),patch.object(session,'active',side_effect=failure,return_value=False) as active:
    with self.assertRaisesRegex(RuntimeError,'Link running game'):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   active.assert_called_once();self.assertEqual(session.calls,[]);self.assertEqual(store.calls,[]);self.assertFalse(session.saved_session)
 def test_failed_remote_reads_and_vault_errors_never_return_private_exception_details(self):
  for stage in ('active','account','save_if_absent'):
   session=Connected();store=Store();owner=store if stage=='save_if_absent' else session
   with self.subTest(stage=stage),patch.object(owner,stage,side_effect=RuntimeError(RECORD['token'])):
    with self.assertRaises(RuntimeError) as raised:recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   self.assertNotIn(RECORD['token'],str(raised.exception));self.assertEqual(store.calls,[]);self.assertFalse(session.saved_session)
 def test_cancellation_during_either_read_propagates_without_saving(self):
  for stage in ('active','account'):
   session=Connected();store=Store()
   with self.subTest(stage=stage),patch.object(session,stage,side_effect=JobCancelled('Fixture cancelled')):
    with self.assertRaises(JobCancelled):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   self.assertEqual(store.calls,[])
 def test_store_without_atomic_create_fails_closed(self):
  session=Connected();store=Store();store.save_if_absent=None
  with self.assertRaisesRegex(RuntimeError,'does not support safe'):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
  self.assertEqual(store.calls,[]);self.assertEqual(store.loads,[])
 def test_fresh_native_identity_profile_or_sign_in_races_never_save(self):
  for change in ('native-id','native-code','profile-code','missing-name','credentials'):
   session=Connected();store=Store()
   if change=='native-id':session.fresh_initial=initial(identity=b'another-native-player')
   elif change=='native-code':session.fresh_initial=initial(code='111222333')
   elif change=='profile-code':session.fresh_profile['allyCode']='111222333'
   elif change=='missing-name':session.fresh_profile['name']=''
   else:
    previous=session.account
    def account(compact=False):
     profile=previous(compact);session._token='changed-fixture-token';return profile
    session.account=account
   with self.subTest(change=change),self.assertRaises(ValueError):recovery.restore_current(session,{'allyCode':CODE},lambda value:None,store)
   self.assertEqual(store.calls,[])
 def test_registry_exposes_only_fixed_manual_single_account_action_and_reloads_recovery(self):
  # AST inspection avoids importing actions, which initializes real services.
  source=(Path(__file__).resolve().parents[1]/'helper/actions.py').read_text();module=ast.parse(source)
  registry=next(node.value for node in module.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='ACTIONS' for target in node.targets))
  entry=next(value for key,value in zip(registry.keys,registry.values) if isinstance(key,ast.Constant) and key.value=='session.restore-current')
  options={keyword.arg:keyword.value for keyword in entry.keywords};self.assertTrue(ast.literal_eval(options['manual']));self.assertTrue(ast.literal_eval(options['singleAccountOnly']))
  self.assertIn('session_recovery',ast.unparse(options['handler']));self.assertIn('importlib.reload(connection)',source);self.assertIn('importlib.reload(session_recovery)',source)
 def test_idle_storage_reload_orders_real_modules_and_skips_synthetic_modules(self):
  module=ast.parse((Path(__file__).resolve().parents[1]/'helper/actions.py').read_text())
  guard=next(node for node in module.body if isinstance(node,ast.If) and 'session_store_windows' in ast.unparse(node.test))
  for facade_spec,backend_spec in ((False,False),(True,False),(True,True)):
   facade=types.ModuleType('session_store');backend=types.ModuleType('session_store_windows');facade.save=lambda:None;facade.save.__module__='session_store_windows'
   if facade_spec:facade.__spec__=types.SimpleNamespace(origin='fixture-facade')
   if backend_spec:backend.__spec__=types.SimpleNamespace(origin='fixture-backend')
   reloads=[]
   with self.subTest(facade_spec=facade_spec,backend_spec=backend_spec),patch.dict(sys.modules,{'session_store_windows':backend}):
    exec(compile(ast.Module(body=[guard],type_ignores=[]),'<fixture-idle-store-reload>','exec'),dict(session_store=facade,importlib=types.SimpleNamespace(reload=reloads.append)))
   self.assertEqual(reloads,[backend,facade] if facade_spec and backend_spec else [])


if __name__=='__main__':unittest.main()
