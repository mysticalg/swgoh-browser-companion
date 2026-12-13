"""Decode the actual exported audition MP3s; record content hashes and audio quality."""
import argparse,array,hashlib,json,math,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();d=json.loads((a.directory/'audition.json').read_text());checks=[]
for row in d['generatedEntries']:
 file=a.directory/row['file'];raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(file),'-ac','1','-ar','24000','-f','f32le','-']);samples=array.array('f');samples.frombytes(raw);duration=len(samples)/24000;peak=max(abs(x) for x in samples);rms=math.sqrt(sum(x*x for x in samples)/len(samples));clipped=sum(abs(x)>=.999 for x in samples)/len(samples)
 digest=hashlib.sha256(file.read_bytes()).hexdigest();assert digest==row['sha256'];assert .2<duration<30 and rms>.003 and clipped<.01
 checks.append({'speaker':row['speaker'],'file':row['file'],'sha256':digest,'duration':duration,'peak':peak,'rms':rms,'clippedFraction':clipped,'text':row['text'],'textVerification':'Intended text retained in the generation manifest; speech transcription checked separately.','speakerMatch':'Voice reference evidence retained; see audition approval metadata. New character voices remain unapproved','timeStretch':row['identity']['engine'].get('postprocess',{}).get('timeStretch',False)})
result={'schema':'cantina-audition-checks/v1','passed':True,'entries':checks,'turnGapSeconds':d.get('turnGapSeconds',0),'liveSpeechEnabled':False};(a.directory/'audio-checks.json').write_text(json.dumps(result,indent=2));print(json.dumps({'passed':True,'checkedLines':len(checks),'audioSeconds':sum(x['duration'] for x in checks)}))
