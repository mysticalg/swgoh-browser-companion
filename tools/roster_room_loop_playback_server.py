"""One loopback static fixture; original inputs and new namespace are GET-only."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import re,mimetypes
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-loop-playback';ACTOR=ROOT.parent/'swgoh-cantina-patrons';VENDOR=Path('E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules/three')
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  u=self.path.split('?')[0];p=None
  for prefix,base in [('/starwars/assets/roster-room-loop-playback/',ROOT/'assets/roster-room-loop-playback'),('/starwars/assets/roster-room-animated-idles/',ROOT/'assets/roster-room-animated-idles'),('/starwars/vendor/',VENDOR),('/starwars/probes/',WORK/'probes')]:
   if u.startswith(prefix):
    f=base/u.removeprefix(prefix)
    if f.resolve().is_relative_to(base.resolve()):p=f
  if u=='/starwars/review/':p=WORK/'review.html'
  if re.fullmatch(r'/starwars/source-models/(bossk|geonosian_soldier)\.glb',u):p=ACTOR/'assets/cantina/avatars'/Path(u).name
  if not p or not p.is_file():self.send_error(404);return
  raw=p.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if p.suffix in ['.js','.mjs'] else mimetypes.guess_type(p)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def log_message(self,*args):pass
if __name__=='__main__':
 s=HTTPServer(('127.0.0.1',0),Handler);print(s.server_port,flush=True)
 try:s.serve_forever()
 finally:s.server_close()
