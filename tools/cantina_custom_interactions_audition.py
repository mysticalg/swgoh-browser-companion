"""Small, explicitly unapproved Chatterbox audition. Never enables live speech.

Run on DAVE-DESKTOP in its existing Chatterbox Python environment. Source clips
come from the user's named soundboard. The audition uses original custom text;
source and generated audio remain distinct and privately cached.
"""
import argparse,hashlib,importlib.metadata,json,os,random,subprocess,time,urllib.request,wave
from pathlib import Path
SHA=lambda b:hashlib.sha256(b).hexdigest()
def run(a):
 if a.tempo!=1:raise ValueError('Time-stretching is prohibited by the user')
 a.output.mkdir(parents=True,exist_ok=True);os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['OMP_NUM_THREADS']='2'
 sources={
 'VADER':{'board':'https://www.realmofdarkness.net/sb/sw-vader/','url':'https://www.realmofdarkness.net/audio/sw/vader/proud.mp3','production':'Star Wars: A New Hope (Episode IV)','identity':'Darth Vader, original trilogy armored voice','definition':'VADER'},
 'OLDBENKENOBI':{'board':'https://www.realmofdarkness.net/sb/sw-ben/','url':'https://www.realmofdarkness.net/audio/sw/ben/1/mos.mp3','production':'Star Wars: A New Hope (Episode IV)','identity':'Obi-Wan Kenobi, Old Ben incarnation','definition':'OLDBENKENOBI'}}
 sources['OLDBENKENOBI']['url']='https://www.realmofdarkness.net/audio/sw/ben/1/'+a.ben_clip+'.mp3'
 if a.references_json:
  sources=json.loads(a.references_json.read_text(encoding='utf8'))
  assert 1<=len(sources)<=4 and all(s.get('definition')==speaker and s['url'].startswith('https://www.realmofdarkness.net/audio/sw/') and len(s.get('expectedSourceSha256',''))==64 for speaker,s in sources.items()), 'Exact named soundboard reference receipt required'
 receipts={}
 for speaker,s in sources.items():
  source=a.output/(speaker+'-reference.mp3');ref=a.output/(speaker+'-reference.wav')
  if not source.exists():
   with urllib.request.urlopen(s['url'],timeout=30) as r:source.write_bytes(r.read())
  if s.get('expectedSourceSha256'):assert SHA(source.read_bytes())==s['expectedSourceSha256'], 'Reference source fingerprint mismatch'
  subprocess.run([a.ffmpeg,'-v','error','-y','-i',str(source),'-t','10','-ac','1','-ar','24000',str(ref)],check=True,timeout=45)
  with wave.open(str(ref)) as f:duration=f.getnframes()/f.getframerate()
  receipts[speaker]={**s,'sourceSha256':SHA(source.read_bytes()),'referenceSha256':SHA(ref.read_bytes()),'reference':ref.name,'excerptSeconds':duration,'identityBasis':'Named character board plus matching film performance; source recording, not native game media','speechReview':'Conditioning reference; generated identity still requires audition'}
  print(json.dumps({'reference':speaker,'seconds':duration}),flush=True)
 if a.references_only:
  (a.output/'references.json').write_text(json.dumps(receipts,indent=2),encoding='utf8');return
 import numpy as np
 import torch
 from chatterbox.tts import ChatterboxTTS
 files=['ve.safetensors','t3_cfg.safetensors','s3gen.safetensors','tokenizer.json'];checkpoints={n:SHA((a.checkpoint/n).read_bytes()) for n in files}
 engine={'package':'chatterbox-tts','version':importlib.metadata.version('chatterbox-tts'),'torch':torch.__version__,'checkpoint':checkpoints,'device':'cuda','settings':{'exaggeration':a.exaggeration,'cfg_weight':a.cfg,'temperature':a.temperature,'repetition_penalty':1.2,'min_p':.05,'top_p':1.0},'seed':a.seed,'locale':'en','postprocess':{'tempo':1,'timeStretch':False,'playbackRate':1,'policy':'Natural synthesis timing; MP3 encoding only'}}
 # Two coherent three-turn exchanges. These are original authored lines already
 # in the Cantina relationship source, not fabricated film quotations.
 lines=[('OLDBENKENOBI','You have made a formidable wall of that armor.'),('VADER','You mistake strength for concealment.'),('OLDBENKENOBI','Walls can serve both purposes.'),('VADER','You still insist on speaking in lessons.'),('OLDBENKENOBI','And you still insist you have nothing left to learn.'),('VADER','Choose your next lesson carefully.')]
 if a.lines_json:
  rows=json.loads(a.lines_json.read_text(encoding='utf8'))
  assert 1<=len(rows)<=6 and all(r['speaker'] in sources and isinstance(r['text'],str) and 0<len(r['text'])<=300 for r in rows), 'Bounded verified speaker/text input required'
  lines=[(r['speaker'],r['text']) for r in rows]
 model=None;entries=[];started=time.monotonic()
 for i,(speaker,text) in enumerate(lines[:a.limit]):
  identity={'speaker':speaker,'textHash':SHA(text.encode()),'voiceVersion':1,'referenceSha256':receipts[speaker]['referenceSha256'],'engine':engine};key=SHA(json.dumps(identity,sort_keys=True,separators=(',',':')).encode());mp3=a.output/(key+'.mp3');receipt=a.output/(key+'.json');tmp=mp3.with_suffix('.part.mp3');wav=a.output/(key+'.wav')
  if receipt.exists() and mp3.exists():entries.append(json.loads(receipt.read_text()));continue
  if a.cancel_file and a.cancel_file.exists():break
  if time.monotonic()-started>a.seconds:break
  tick=time.monotonic()
  try:
   if model is None:model=ChatterboxTTS.from_local(a.checkpoint,'cuda')
   random.seed(a.seed);np.random.seed(a.seed);torch.manual_seed(a.seed)
   samples=model.generate(text,audio_prompt_path=str(a.output/receipts[speaker]['reference']),**engine['settings']).detach().cpu().numpy().reshape(-1)
   if not np.isfinite(samples).all():raise ValueError('Nonfinite audio')
   with wave.open(str(wav),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(model.sr);f.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
   subprocess.run([a.ffmpeg,'-v','error','-y','-i',str(wav),'-ac','1','-codec:a','libmp3lame','-b:a','96k',str(tmp)],check=True,timeout=45);tmp.replace(mp3)
   duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(mp3)],text=True))
   entry={'id':key,'index':i,'speaker':speaker,'text':text,'kind':'original-generated-dialogue','file':mp3.name,'sha256':SHA(mp3.read_bytes()),'duration':duration,'unprocessedDuration':len(samples)/model.sr,'peak':float(np.abs(samples).max()),'rms':float(np.sqrt(np.mean(samples**2))),'secondsToGenerate':time.monotonic()-tick,'identity':identity,'reference':receipts[speaker],'status':'audition-only','userApproved':False}
   receipt.write_text(json.dumps(entry,indent=2),encoding='utf8');entries.append(entry);print(json.dumps({'generated':i+1,'speaker':speaker,'duration':entry['duration'],'seconds':entry['secondsToGenerate']}),flush=True)
  finally:
   wav.unlink(missing_ok=True);tmp.unlink(missing_ok=True)
 manifest={'schema':'cantina-dialogue-audition/v1','generatedEntries':entries,'references':receipts,'engine':engine,'elapsed':time.monotonic()-started,'fullBatchApproved':False,'liveSpeechEnabled':False}
 (a.output/'audition.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--lines-json',type=Path);p.add_argument('--seed',type=int,default=41);p.add_argument('--references-json',type=Path);p.add_argument('--checkpoint',type=Path);p.add_argument('--ffmpeg',default='ffmpeg');p.add_argument('--limit',type=int,choices=range(1,7),default=6);p.add_argument('--seconds',type=int,default=600);p.add_argument('--cancel-file',type=Path);p.add_argument('--references-only',action='store_true');p.add_argument('--ben-clip',choices=['mos','strike'],default='mos');p.add_argument('--cfg',type=float,default=.5);p.add_argument('--exaggeration',type=float,default=.5);p.add_argument('--temperature',type=float,default=.8);p.add_argument('--tempo',type=float,default=1);a=p.parse_args()
 if a.tempo!=1:raise ValueError('The user prohibited ALL time-stretching; tempo must remain 1')
 run(a)
