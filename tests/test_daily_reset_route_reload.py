"""HTTP adapter fixtures only: no listener, native accounts or live settings."""
import copy,importlib,io,json,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import daily_reset_sync as daily
import get_route_chain

class DailyResetRouteReloadTests(unittest.TestCase):
 def setUp(self):
  self.temporary=tempfile.TemporaryDirectory();self.root=Path(self.temporary.name);self.events=[]
  fixture=self
  class Handler:
   def __init__(self,path='/api/daily-reset/settings',body=None):
    self.path=path;self.headers={'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':'fixture-nonce'};self.permitted=True
    self.rfile=io.BytesIO(json.dumps(body or {}).encode());self.headers['Content-Length']=str(len(self.rfile.getvalue()));self.replies=[];self.reply_failure=None
   def allowed(self):return self.permitted
   def reply(self,value,code=200):
    self.replies.append((code,value))
    if self.reply_failure:raise self.reply_failure
    return code,value
   def do_GET(self):fixture.events.append('base-get');return self.reply({'base':'get'})
   def do_POST(self):fixture.events.append('base-post');return self.reply({'base':'post'})
  self.Handler=Handler;self.base_get=Handler.do_GET;self.base_post=Handler.do_POST
  self.server=SimpleNamespace(PORT=5185,NONCE='fixture-nonce',Handler=Handler,state={'busy':False},lock=threading.RLock(),saved_accounts=lambda:[])
  self.patches=[patch.dict(sys.modules,{'__main__':self.server}),patch('runtime_config.data_directory',return_value=self.root),
    patch('runtime_config.port',return_value=5185),patch('runtime_config.automation_allowed',return_value=True),
    patch('protocol.Session.rpc',side_effect=AssertionError('HTTP routes must never use native RPC'))]
  for item in self.patches:item.start()
  importlib.reload(daily)
 def tearDown(self):
  for item in reversed(self.patches):item.stop()
  importlib.reload(daily);self.temporary.cleanup()
 def install(self):daily.install()
 def outer_get(self):
  previous=self.Handler.do_GET;events=self.events
  def outer(request):events.append('outer-get');return previous(request)
  self.Handler.do_GET=outer
 def outer_post(self):
  original_post=self.Handler.do_POST;events=self.events
  def outer(request):events.append('outer-post');return original_post(request)
  self.Handler.do_POST=outer
 def test_repeated_module_reloads_with_outer_get_and_legacy_post_do_not_add_layers(self):
  self.install()
  for _ in range(8):
   self.outer_get();self.outer_post();get,post=self.Handler.do_GET,self.Handler.do_POST
   importlib.reload(daily);self.install()
   self.assertIs(self.Handler.do_GET,get);self.assertIs(self.Handler.do_POST,post)
   self.assertTrue(get_route_chain.contains(self.Handler,daily.__name__,'install.<locals>.do_GET'))
   self.assertTrue(get_route_chain.contains(self.Handler,daily.__name__,'install.<locals>.do_POST',method='do_POST'))
  request=self.Handler();code,value=request.do_GET()
  self.assertEqual(code,200);self.assertFalse(value['settings']['enabled']);self.assertEqual(self.events.count('outer-get'),8)
  self.events.clear();self.assertEqual(self.Handler('/base').do_POST(),(200,{'base':'post'}))
  self.assertEqual(self.events.count('outer-post'),8);self.assertEqual(self.events[-1],'base-post')
 def test_repair_only_missing_get_keeps_current_post_and_existing_routes(self):
  self.install();self.outer_post();post=self.Handler.do_POST
  self.Handler.do_GET=self.base_get;self.install()
  self.assertIs(self.Handler.do_POST,post);self.assertIs(self.Handler.do_GET.__wrapped__,self.base_get)
  self.assertEqual(self.Handler().do_GET()[0],200);self.assertEqual(self.Handler('/base').do_GET(),(200,{'base':'get'}))
 def test_repair_only_missing_post_keeps_current_get_and_auth_guard(self):
  self.install();self.outer_get();get=self.Handler.do_GET
  self.Handler.do_POST=self.base_post;self.install()
  self.assertIs(self.Handler.do_GET,get);self.assertIs(self.Handler.do_POST.__wrapped__,self.base_post)
  request=self.Handler(body={'enabled':True,'targetTime':'21:00','applyToNewAccounts':True});request.headers['X-Companion-Nonce']='wrong'
  self.assertEqual(request.do_POST()[0],403);self.assertFalse(daily.settings()['enabled'])
 def test_class_flags_alone_cannot_hide_removed_routes(self):
  self.install();self.assertTrue(self.Handler._daily_reset_sync_installed)
  self.Handler.do_GET=self.base_get;self.Handler.do_POST=self.base_post;self.install()
  self.assertEqual(self.Handler().do_GET()[0],200)
  self.assertEqual(self.Handler('/base').do_POST(),(200,{'base':'post'}))
 def test_config_only_post_keeps_host_origin_and_nonce_guards_after_reloads(self):
  self.install();self.outer_get();self.outer_post();importlib.reload(daily);self.install()
  body={'enabled':True,'targetTime':'21:00','applyToNewAccounts':False}
  for failure in ('host','origin','nonce'):
   request=self.Handler(body=body)
   if failure=='host':request.permitted=False
   if failure=='origin':request.headers['Origin']='https://untrusted.invalid'
   if failure=='nonce':request.headers['X-Companion-Nonce']='incorrect'
   with patch.object(daily,'save_settings') as save:self.assertEqual(request.do_POST()[0],403);save.assert_not_called()
  request=self.Handler(body=body);code,value=request.do_POST()
  self.assertEqual(code,200);self.assertTrue(value['saved']);self.assertEqual(daily.settings(),body)
 def test_get_rejects_untrusted_host_before_reading_preferences(self):
  self.install();request=self.Handler();request.permitted=False
  with patch.object(daily,'_public',side_effect=AssertionError('No private settings read')):self.assertEqual(request.do_GET()[0],403)
 def test_client_abort_during_get_reply_is_one_write_not_a_preferences_failure(self):
  self.install();request=self.Handler();failure=ConnectionAbortedError(10053,'synthetic browser cancelled reply');request.reply_failure=failure
  with self.assertRaises(ConnectionAbortedError) as caught:request.do_GET()
  self.assertIs(caught.exception,failure);self.assertEqual(len(request.replies),1);self.assertEqual(request.replies[0][0],200)
 def test_real_preferences_read_error_stays_a_single_server_error(self):
  self.install();request=self.Handler()
  with patch.object(daily,'_public',side_effect=OSError('synthetic storage failure')):code,value=request.do_GET()
  self.assertEqual(code,500);self.assertIn('preferences could not be read',value['error']);self.assertEqual(len(request.replies),1)
 def test_post_storage_error_and_disconnected_reply_are_not_retried(self):
  self.install();request=self.Handler(body={'enabled':False,'targetTime':None,'applyToNewAccounts':True});request.reply_failure=ConnectionAbortedError(10053,'synthetic disconnect')
  with patch.object(daily,'save_settings',side_effect=OSError('synthetic disk failure')):
   with self.assertRaises(ConnectionAbortedError):request.do_POST()
  self.assertEqual(len(request.replies),1);self.assertEqual(request.replies[0][0],500)
 def test_chain_method_extension_is_bounded_and_preserves_get_default(self):
  self.install();self.outer_get();self.outer_post()
  self.assertTrue(get_route_chain.contains(self.Handler,daily.__name__,'install.<locals>.do_GET'))
  self.assertTrue(get_route_chain.contains(self.Handler,daily.__name__,'install.<locals>.do_POST','do_POST'))
  self.assertFalse(get_route_chain.contains(self.Handler,daily.__name__,'install.<locals>.do_POST','do_DELETE'))
  def cyclic(request):raise AssertionError('Chain inspection cannot execute routes')
  cyclic.__wrapped__=cyclic;self.Handler.do_POST=cyclic
  self.assertFalse(get_route_chain.contains(self.Handler,'missing','handler','do_POST'))

if __name__=='__main__':unittest.main()
