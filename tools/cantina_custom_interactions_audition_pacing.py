"""Add silence BETWEEN utterances without altering speech timing."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--gap',type=float,default=.8);a=p.parse_args();d=json.loads((a.directory/'audition.json').read_text());d['turnGapSeconds']=a.gap
assert d['engine'].get('postprocess',{}).get('tempo',1)==1, 'Time-stretched source is prohibited'
assert all(not r.get('pacingApplied') for r in d['generatedEntries']), 'Time-stretched source is prohibited'
silence=a.directory/'turn-pause.mp3';subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','anullsrc=r=24000:cl=mono','-t',str(a.gap),'-codec:a','libmp3lame','-b:a','96k',str(silence)],check=True)
for scene in range(1,(len(d['generatedEntries'])+2)//3+1):
 rows=d['generatedEntries'][(scene-1)*3:scene*3];names=[]
 for i,r in enumerate(rows):
  if i:names.append(silence.name)
  names.append(r['file'])
 listing=a.directory/('scene-'+str(scene)+'.txt');listing.write_text(''.join("file '"+n+"'\n" for n in names));subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(listing),'-codec:a','copy',str(a.directory/('generated-exchange-'+str(scene)+'.mp3'))],check=True)
(a.directory/'audition.json').write_text(json.dumps(d,indent=2),encoding='utf8');print(json.dumps({'turnGapSeconds':a.gap,'durations':[r['duration'] for r in d['generatedEntries']]}))
