"""Manifest exact staged new files and immutable helper dependencies."""
import json,hashlib,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-loop-playback';BASE='19fbd4acc591f69c065cbcb9d4afd893f279e081';SELF='work/roster-room-loop-playback/inventory.json'
sha=lambda b:hashlib.sha256(b).hexdigest()
def allowed(p):return p.startswith(('assets/roster-room-loop-playback/','work/roster-room-loop-playback/','tools/roster_room_loop_playback','tests/roster-room-loop-playback','tests/test_roster_room_loop_playback')) or p=='docs/roster-room-loop-playback.md'
def main():
 files=[]
 for row in subprocess.check_output(['git','diff','--cached','--name-status'],cwd=ROOT,text=True).splitlines():
  status,p=row.split('\t');assert status=='A' and allowed(p),(status,p)
  if p==SELF:continue
  raw=subprocess.check_output(['git','show',':'+p],cwd=ROOT);disk=(ROOT/p).read_bytes();files.append(dict(file=p,bytes=len(raw),sha256=sha(raw),workingSha256=sha(disk)))
 inputs=[]
 for name in ['roster_room_animated_idles_source.py','roster_room_animated_idles_export.py','roster_room_animated_idles_finalize.py','roster_room_skin_recovery_export.py','roster_room_skin_recovery_native.py','cantina_modern_home_state_probe.py','cantina_modern_engine_globals_probe.py']:
  p='tools/'+name;raw=subprocess.check_output(['git','show',BASE+':'+p],cwd=ROOT);disk=(ROOT/p).read_bytes();assert raw==disk or raw==disk.replace(b'\r\n',b'\n');inputs.append(dict(file=p,commit=BASE,sha256=sha(raw),workingSha256=sha(disk)))
 by={x['file']:x for x in files};catalogue=by['assets/roster-room-loop-playback/catalogue.json'];result=dict(baseCommit=BASE,branch='codex/roster-room-loop-playback',catalogueSha256=catalogue['sha256'],files=files,immutableHelperInputs=inputs,inventoryExcludesItself=True,checks=dict(jsTests=4,pythonTests=3,nativeTimeGoldens=406,nativeTimeMaxUlpError=0,sourceCases=23,oldFlags=22,requestedLabels=14,nativeLoopCorrectionsImplemented=0,sourceWeightedMaxError=1.7074049796228508e-7,browserNativeBoundaryMaxError=9.94437414636451e-8,diffCheck='passed',browserServerStopped=True),boundaries=dict(verified='Original looping flags/endpoint pairs, no LoopBlend flag for two, native forward rate0 time leaf; immutable source matrices',presentation='Explicit raw-source-repeat, selected authored state/defaults, left-sample hold and optional APP phase',unproved='Full native LoopBlend/Animator/IK/finger/current parameter and time-quantization composition'),finalCommit='The local commit containing this inventory, reported after commit; no self-referential hash.')
 for row in files:
  if row['file'].startswith(('assets/','work/')):assert row['sha256']==row['workingSha256'],row['file']
 (WORK/'inventory.json').write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps(dict(files=len(files)+1,catalogueSha256=result['catalogueSha256'],bytesExcludingInventory=sum(x['bytes'] for x in files))))
if __name__=='__main__':main()
