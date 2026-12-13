"""Offline Chatterbox queue. Explicit local checkpoints; no downloads, browser TTS or account calls.

Plan: python tools/cantina_custom_interactions_audio.py --plan
Generate (inside installed Chatterbox environment): --checkpoint LOCAL --limit 8 --seconds 120
Reference profiles must contain native identity/media evidence AND reviewed clean speech.
"""
import argparse,hashlib,importlib.metadata,json,math,os,random,sqlite3,subprocess,sys,time,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SHA=lambda b:hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def atomic(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.part');tmp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf8');os.replace(tmp,path)
def file_sha(p):return SHA(p.read_bytes())
def read_lines(path):
 with path.open(encoding='utf8') as f:
  for line in f:
   if line.strip():yield json.loads(line)
def probe(path,ffmpeg):
 raw=subprocess.run([ffmpeg,'-v','error','-i',str(path),'-ac','1','-ar','24000','-f','f32le','-'],capture_output=True,check=True,timeout=45).stdout
 import array
 values=array.array('f');values.frombytes(raw)
 if sys.byteorder!='little':values.byteswap()
 if not values or not all(math.isfinite(v) for v in values):raise ValueError('Invalid decoded PCM')
 duration=len(values)/24000;peak=max(abs(v) for v in values);rms=math.sqrt(sum(v*v for v in values)/len(values));clipped=sum(abs(v)>=.999 for v in values)/len(values)
 if not .2<=duration<=30 or rms<.003 or clipped>.01:raise ValueError('Duration/silence/clipping validation failed')
 return dict(duration=duration,peak=peak,rms=rms,clippedFraction=clipped)
def admitted(profile,speaker):
 evidence=profile.get('identityEvidence',{})
 native=all(evidence.get(k) for k in ['eventName','eventId','mediaId','packageSha256','nativeBindingSha256'])
 online=evidence.get('kind')=='online-character-sample' and all(evidence.get(k) for k in ['sourceURL','boardURL','production','characterIdentity'])
 return profile.get('status')=='ready' and profile.get('speechReviewed') is True and profile.get('definition')==speaker and evidence.get('definition')==speaker and (native or online) and len(profile.get('referenceSha256',''))==64
def cached_line_valid(key,row,target):
 # Awaiting listening review is still a completed synthesis, not a retry.
 if not row or row[0] not in {'ready','pending-review'} or not target.is_file():return False
 try:
  receipt=json.loads(row[1])
  return receipt.get('id')==key and receipt.get('file')==target.name and file_sha(target)==receipt.get('sha256')
 except (OSError,ValueError,TypeError):return False

def main(args):
 voices=json.loads(args.voices.read_text(encoding='utf8'));profiles=voices['profiles'];lines=list(read_lines(args.lines));counts={};ready=[];pending={}
 for line in lines:
  speaker=line['speaker'];counts[speaker]=counts.get(speaker,0)+1
  if line['voiceMode']!='speech':pending[speaker]='nonverbal-or-alien-subtitle';continue
  p=profiles.get(speaker,{})
  if admitted(p,speaker):ready.append(line)
  else:pending[speaker]=p.get('reason','native-clean-speech-reference-unavailable')
 summary={'schema':'cantina-audio-plan/v1','characters':len(profiles),'distinctLines':len(lines),'admittedLines':len(ready),'pendingCharacters':len(pending),'pendingByCharacter':pending,'readyMP3s':0,'countsByCharacter':counts,'measuredRate':None,'note':'No duration/storage extrapolation until a real conditioned batch completes.'}
 if args.plan:atomic(args.work/'plan.json',summary);print(json.dumps({k:v for k,v in summary.items() if k not in ['countsByCharacter','pendingByCharacter']},indent=2));return
 if not voices.get('fullBatchApproved') and not args.audition:raise SystemExit('The human requested an audition before full generation. Select an approved audition before enabling the full queue; --audition permits at most eight lines.')
 if args.audition and args.limit>8:raise ValueError('Audition chunks are capped at eight lines')
 if not 1<=args.limit<=300 or not 1<=args.seconds<=3600:raise ValueError('Explicit bounded chunk limits required')
 if not ready:print('No admitted clean speech reference. Generation remains pending; no substitute voice produced.');return
 if not args.checkpoint or not args.checkpoint.is_dir():raise ValueError('Existing local Chatterbox checkpoint directory required')
 os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ.setdefault('OMP_NUM_THREADS','2')
 import numpy as np
 import torch
 from chatterbox.tts import ChatterboxTTS
 model_files=['ve.safetensors','t3_cfg.safetensors','s3gen.safetensors','tokenizer.json']
 checkpoint={n:file_sha(args.checkpoint/n) for n in model_files}
 settings=voices.get('delivery',{}).get('generationSettings',{'exaggeration':.2,'cfg_weight':.15,'temperature':.7,'repetition_penalty':1.2,'min_p':.05,'top_p':1.0})
 engine={'name':'chatterbox-tts','version':importlib.metadata.version('chatterbox-tts'),'torch':torch.__version__,'checkpoint':checkpoint,'settings':settings,'locale':'en','seed':args.seed,'postprocess':{'timeStretch':False,'tempo':1,'playbackRate':1}}
 args.work.mkdir(parents=True,exist_ok=True);args.output.mkdir(parents=True,exist_ok=True)
 connection=sqlite3.connect(args.work/'queue.sqlite');connection.execute('CREATE TABLE IF NOT EXISTS audio(id TEXT PRIMARY KEY,speaker TEXT,status TEXT,receipt TEXT,error TEXT,attempts INTEGER DEFAULT 0)');connection.commit()
 try:lock=os.open(args.work/'producer.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY)
 except FileExistsError:raise SystemExit('Another producer holds this queue; inspect the lock before resuming')
 os.write(lock,str(os.getpid()).encode());os.close(lock)
 generated=[];model=None;started=time.monotonic();failures=0;attempted=0
 try:
  for line in ready:
   if attempted>=args.limit or time.monotonic()-started>=args.seconds or args.cancel_file.exists():break
   speaker=line['speaker'];profile=profiles[speaker];reference=(ROOT/profile['reference']).resolve()
   # References must be contained in this implementation's private asset tree.
   reference.relative_to((ROOT/'assets/cantina-custom-interactions/audio').resolve())
   if file_sha(reference)!=profile['referenceSha256']:raise ValueError('Conditioning reference changed')
   if SHA(line['text'].encode())!=line['textHash']:raise ValueError('Dialogue content hash mismatch')
   identity={'speaker':speaker,'voiceVersion':profile['version'],'textHash':line['textHash'],'referenceSha256':profile['referenceSha256'],'engine':engine};key=SHA(canonical(identity).encode());target=args.output/(key+'.mp3')
   old=connection.execute('SELECT status,receipt,attempts FROM audio WHERE id=?',(key,)).fetchone()
   if cached_line_valid(key,old,target):continue
   if old and old[2]>=args.retries:continue
   attempted+=1;tick=time.monotonic();tmp=args.output/(key+'.part.mp3');wav=args.work/(key+'.wav')
   connection.execute('INSERT INTO audio(id,speaker,status,attempts) VALUES(?,?,?,1) ON CONFLICT(id) DO UPDATE SET status=excluded.status,attempts=audio.attempts+1',(key,speaker,'generating'));connection.commit()
   try:
    if model is None:model=ChatterboxTTS.from_local(args.checkpoint,args.device)
    random.seed(args.seed);np.random.seed(args.seed);torch.manual_seed(args.seed)
    samples=model.generate(line['text'],audio_prompt_path=str(reference),**settings).detach().cpu().numpy().reshape(-1)
    if not np.isfinite(samples).all():raise ValueError('Nonfinite synthesis')
    with wave.open(str(wav),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(model.sr);f.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
    subprocess.run([args.ffmpeg,'-v','error','-y','-i',str(wav),'-ac','1','-codec:a','libmp3lame','-b:a','96k',str(tmp)],check=True,timeout=45)
    quality=probe(tmp,args.ffmpeg);receipt={'id':key,'status':'ready','speaker':speaker,'text':line['text'],'textHash':line['textHash'],'file':key+'.mp3','sha256':file_sha(tmp),**quality,'identity':identity,'identityEvidence':profile['identityEvidence'],'secondsToGenerate':time.monotonic()-tick,'speakerMatchReview':'pending-listening','textMatchReview':'pending-transcription'}
    # Unreviewed speech remains cached but is NOT admitted to browser playback.
    receipt['status']='pending-review';os.replace(tmp,target);connection.execute('UPDATE audio SET status=?,receipt=?,error=NULL WHERE id=?',('pending-review',canonical(receipt),key));connection.commit();generated.append(receipt)
    atomic(args.output/(key+'.receipt.json'),receipt);print(json.dumps({'id':key,'status':'pending-review','speaker':speaker,'seconds':receipt['secondsToGenerate']}),flush=True)
   except Exception as e:
    failures+=1;connection.execute('UPDATE audio SET status=?,error=? WHERE id=?',('failed',str(e)[:1000],key));connection.commit();print(json.dumps({'id':key,'status':'failed','error':str(e)[:300]}),flush=True)
   finally:
    for p in [tmp,wav]:
     if p.exists():p.unlink()
  receipts=[json.loads(r[0]) for r in connection.execute('SELECT receipt FROM audio WHERE receipt IS NOT NULL')]
  atomic(args.output/'manifest.json',{'schema':'cantina-dialogue-audio/v1','entries':receipts})
  total=time.monotonic()-started
  atomic(args.work/'last-batch.json',{'attempted':attempted,'generated':len(generated),'failed':failures,'elapsed':total,'audioSeconds':sum(x['duration'] for x in generated),'bytes':sum((args.output/x['file']).stat().st_size for x in generated),'engine':engine})
 finally:
  connection.close();(args.work/'producer.lock').unlink(missing_ok=True)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--voices',type=Path,default=ROOT/'assets/cantina-custom-interactions/audio/voices.json');p.add_argument('--lines',type=Path,default=ROOT/'work/cantina-custom-interactions/audio-lines.jsonl');p.add_argument('--output',type=Path,default=ROOT/'assets/cantina-custom-interactions/audio/generated');p.add_argument('--work',type=Path,default=ROOT/'work/cantina-custom-interactions/audio');p.add_argument('--checkpoint',type=Path);p.add_argument('--device',choices=['cuda','cpu'],default='cuda');p.add_argument('--ffmpeg',default='ffmpeg');p.add_argument('--limit',type=int,default=8);p.add_argument('--seconds',type=int,default=120);p.add_argument('--seed',type=int,default=41);p.add_argument('--retries',type=int,default=2);p.add_argument('--cancel-file',type=Path,default=ROOT/'work/cantina-custom-interactions/audio/CANCEL');p.add_argument('--plan',action='store_true');p.add_argument('--audition',action='store_true');main(p.parse_args())
