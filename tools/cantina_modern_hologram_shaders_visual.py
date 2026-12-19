"""Presented PNG checks, unchanged non-target controls and literal ROI crops."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
from PIL import Image
import numpy as np
OUT=ROOT/'work/cantina-modern-hologram-shaders'
def run():
 p=json.loads((OUT/'browser-proof.json').read_text());before=np.array(Image.open(OUT/'00-fallback.png').convert('RGB'));after=np.array(Image.open(OUT/'01-native-t0.png').convert('RGB'));later=np.array(Image.open(OUT/'02-native-t1.5.png').convert('RGB'));restored=np.array(Image.open(OUT/'03-restored.png').convert('RGB'));delta=abs(after.astype(int)-before.astype(int)).max(2);mask=np.zeros(delta.shape,bool);mask[:70]=True
 for r in p['frames'][1]['regions']:
  x0,y0=np.floor(r['min']).astype(int);x1,y1=np.ceil(r['max']).astype(int);mask[y0:y1,x0:x1]=True
 outside=int(delta[~mask].max());changed=int((delta>0).sum());assert outside==0,(outside,int((delta[~mask]>0).sum()));assert changed>1000
 restoreDelta=abs(before.astype(int)-restored.astype(int)).max();assert restoreDelta==0,restoreDelta
 image=Image.open(OUT/'04-presented-numeric.png').convert('RGB');last=p['numeric']['cases'][-1]
 for sample in last['points']:
  actual=image.getpixel((sample['x'],63-sample['y']));assert all(abs(actual[c]-sample['presentedExpected'][c])<=1 for c in range(3)),(actual,sample)
 for id,label in [('3677','687-planet'),('3808','821-lock')]:
  r=next(r for r in p['frames'][1]['regions'] if r['rendererId']==id);box=tuple(np.floor(r['min']).astype(int))+tuple(np.ceil(r['max']).astype(int))
  for filename,tag in [('00-fallback.png','before'),('01-native-t0.png','after')]:Image.open(OUT/filename).crop(box).save(OUT/f'{label}-{tag}.png')
 report=dict(changedPixels=changed,nonTargetControlPixels=int((~mask).sum()),nonTargetMaxByteDifference=outside,restoredMaxByteDifference=int(restoreDelta),nativeTimeChangedPixels=int(np.any(later!=after,axis=2)[70:].sum()),presentedPNGMatchesNativeBlend=True,scope='Fixed source camera/time, exact PNG bytes. No recoloring or fitted bloom; ROI crops only.')
 (OUT/'visual-proof.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':run()
