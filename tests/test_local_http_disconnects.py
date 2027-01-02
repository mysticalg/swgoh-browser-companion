"""Response-output disconnects only; no companion, credentials or game RPCs.

The TCP fixture owns an ephemeral loopback server and gates the body until its
client has closed with RST. It never contacts the running Companion listener.
"""
import errno,http.client,io,json,select,socket,struct,sys,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import local_http

DISCONNECTS=(ConnectionAbortedError,ConnectionResetError,BrokenPipeError)

def fake_server():
 return SimpleNamespace(socket=SimpleNamespace(listen=Mock()),state={'busy':True,'session':object(),'job':{'running':True,'id':'fixture-job'}},shutdown=Mock(),server_close=Mock())

def fake_handler_type():
 class Handler:
  def __init__(self,stage=None,failure=None):
   self.stage=stage;self.failure=failure;self.responses=[];self.headers=[];self.writes=[];self.end_calls=0;self.close_connection=False
   self.wfile=SimpleNamespace(write=self.write)
  def send_response(self,code):self.responses.append(code)
  def send_header(self,name,value):self.headers.append((name,value))
  def end_headers(self):
   self.end_calls+=1
   self.send_header('X-Original-End-Headers','preserved')
   if self.stage=='headers':raise self.failure
   self.writes.append(b'fixture headers')
  def write(self,data):
   self.writes.append(data)
   if self.stage=='body':raise self.failure
   return len(data)
 return Handler


class JsonDisconnectTests(unittest.TestCase):
 def test_successful_json_retains_status_headers_body_and_original_header_handler(self):
  Handler=fake_handler_type();local_http.configure(fake_server(),Handler);handler=Handler()
  data={'message':'May the Force be with you \u2b50','values':[1,True,None]}
  self.assertIsNone(handler.reply(data,202))
  self.assertEqual(handler.responses,[202]);self.assertEqual(handler.end_calls,1)
  headers=dict(handler.headers);body=json.dumps(data).encode()
  self.assertEqual(headers['Content-Type'],'application/json')
  self.assertEqual(headers['Cache-Control'],'no-store')
  self.assertEqual(headers['Content-Length'],str(len(body)))
  self.assertEqual(headers['X-Original-End-Headers'],'preserved')
  self.assertEqual(handler.writes,[b'fixture headers',body]);self.assertEqual(json.loads(body),data)
  self.assertFalse(handler.close_connection);self.assertFalse(getattr(handler,'_peer_disconnected',False))

 def test_three_disconnect_types_during_header_or_body_output_close_without_retry(self):
  for configured in (False,True):
   for stage in ('headers','body'):
    for error_type in DISCONNECTS:
     with self.subTest(configured=configured,stage=stage,error=error_type.__name__):
      Handler=fake_handler_type()
      if configured:local_http.configure(fake_server(),Handler)
      handler=Handler(stage,error_type('fixture peer closed'))
      local_http.send_json(handler,{'ok':True},200)
      self.assertTrue(handler.close_connection);self.assertTrue(handler._peer_disconnected)
      self.assertEqual(handler.responses,[200]);self.assertEqual(handler.end_calls,1)
      self.assertEqual(len(handler.writes),0 if stage=='headers' else 2)
      self.assertEqual(sum(part.startswith(b'{') for part in handler.writes),int(stage=='body'))

 def test_direct_header_flush_is_quiet_for_options_and_static_responses(self):
  for error_type in DISCONNECTS:
   with self.subTest(error=error_type.__name__):
    Handler=fake_handler_type();local_http.configure(fake_server(),Handler)
    handler=Handler('headers',error_type('fixture peer closed'))
    handler.send_response(204);handler.end_headers()
    self.assertEqual(handler.responses,[204]);self.assertEqual(handler.end_calls,1)
    self.assertEqual(handler.writes,[]);self.assertTrue(handler.close_connection);self.assertTrue(handler._peer_disconnected)

 def test_json_serialization_errors_propagate_before_any_response_io(self):
  circular={};circular['same']=circular
  for data,error_type in [({'unsupported':set()},TypeError),(circular,ValueError)]:
   with self.subTest(error=error_type.__name__):
    Handler=fake_handler_type();local_http.configure(fake_server(),Handler)
    handler=Handler('body',ConnectionAbortedError('must not reach output'))
    with self.assertRaises(error_type):handler.reply(data)
    self.assertEqual(handler.responses,[]);self.assertEqual(handler.headers,[]);self.assertEqual(handler.writes,[])

 def test_unrelated_transport_and_header_application_errors_are_not_hidden(self):
  for stage in ('headers','body'):
   for failure in (OSError(errno.EIO,'fixture genuine I/O error'),RuntimeError('fixture application error'),ValueError('fixture invalid header')):
    with self.subTest(stage=stage,error=type(failure).__name__):
     Handler=fake_handler_type();local_http.configure(fake_server(),Handler);handler=Handler(stage,failure)
     with self.assertRaises(type(failure)) as raised:handler.reply({'ok':True})
     self.assertIs(raised.exception,failure);self.assertFalse(getattr(handler,'_peer_disconnected',False))

 def test_configuration_is_idempotent_and_keeps_active_jobs_and_sessions_untouched(self):
  server=fake_server();state=server.state;session=state['session'];job=state['job'];Handler=fake_handler_type()
  local_http.configure(server,Handler)
  installed=(Handler.reply,Handler.end_headers,Handler.copyfile)
  local_http.configure(server,Handler)
  self.assertEqual((Handler.reply,Handler.end_headers,Handler.copyfile),installed)
  server.socket.listen.assert_called_once_with(local_http.ASSET_BACKLOG)
  self.assertIs(server.state,state);self.assertTrue(state['busy']);self.assertIs(state['session'],session)
  self.assertIs(state['job'],job);self.assertEqual(job,{'running':True,'id':'fixture-job'})
  server.shutdown.assert_not_called();server.server_close.assert_not_called()
  output=io.BytesIO();Handler().copyfile(io.BytesIO(b'unchanged static bytes'),output)
  self.assertEqual(output.getvalue(),b'unchanged static bytes')


class LiveLoopbackDisconnectTests(unittest.TestCase):
 def test_reset_client_has_no_request_traceback_and_next_json_request_succeeds(self):
  headers_sent=threading.Event();release_body=threading.Event();request_done=threading.Event()
  reset_seen=threading.Event();write_error_seen=threading.Event();abort_thread_done=threading.Event();health_thread_done=threading.Event();errors=[];outcomes=[];paths={}

  class ObservedWriter:
   def __init__(self,stream,handler):self.stream=stream;self.handler=handler
   def __getattr__(self,name):return getattr(self.stream,name)
   def write(self,data):
    try:return self.stream.write(data)
    except DISCONNECTS:
     if self.handler.path=='/abort':write_error_seen.set()
     raise

  class Handler(BaseHTTPRequestHandler):
   def setup(self):super().setup();self.wfile=ObservedWriter(self.wfile,self)
   def log_message(self,*args):pass
   def end_headers(self):
    super().end_headers()
    if self.path=='/abort':
     headers_sent.set()
     if not release_body.wait(5):raise AssertionError('Fixture did not release its response body')
     readable,_,_=select.select([self.connection],[],[],3)
     if not readable:raise AssertionError('Fixture peer reset was not observed')
     try:
      if self.connection.recv(1,socket.MSG_PEEK)!=b'':raise AssertionError('Unexpected client data after response headers')
     except DISCONNECTS:pass
     reset_seen.set()
   def do_GET(self):
    paths[self.connection]=self.path
    try:self.reply({'ok':True,'payload':'x'*65536} if self.path=='/abort' else {'ok':True,'health':'ready'})
    finally:
     outcomes.append((self.path,getattr(self,'_peer_disconnected',False),self.close_connection))
     if self.path=='/abort':request_done.set()

  class Server(ThreadingHTTPServer):
   daemon_threads=True
   def process_request_thread(self,request,client_address):
    try:super().process_request_thread(request,client_address)
    finally:(abort_thread_done if paths.get(request)=='/abort' else health_thread_done).set()
   def handle_error(self,request,client_address):
    failure=sys.exception();errors.append(type(failure).__name__+': '+str(failure))

  server=Server(('127.0.0.1',0),Handler);local_http.configure(server,Handler)
  worker=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.01},daemon=True);worker.start()
  client=None;health=None
  try:
   client=socket.create_connection(server.server_address,timeout=3);client.settimeout(3)
   client.sendall(b'GET /abort HTTP/1.0\r\nHost: loopback-fixture\r\n\r\n')
   header=b''
   while b'\r\n\r\n' not in header:
    part=client.recv(4096)
    if not part:raise AssertionError('Fixture server closed before its headers')
    header+=part
   self.assertIn(b'200',header.split(b'\r\n',1)[0]);self.assertTrue(headers_sent.wait(1))
   linger=struct.pack('HH',1,0) if sys.platform=='win32' else struct.pack('ii',1,0)
   client.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,linger);client.close();client=None;release_body.set()
   self.assertTrue(request_done.wait(5),'The aborted response handler did not finish')
   self.assertTrue(abort_thread_done.wait(5),'The aborted HTTP request thread did not finish cleanup')
   self.assertTrue(reset_seen.is_set());self.assertTrue(write_error_seen.is_set(),'The fixture must exercise a real socket output failure')
   self.assertIn(('/abort',True,True),outcomes)
   health=http.client.HTTPConnection(*server.server_address,timeout=3);health.request('GET','/health')
   response=health.getresponse();self.assertEqual(response.status,200)
   self.assertEqual(json.loads(response.read()),{'ok':True,'health':'ready'})
   self.assertTrue(health_thread_done.wait(3),'The healthy HTTP request thread did not finish')
   self.assertEqual(errors,[],'A normal peer disconnect must not reach server.handle_error')
  finally:
   release_body.set()
   if client is not None:client.close()
   if health is not None:health.close()
   server.shutdown();server.server_close();worker.join(3)
  self.assertFalse(worker.is_alive())

if __name__=='__main__':unittest.main()
