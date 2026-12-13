"""Index the user-selected soundboard collection; cache original MP3s privately.

No JavaScript execution, site login, account calls, or generated TTS. Every item
retains its board, original URL and content hash. Board labels are NOT verified
film transcripts. Edited/joke/variant clips stay out of automatic dialogue until
reviewed. --limit bounds each resumable cache batch, not the collection index.
"""
import argparse,hashlib,html,json,re,time,urllib.parse,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];ORIGIN='https://www.realmofdarkness.net'
def fetch(url):
 if urllib.parse.urlsplit(url).netloc!='www.realmofdarkness.net':raise ValueError('Unexpected source origin')
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as r:return r.read()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix(p.suffix+'.part');t.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');t.replace(p)
def links(page):
 return [(html.unescape(u),html.unescape(alt)) for u,alt in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>\s*<img[^>]+alt="([^"]+)"',page,re.I)]
def build(args):
 args.output.mkdir(parents=True,exist_ok=True);cache=args.output/'pages';cache.mkdir(exist_ok=True)
 def page(url):
  name=sha(url.encode())+'.html';p=cache/name
  if not p.exists():p.write_bytes(fetch(url));time.sleep(.1)
  return p.read_text(encoding='utf8',errors='replace')
 boards={};queue=[ORIGIN+'/sb/sw-char/'];seen=set()
 while queue:
  url=queue.pop(0)
  if url in seen:continue
  seen.add(url)
  for target,name in links(page(url)):
   target=urllib.parse.urljoin(url,target)
   if '/sb/sw-char' in target:
    if name=='Next':queue.append(target)
   elif name not in ['Previous','Next','Realm of Darkness.net'] and urllib.parse.urlsplit(target).netloc=='www.realmofdarkness.net' and urllib.parse.urlsplit(target).path.rstrip('/')!='/sb' and '/sb/' in target and '/wp-' not in target:boards[target]=name
 # Category entries link several film/game boards for the same persona.
 expanded={}
 index_failures=[]
 for url,name in boards.items():
  try:p=page(url)
  except Exception as e:index_failures.append({'board':url,'reason':str(e)[:200]});continue
  if '/category/' in url:
   matches=re.findall(r'<h2[^>]*>.*?<a[^>]+href="([^"]+)"',p,re.S|re.I)
   for target in matches:
    if '/sb/' in target and '/category/' not in target and urllib.parse.urlsplit(target).path.rstrip('/').split('/')[-1].startswith('sw'):expanded[html.unescape(target)]=name
  else:expanded[url]=name
 clips=[];failed=list(index_failures)
 for url,name in expanded.items():
  try:
   body=page(url);title=re.search(r'<h1[^>]*>(.*?)</h1>',body,re.S|re.I);title=re.sub('<[^>]+>','',title[1]).strip() if title else name
   scripts=[urllib.parse.urljoin(url,s) for s in re.findall(r'<script[^>]+src="([^"]+)"',body,re.I) if '/scripts/sb/' in s]
   labels={html.unescape(k):html.unescape(re.sub('<[^>]+>','',v)) for k,v in re.findall(r'<button[^>]+id="([^"]+)"[^>]*>(.*?)</button>',body,re.S|re.I)}
   sounds=[];audio_base=None
   for script in scripts:
    text=page(script)
    if script.endswith('sounds.js'):sounds=re.findall(r'"([a-zA-Z0-9_-]+)"',text)
    if script.endswith('sb.js'):
     match=re.search(r'src\s*:\s*\[\s*"(/audio/[^"\n]+/)"\s*\+',text)
     if match:audio_base=match[1]
   if not audio_base or not sounds:failed.append({'board':url,'reason':'unsupported-board-script','title':title});continue
   for sound in dict.fromkeys(sounds):
    if sound not in labels or sound=='1-st' or labels[sound].strip().lower().startswith('stop sound') or name=='Ewoks' and not sound.isdecimal():continue
    source=ORIGIN+audio_base+sound+'.mp3';key=sha(source.encode())
    clips.append({'id':key,'board':url,'boardTitle':html.unescape(title),'collectionCharacter':name,'sourceURL':source,'label':labels.get(sound,sound),'sourceKind':'soundboard-original','transcriptStatus':'pending-review','runtimeMapping':'pending-identity-era-review','status':'indexed','file':key+'.mp3','autoDialogueEligible':False})
  except Exception as e:failed.append({'board':url,'reason':str(e)[:200]})
 clips=list({c['id']:c for c in clips}.values())
 old={r['id']:r for r in json.loads((args.output/'catalogue.json').read_text()).get('clips',[])} if (args.output/'catalogue.json').exists() else {}
 for clip in clips:
  prior=old.get(clip['id'])
  if prior and prior.get('sourceURL')==clip['sourceURL']:clip.update({k:v for k,v in prior.items() if k in ['status','sha256','bytes','transcript','transcriptStatus','definition','runtimeMapping','autoDialogueEligible','error','attempts']})
 downloaded=0;folder=args.output/'classic';folder.mkdir(exist_ok=True)
 for clip in clips:
  if args.only and not any(n.lower() in (clip['board']+' '+clip['collectionCharacter']).lower() for n in args.only.split(',')):continue
  file=folder/clip['file']
  receipt=file.with_suffix('.receipt.json')
  if receipt.exists() and file.exists():
   saved=json.loads(receipt.read_text())
   if saved.get('sourceURL')==clip['sourceURL'] and sha(file.read_bytes())==saved.get('sha256'):clip.update(status='cached',sha256=saved['sha256'],bytes=file.stat().st_size)
  if clip['status']=='cached' and file.exists() and sha(file.read_bytes())==clip['sha256']:continue
  if clip['status']=='failed' and clip.get('attempts',0)>=3:continue
  if downloaded>=args.limit:break
  try:
   clip['attempts']=clip.get('attempts',0)+1
   raw=fetch(clip['sourceURL'])
   if not raw or len(raw)>4*1024*1024 or not (raw[:3]==b'ID3' or raw[0]==255):raise ValueError('Not a bounded MP3 asset')
   temporary=file.with_suffix('.part');temporary.write_bytes(raw);temporary.replace(file);clip.update(status='cached',sha256=sha(raw),bytes=len(raw));write(receipt,{'sourceURL':clip['sourceURL'],'sha256':clip['sha256'],'bytes':len(raw)});downloaded+=1
  except Exception as e:clip.update(status='failed',error=str(e)[:200])
  time.sleep(.15)
 result={'schema':'cantina-classic-samples/v1','sourceIndex':ORIGIN+'/sb/sw-char/','collectionPages':sorted(seen),'boards':len(expanded),'clips':clips,'boardFailures':failed,'terms':'Source site describes soundboards as parody and personal entertainment. Keep cached recordings private; do not publish native/source audio.',
  'coverage':{'indexed':len(clips),'cached':sum(c['status']=='cached' for c in clips),'failed':sum(c['status']=='failed' for c in clips),'identityReviewed':sum(c['runtimeMapping']!='pending-identity-era-review' for c in clips),'downloadedThisBatch':downloaded}}
 write(args.output/'catalogue.json',result);print(json.dumps({'boards':result['boards'],'coverage':result['coverage'],'boardFailures':failed},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'work/cantina-custom-interactions/audio/online-collection');p.add_argument('--limit',type=int,default=0);p.add_argument('--only');a=p.parse_args()
 if not 0<=a.limit<=500:raise ValueError('A cache chunk must be bounded to 0..500 clips')
 build(a)
