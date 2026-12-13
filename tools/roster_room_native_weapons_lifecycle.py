"""Pin original SaberTrailOn lifecycle; never executes the game/native methods."""
import json,hashlib
from pathlib import Path
import cantina_modern_home_state_probe as probe
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-native-weapons/families/lifecycle';OUT=ROOT/'assets/roster-room-native-weapons-families/lifecycle'
def main():
 probe.WORK=WORK;pe=probe.NativePE(unwind=False);meta=probe.Metadata();methods=meta.methods(7031,pe);animation=meta.methods(25396,pe);rows=[]
 for name,begin,end in [('Start',0x1227720,0x1227880),('OnEnable',0x1227880,0x1227a50),('Update',0x1227a50,0x1227ab0)]:
  r=probe.excerpt(pe,begin,end);r['sourcePath']='GameAssembly.dll';r['methodName']=name;rows.append(r)
 record={'schema':'native-saber-trail-lifecycle/v1','metadataSha256':hashlib.sha256(meta.raw).hexdigest(),'type':methods,'animationMethods':[m for m in animation['methods'] if m['name'] in ['Play','IsPlaying']],'spans':rows,'verified':'OnEnable resets trail and activated latch; Update checks named Animation.IsPlaying and enables trail once false; no Animation.Play call in these spans','unproved':'Actual actor/Home caller selecting ignition clips, full Unity activation order, original TronTrail geometry/audio','rosterPresentation':'APP-authored requested lit display invokes ONLY the original designated on-clip when present, while preserving native hierarchy/emission flags; otherwise original autoplay remains. Not a claim native Home FSM was replayed.'}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'saber-trail-on.json').write_bytes((json.dumps(record,separators=(',',':'))+'\n').encode())
if __name__=='__main__':main()
