"""Loopback-only isolated fixture; read-only allowlist, no helper/game/API routes."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import mimetypes,json,re,sys
ROOT=Path(__file__).resolve().parents[1];ACTOR=ROOT.parent/'swgoh-cantina-patrons';VENDOR=Path('E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules/three');WORK=ROOT/'work/roster-room-animated-idles'
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  p=self.path.split('?')[0];f=None
  if p=='/starwars/review/':f=WORK/'review.html'
  elif p.startswith('/starwars/assets/roster-room-animated-idles/'):
   base=ROOT/'assets/roster-room-animated-idles';f=base/p.removeprefix('/starwars/assets/roster-room-animated-idles/')
   if not f.resolve().is_relative_to(base.resolve()):f=None
  elif re.fullmatch(r'/starwars/source-models/[a-z0-9_]+\.glb',p):f=ACTOR/'assets/cantina/avatars'/Path(p).name
  elif p.startswith('/starwars/vendor/three/'):
   f=VENDOR/p.removeprefix('/starwars/vendor/three/')
   if not f.resolve().is_relative_to(VENDOR.resolve()):f=None
  if not f or not f.is_file():self.send_error(404);return
  data=f.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if f.suffix in ['.mjs','.js'] else mimetypes.guess_type(f)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,fmt,*args):
  with (WORK/'requests.log').open('a',encoding='utf8') as f:f.write(self.address_string()+' '+fmt%args+'\n')
if __name__=='__main__':
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);(WORK/'server.json').write_text(json.dumps({'port':server.server_port}));print(server.server_port,flush=True)
 try:server.serve_forever()
 finally:server.server_close()
