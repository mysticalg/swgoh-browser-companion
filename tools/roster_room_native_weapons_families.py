"""Recover every exact audited source effect, without changing the four-rig release.

Phase1 writes new per-model original receipts and a work index only. The runtime
projection/atomic source hash change is a separate explicit compilation step.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,hashlib,gc,argparse
from pathlib import Path
import roster_room_native_weapons_source as source
ROOT=source.ROOT;CANONICAL=source.OUT;WORK=ROOT/'work/roster-room-native-weapons/families';OUT=WORK/'stage'
source.OUT=OUT;source.WORK=WORK
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(path,row):source.dump(path,row)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=0);args=parser.parse_args()
 catalogue=json.loads((ROOT/'assets/roster-room-source-evidence/catalogue.json').read_text())['models'];audit=json.loads((CANONICAL/'audit.json').read_text());rows=[];wanted=[m['modelKey'] for m in audit['models'] if m['effects']]
 if args.limit:wanted=wanted[:args.limit]
 for i,key in enumerate(wanted):
  file=OUT/'source-records'/(key+'.json')
  try:
   if file.exists():
    original=json.loads(file.read_text());assert original['modelSha256']==catalogue[key]['modelSha256'];assert original['sourceBundleSha256']==catalogue[key]['sourceBundleSha256']
   else:
    try:original=source.recover(key,catalogue[key],True)
    except FileNotFoundError:original=source.recover(key,catalogue[key],True,include_animation=True)
    dump(file,original)
   rows.append(dict(modelKey=key,definitions=catalogue[key]['definitions'],modelSha256=original['modelSha256'],sourceBundleSha256=original['sourceBundleSha256'],file=str(file.relative_to(OUT)).replace('\\','/'),sha256=sha(file.read_bytes()),effects=len(original['effects']),status='original-effect-source-recovered'))
   print(i+1,len(wanted),key,len(original['effects']),flush=True)
  except Exception as e:
   rows.append(dict(modelKey=key,modelSha256=catalogue[key]['modelSha256'],status='source-recovery-unavailable',error=type(e).__name__,reason=str(e)[:200]));print('UNAVAILABLE',key,type(e).__name__,str(e)[:160],flush=True)
  dump(WORK/'index.json',dict(schema='native-roster-weapon-family-source/v1',candidateModels=len(wanted),models=rows));gc.collect()
 print('DONE',len(rows),sum(r['status']=='original-effect-source-recovered' for r in rows),flush=True)
if __name__=='__main__':main()
