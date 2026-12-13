"""Bounded loopback review; only new package, pinned dependencies and Three vendor."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import json,mimetypes
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/ship-hangar-tie-silencer';ACTOR=ROOT.parent/'swgoh-cantina-patrons';VENDOR=Path('E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules/three')
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  u=self.path.split('?')[0];p=None
  for prefix,base in [('/starwars/assets/ship-hangar-tie-silencer/',ROOT/'assets/ship-hangar-tie-silencer'),('/starwars/assets/ship-hangar/textures/',ACTOR/'assets/ship-hangar/textures'),('/starwars/vendor/',VENDOR/'build')]:
   if u.startswith(prefix):
    f=base/u.removeprefix(prefix)
    if f.resolve().is_relative_to(base.resolve()):p=f
  if u=='/starwars/review/':p=WORK/'review.html'
  if u in ['/starwars/deps/'+f for f in ['view.mjs','materials.mjs','projection.mjs']]:p=ACTOR/'ship-hangar'/Path(u).name
  if not p or not p.is_file():self.send_error(404);return
  raw=p.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if p.suffix in ['.js','.mjs'] else mimetypes.guess_type(p)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def log_message(self,fmt,*args):pass
if __name__=='__main__':
 s=HTTPServer(('127.0.0.1',0),Handler);print(s.server_port,flush=True)
 try:s.serve_forever()
 finally:s.server_close()
