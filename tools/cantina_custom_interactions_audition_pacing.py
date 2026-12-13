"""Pitch-preserving audition pacing and real pauses between conversation turns."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--gap',type=float,default=.8);a=p.parse_args();d=json.loads((a.directory/'audition.json').read_text());d['turnGapSeconds']=a.gap
for row in d['generatedEntries']:
 target=2.2 if row['speaker']=='OLDBENKENOBI' else 1.85;words=len(re.findall(r"\b[\w']+\b",row['text']));desired=words/target
 ratio=min(1,row['duration']/desired)
 if ratio<.98 and not row.get('pacingApplied'):
  old=a.directory/row['file'];identity={**row['identity'],'deliveryTargetWordsPerSecond':target,'additionalTempo':ratio,'pacingAlgorithm':'rubberband-pitch-1-v1'};key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest();file=key+'.mp3';out=a.directory/file
  subprocess.run(['ffmpeg','-v','error','-y','-i',str(old),'-af','rubberband=tempo='+str(ratio)+':pitch=1','-codec:a','libmp3lame','-b:a','96k',str(out)],check=True)
  duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(out)],text=True))
  row.update(id=key,file=file,identity=identity,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),duration=duration,pacingApplied=True,baseGeneratedFile=old.name)
silence=a.directory/'turn-pause.mp3';subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','anullsrc=r=24000:cl=mono','-t',str(a.gap),'-codec:a','libmp3lame','-b:a','96k',str(silence)],check=True)
for scene in [1,2]:
 rows=d['generatedEntries'][(scene-1)*3:scene*3];names=[]
 for i,r in enumerate(rows):
  if i:names.append(silence.name)
  names.append(r['file'])
 listing=a.directory/('scene-'+str(scene)+'.txt');listing.write_text(''.join("file '"+n+"'\n" for n in names));subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(listing),'-codec:a','libmp3lame','-b:a','96k',str(a.directory/('generated-exchange-'+str(scene)+'.mp3'))],check=True)
(a.directory/'audition.json').write_text(json.dumps(d,indent=2),encoding='utf8');print(json.dumps({'turnGapSeconds':a.gap,'durations':[r['duration'] for r in d['generatedEntries']]}))
