"""Loopback-only file allowlist for one original-skin GPU fixture."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import mimetypes,re,json
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-skin-recovery';ACTOR=ROOT.parent/'swgoh-cantina-patrons';VENDOR=Path('E:/codex/2026-12-12/swgoh-local-testing/outputs/swgoh-browser/node_modules/three')
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  path=self.path.split('?')[0];p=None
  for prefix,base in [('/starwars/assets/roster-room-skin-recovery/',ROOT/'assets/roster-room-skin-recovery'),('/starwars/vendor/three/',VENDOR),('/starwars/evidence/',WORK/'review-inputs')]:
   if path.startswith(prefix):
    candidate=base/path.removeprefix(prefix)
    if candidate.resolve().is_relative_to(base.resolve()):p=candidate
  if path=='/starwars/assets/roster-room-animated-idles/player.mjs':p=ROOT/'assets/roster-room-animated-idles/player.mjs'
  if path=='/starwars/review/':p=WORK/'review.html'
  if re.fullmatch(r'/starwars/source-models/[a-z0-9_]+\.glb',path):p=ACTOR/'assets/cantina/avatars'/Path(path).name
  if not p or not p.is_file():self.send_error(404);return
  data=p.read_bytes();self.send_response(200);self.send_header('Content-Type','text/javascript' if p.suffix in ['.js','.mjs'] else mimetypes.guess_type(p)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,fmt,*args):
  with (WORK/'requests.log').open('a',encoding='utf8') as f:f.write(fmt%args+'\n')
if __name__=='__main__':
 s=ThreadingHTTPServer(('127.0.0.1',0),Handler);(WORK/'server.json').write_bytes(json.dumps({'port':s.server_port,'status':'running'}).encode());print(s.server_port,flush=True)
 try:s.serve_forever()
 finally:s.server_close()
