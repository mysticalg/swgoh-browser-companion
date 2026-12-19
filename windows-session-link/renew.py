"""One-shot Windows link: credentials exist only in memory and sealed HTTPS POST.
No game mutation, account switch, vault export, plaintext file or background poll.
"""
import argparse,base64,hashlib,json,os,re,sys,time,urllib.request,urllib.error,urllib.parse
from pathlib import Path
try:
 from cryptography.hazmat.primitives import hashes,serialization
 from cryptography.hazmat.primitives.asymmetric import padding,rsa
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:raise SystemExit("Select the existing companion Python with cryptography installed; no packages were installed.") from None
DOMAIN=b'SWGoH targeted session renewal v1/'
class LinkError(ValueError):pass

def base_url(value):
 try:
  if not isinstance(value,str) or value.strip()!=value or any(ord(c)<33 for c in value):raise ValueError()
  u=urllib.parse.urlsplit(value)
  if u.scheme!='https' or not u.hostname or u.port not in (None,443) or u.username or u.password or u.query or u.fragment or not re.fullmatch(r'/[a-z0-9-]+/',u.path):raise ValueError()
  return value.rstrip('/')
 except Exception:raise LinkError('Configure the exact HTTPS companion subpath; no redirect or credentials URL is permitted.') from None

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):raise LinkError('Private renewal redirects are not permitted.')

def transport(base):
 origin=urllib.parse.urlsplit(base);origin=origin.scheme+'://'+origin.netloc
 opener=urllib.request.build_opener(NoRedirect)
 def request(method,path,body=None,nonce=None):
  if path not in ('/api/status','/api/session-renewal/challenge','/api/session-renewal/submit'):raise LinkError('Unexpected renewal route.')
  headers={'Origin':origin,'Accept':'application/json'}
  if nonce:headers['X-Companion-Nonce']=nonce
  raw=None if body is None else json.dumps(body,separators=(',',':')).encode('utf8')
  if raw is not None:headers['Content-Type']='application/json'
  try:
   with opener.open(urllib.request.Request(base+path,data=raw,headers=headers,method=method),timeout=25) as response:
    limit=64*1024**2 if path=='/api/status' else 65536;data=response.read(limit+1)
    if len(data)>limit:raise LinkError('Private renewal response exceeded its bound.')
    return json.loads(data)
  except LinkError:raise
  except Exception:raise LinkError('Private renewal connection was rejected or unavailable. No automatic retry was sent.') from None
 return request

def verify_candidate(record):
 from protocol import Session
 session=Session(record)
 if not session.active():return {'active':False}
 return {'active':True,'profile':session.account(compact=True)}

def capture_target(challenge,*,reader_factory,verify,now=time.time):
 target=challenge['targetAllyCode'];name=challenge['targetName'];reader=reader_factory()
 try:candidates,_=reader.sessions()
 finally:reader.close()
 if len(candidates)>32:raise LinkError('Too many native session candidates. Restart the official game on the requested account.')
 records={};seen=set();uncertain=False
 from private_session_store import validate
 for candidate in candidates:
  try:record=validate({k:candidate[k] for k in ('endpoint','authid','token')})
  except Exception:continue
  key=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).digest()
  if key in seen:continue
  seen.add(key)
  try:
   proof=verify(record)
   if not isinstance(proof,dict) or type(proof.get('active')) is not bool:raise ValueError()
   if proof['active']:records[key]=(record,str((proof.get('profile') or {}).get('allyCode','')))
  except Exception:uncertain=True
 if uncertain:raise LinkError('The running game account could not be confirmed. Finish signing in to '+name+' and run Link again; no retry was sent.')
 active=list(records.values())
 # Memory can retain multiple AuthenticationDO objects. Never guess which old
 # account is current or select a matching cached identity from mixed accounts.
 if not active or any(code!=target for _,code in active):raise LinkError('Open '+name+' in the official Windows game, then run Link again. No other saved account was changed.')
 if len(active)!=1:raise LinkError('Restart the official Windows game on '+name+'; multiple active session candidates cannot be selected safely.')
 return dict(schema=1,kind='targeted-session-renewal',challengeId=challenge['challengeId'],targetAllyCode=target,capturedAt=now(),session=active[0][0])

def seal(payload,challenge,expected_pin):
 try:
  pem=challenge['publicKey'].encode('ascii')
  if not re.fullmatch('[a-f0-9]{64}',expected_pin) or hashlib.sha256(pem).hexdigest()!=expected_pin or challenge['publicKeySha256']!=expected_pin:raise ValueError()
  public=serialization.load_pem_public_key(pem)
  if not isinstance(public,rsa.RSAPublicKey) or public.key_size<2048:raise ValueError()
  key=AESGCM.generate_key(bit_length=256);nonce=os.urandom(12);aad=DOMAIN+challenge['challengeId'].encode('ascii')+b'/'+challenge['targetAllyCode'].encode('ascii')
  raw=json.dumps(payload,separators=(',',':'),allow_nan=False).encode('utf8')
  if len(raw)>32752:raise ValueError()
  encode=lambda b:base64.b64encode(b).decode('ascii')
  return dict(schema=1,challengeId=challenge['challengeId'],targetAllyCode=challenge['targetAllyCode'],wrappedKey=encode(public.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))),nonce=encode(nonce),ciphertext=encode(AESGCM(key).encrypt(nonce,raw,aad)))
 except Exception:raise LinkError('The private renewal key or sealed candidate could not be validated.') from None

def renew(config,target,*,reader_factory,verify=verify_candidate,request=None,local_idle=lambda:True,now=time.time):
 base=base_url(config['baseUrl']);pin=config.get('publicKeySha256','')
 if not re.fullmatch('[0-9]{9}',str(target)) or not re.fullmatch('[a-f0-9]{64}',pin):raise LinkError('Choose one exact saved account and the installed server key pin.')
 if local_idle() is not True:raise LinkError('Wait for local companion jobs to finish. No jobs were stopped.')
 request=request or transport(base);status=request('GET','/api/status');csrf=status.get('nonce')
 if not isinstance(csrf,str) or not 16<=len(csrf)<=256:raise LinkError('The ordinary companion request nonce is unavailable.')
 challenge=request('POST','/api/session-renewal/challenge',{'allyCode':target},csrf)
 try:
  if challenge['schema']!=1 or challenge['kind']!='targeted-session-renewal-challenge' or challenge['targetAllyCode']!=target or not re.fullmatch('[a-f0-9]{64}',challenge['challengeId']) or not isinstance(challenge['targetName'],str) or not 0<len(challenge['targetName'])<=256 or any(ord(c)<32 for c in challenge['targetName']) or not challenge['issuedAt']-60<=now()<challenge['expiresAt'] or not 0<challenge['expiresAt']-challenge['issuedAt']<=600:raise ValueError()
  # Check public-key identity BEFORE the native Reader is ever constructed.
  pem=challenge['publicKey'].encode('ascii')
  public=serialization.load_pem_public_key(pem)
  if challenge.get('algorithm')!='RSA-OAEP-SHA256+AES-256-GCM' or not isinstance(public,rsa.RSAPublicKey) or public.key_size<2048 or hashlib.sha256(pem).hexdigest()!=pin or challenge['publicKeySha256']!=pin:raise ValueError()
 except Exception:raise LinkError('The requested account challenge or pinned private key does not match.') from None
 payload=capture_target(challenge,reader_factory=reader_factory,verify=verify,now=now);envelope=seal(payload,challenge,pin);payload=None
 result=request('POST','/api/session-renewal/submit',envelope,csrf)
 if result.get('renewed') is not True or result.get('allyCode')!=target:raise LinkError('The requested account was not confirmed renewed; no retry was sent.')
 return {'renewed':True,'jobsStarted':False}

def local_idle():
 try:
  with urllib.request.urlopen('http://127.0.0.1:5185/api/status',timeout=2) as response:data=json.loads(response.read(64*1024**2))
  if not isinstance(data,dict) or type(data.get('busy')) is not bool:return False
  return not data.get('busy') and not (data.get('multiRun') or {}).get('running')
 except urllib.error.URLError as error:
  return isinstance(error.reason,ConnectionRefusedError) or getattr(error.reason,'winerror',None)==10061
 except Exception:return False

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--ally-code');a=p.parse_args()
 config=json.loads(Path(a.config).read_text(encoding='utf-8-sig'));helper=Path(config.get('helperRoot') or os.environ.get('SWGOH_COMPANION_HELPER_ROOT') or Path(__file__).resolve().parents[1]/'helper').resolve()
 if not helper.is_dir() or not (helper/'session_reader.py').is_file():raise LinkError('Configure the existing installed Windows companion helperRoot.')
 if os.name!='nt' or os.environ.get('SWGOH_SERVER_MODE')=='1':raise LinkError('Run this one-shot launcher on Windows, not on the private server.')
 sys.path.insert(0,str(helper));from session_reader import Reader
 result=renew(config,a.ally_code or config.get('targetAllyCode'),reader_factory=Reader,local_idle=local_idle);print(json.dumps(result))
if __name__=='__main__':
 try:main()
 except LinkError as error:print(str(error),file=sys.stderr);sys.exit(1)
 except Exception:print('Link could not complete. No automatic retry or game mutation was requested.',file=sys.stderr);sys.exit(1)
