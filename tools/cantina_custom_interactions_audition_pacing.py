"""Add silence BETWEEN utterances without altering speech timing."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--gap',type=float,default=.8);a=p.parse_args();d=json.loads((a.directory/'audition.json').read_text());d['turnGapSeconds']=a.gap
assert d['engine'].get('postprocess',{}).get('tempo',1)==1, 'Time-stretched source is prohibited'
assert all(not r.get('pacingApplied') for r in d['generatedEntries']), 'Time-stretched source is prohibited'
import wave
for scene in range(1,(len(d['generatedEntries'])+2)//3+1):
 rows=d['generatedEntries'][(scene-1)*3:scene*3];pcm=[]
 for i,r in enumerate(rows):
  if i:pcm.append(bytes(round(a.gap*24000)*2))
  pcm.append(subprocess.check_output(['ffmpeg','-v','error','-i',str(a.directory/r['file']),'-ar','24000','-ac','1','-f','s16le','-']))
 target=a.directory/('generated-exchange-'+str(scene)+'.wav')
 with wave.open(str(target),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b''.join(pcm))
 # WAV assembly preserves decoded PCM timing and avoids MP3 concat timestamps.
 subprocess.run(['ffmpeg','-v','error','-y','-i',str(target),'-codec:a','libmp3lame','-b:a','96k',str(target.with_suffix('.mp3'))],check=True)
(a.directory/'audition.json').write_text(json.dumps(d,indent=2),encoding='utf8');print(json.dumps({'turnGapSeconds':a.gap,'durations':[r['duration'] for r in d['generatedEntries']]}))
