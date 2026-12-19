"""GET-only loopback numeric/visual source fixture, no API endpoints."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import mimetypes,json
ROOT=Path(__file__).resolve().parents[1];OTHER=ROOT.parent/'swgoh-quest-overlay';WORK=ROOT/'work/roster-room-owned-idle-bindings';VENDOR=Path('E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules/three')
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  u=self.path.split('?')[0];p=None
  for prefix,base in [('/assets/roster-room-owned-idle-bindings/',ROOT/'assets/roster-room-owned-idle-bindings'),('/vendor/',VENDOR),('/evidence/',WORK/'review-inputs')]:
   if u.startswith(prefix):
    q=base/u.removeprefix(prefix)
    if q.resolve().is_relative_to(base.resolve()):p=q
  if u=='/':p=WORK/'review.html'
  if u=='/player.mjs':p=OTHER/'assets/roster-room-animated-idles/player.mjs'
  if u in ['/models/anakinknight.glb','/models/leia_princess.glb']:p=ROOT/'assets/cantina/avatars'/Path(u).name
  if not p or not p.is_file():self.send_error(404);return
  b=p.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if p.suffix in ['.js','.mjs'] else mimetypes.guess_type(p)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def log_message(self,*args):pass
if __name__=='__main__':
 server=HTTPServer(('127.0.0.1',0),Handler);WORK.mkdir(parents=True,exist_ok=True);(WORK/'server.json').write_text(json.dumps({'port':server.server_port}));print(server.server_port,flush=True)
 try:server.serve_forever()
 finally:server.server_close()
