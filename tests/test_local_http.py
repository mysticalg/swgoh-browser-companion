import io,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from local_http import configure,copy_static,ASSET_BACKLOG

class LocalHttpTests(unittest.TestCase):
 def test_configuration_is_idempotent_without_stopping_server_or_accepted_connections(self):
  server=SimpleNamespace(socket=SimpleNamespace(listen=Mock()))
  class Handler:pass
  configure(server,Handler);configure(server,Handler);server.socket.listen.assert_called_once_with(ASSET_BACKLOG)
  out=io.BytesIO();Handler().copyfile(io.BytesIO(b'actual asset bytes'),out);self.assertEqual(out.getvalue(),b'actual asset bytes')
 def test_only_normal_browser_disconnects_are_suppressed(self):
  for error in (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):
   output=SimpleNamespace(write=Mock(side_effect=error('browser closed')));copy_static(io.BytesIO(b'data'),output)
  with self.assertRaises(OSError):copy_static(io.BytesIO(b'data'),SimpleNamespace(write=Mock(side_effect=OSError('real file error'))))

if __name__=='__main__':unittest.main()
