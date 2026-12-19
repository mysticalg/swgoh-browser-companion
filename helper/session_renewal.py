"""Targeted encrypted renewal. Owner injects its existing origin/nonce guard,
exclusive account queue, read-only authoritative verifier and private store.
No routes, game requests, account switching or background jobs are installed.
"""
import base64,hashlib,io,json,re,secrets,threading,time,zipfile
from urllib.parse import urlsplit
from pathlib import PureWindowsPath
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from private_session_store import validate,normalize_ally_code,_path,_read_file

DOMAIN=b'SWGoH targeted session renewal v1/'
MAX_ENVELOPE=65536
class RenewalError(ValueError):
 def __init__(self,code):self.code=code;super().__init__(code)
def _fail(code):raise RenewalError(code) from None
def _b64(value,limit):
 try:
  if not isinstance(value,str) or len(value)>limit*4//3+8:raise ValueError()
  result=base64.b64decode(value,validate=True)
  if len(result)>limit:raise ValueError()
  return result
 except Exception:_fail('renewal-invalid-envelope')
def aad(challenge,target):return DOMAIN+challenge.encode('ascii')+b'/'+target.encode('ascii')

class SessionRenewal:
 def __init__(self,*,store,key_file,exclusive,verify,known_accounts=None,now=time.time,ttl=300,web_roots=()):
  if not callable(exclusive) or not callable(verify) or not 30<=ttl<=600:raise ValueError('Renewal owner hooks and bounded TTL required')
  self.store=store;self.exclusive=exclusive;self.verify=verify;self.known_accounts=known_accounts or store.list_accounts;self.now=now;self.ttl=ttl;self.lock=threading.Lock();self.pending={}
  key_file=_path(key_file);roots=tuple(web_roots)+(Path(__file__).resolve().parents[1]/'dist',)
  if any(key_file.resolve().is_relative_to(Path(root).resolve()) for root in roots):_fail('renewal-key-must-remain-private')
  raw,_=_read_file(key_file,65536,key=True);self.key=serialization.load_pem_private_key(raw,password=None)
  if not isinstance(self.key,rsa.RSAPrivateKey) or self.key.key_size<2048:_fail('renewal-key-invalid')
  self.pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode('ascii');self.fingerprint=hashlib.sha256(self.pem.encode('ascii')).hexdigest()
 def _target(self,target):
  code=normalize_ally_code(target)
  rows=[r for r in self.known_accounts() if r.get('allyCode')==code and not r.get('legacy')]
  if not code or len(rows)!=1:_fail('renewal-unknown-saved-account')
  name=rows[0].get('name');name=name if isinstance(name,str) and 0<len(name)<=256 and not any(ord(c)<32 for c in name) else 'requested account'
  return code,name
 def challenge(self,target,*,authorized=False):
  if authorized is not True:_fail('renewal-origin-nonce-required')
  target,name=self._target(target);now=self.now()
  with self.lock:
   self.pending={k:v for k,v in self.pending.items() if v['expiresAt']>now}
   if len(self.pending)>=32:_fail('renewal-challenge-capacity')
   identity=secrets.token_hex(32);row=dict(targetAllyCode=target,targetName=name,issuedAt=now,expiresAt=now+self.ttl,consumed=False);self.pending[identity]=row
  return dict(schema=1,kind='targeted-session-renewal-challenge',challengeId=identity,**{k:v for k,v in row.items() if k!='consumed'},algorithm='RSA-OAEP-SHA256+AES-256-GCM',publicKey=self.pem,publicKeySha256=self.fingerprint)
 def launcher_zip(self,target,*,base_url,script_directory,helper_root_hint='',authorized=False):
  if authorized is not True:_fail('renewal-origin-nonce-required')
  target,_=self._target(target);u=urlsplit(base_url)
  if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443) or u.query or u.fragment or not re.fullmatch(r'/[a-z0-9-]+/',u.path):_fail('renewal-launcher-url-invalid')
  if helper_root_hint and (not PureWindowsPath(helper_root_hint).is_absolute() or '..' in PureWindowsPath(helper_root_hint).parts):_fail('renewal-launcher-runtime-path-invalid')
  directory=Path(script_directory).resolve();out=io.BytesIO()
  with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as bundle:
   for name in ('renew.py','Link-Account.ps1','Link-Account.cmd','Install-SessionLink.ps1','check-dependencies.py'):
    file=directory/name
    if file.is_symlink() or file.resolve().parent!=directory or not file.is_file() or file.stat().st_size>131072:_fail('renewal-launcher-source-invalid')
    bundle.writestr(name,file.read_bytes())
   bundle.writestr('config.json',json.dumps(dict(baseUrl=base_url,publicKeySha256=self.fingerprint,helperRoot=helper_root_hint,targetAllyCode=target),separators=(',',':')))
  if out.tell()>524288:_fail('renewal-launcher-too-large')
  return out.getvalue()
 def renew(self,envelope,*,authorized=False):
  if authorized is not True:_fail('renewal-origin-nonce-required')
  try:
   if not isinstance(envelope,dict) or set(envelope)!={'schema','challengeId','targetAllyCode','wrappedKey','nonce','ciphertext'} or type(envelope['schema']) is not int or envelope['schema']!=1:raise ValueError()
   identity=envelope['challengeId'];target=envelope['targetAllyCode']
   if not isinstance(identity,str) or len(identity)!=64 or any(c not in '0123456789abcdef' for c in identity):raise ValueError()
   if normalize_ally_code(target)!=target:raise ValueError()
  except Exception:_fail('renewal-invalid-envelope')
  with self.lock:
   row=self.pending.get(identity)
   if not row or row['expiresAt']<=self.now():_fail('renewal-challenge-expired')
   if row['consumed']:_fail('renewal-already-consumed')
   if row['targetAllyCode']!=target:_fail('renewal-target-mismatch')
   try:
    key=self.key.decrypt(_b64(envelope['wrappedKey'],1024),padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None));nonce=_b64(envelope['nonce'],12)
    if len(key)!=32 or len(nonce)!=12:raise ValueError()
    raw=AESGCM(key).decrypt(nonce,_b64(envelope['ciphertext'],32768),aad(identity,target));payload=json.loads(raw)
    if not isinstance(payload,dict) or set(payload)!={'schema','kind','challengeId','targetAllyCode','capturedAt','session'} or type(payload['schema']) is not int or payload['schema']!=1 or payload['kind']!='targeted-session-renewal' or payload['challengeId']!=identity or payload['targetAllyCode']!=target:raise ValueError()
    captured=payload['capturedAt']
    if type(captured) not in (int,float) or not row['issuedAt']-30<=captured<=self.now()+30:raise ValueError()
    candidate=validate(payload['session'])
   except Exception:_fail('renewal-candidate-authentication-failed')
   row['consumed']=True
  called=0
  def operation():
   nonlocal called
   called+=1
   if called!=1:_fail('renewal-exclusive-hook-invalid')
   if row['expiresAt']<=self.now():_fail('renewal-challenge-expired')
   code,name=self._target(target)
   try:proof=self.verify(dict(candidate))
   except Exception:_fail('renewal-authoritative-verification-failed')
   if not isinstance(proof,dict) or proof.get('active') is not True:_fail('renewal-candidate-inactive')
   if str((proof.get('profile') or {}).get('allyCode',''))!=target:_fail('renewal-target-mismatch')
   if row['expiresAt']<=self.now():_fail('renewal-challenge-expired')
   self._target(target)
   previous=self.store.load(target)
   try:
    self.store.save(candidate,target,name)
    if self.store.load(target)!=candidate:raise ValueError()
   except Exception:
    try:
     if self.store.load(target)!=previous:
      if previous is None:self.store.forget(target)
      else:self.store.save(previous,target,name)
     if self.store.load(target)!=previous:raise ValueError()
    except Exception:_fail('renewal-storage-recovery-required')
    _fail('renewal-storage-failed-old-session-retained')
   return dict(renewed=True,allyCode=code,restartRequired=False,jobsStarted=False,refreshTargetRequired=True)
  try:result=self.exclusive(target,operation)
  except RenewalError:raise
  except Exception:_fail('renewal-exclusive-slot-unavailable')
  if called!=1 or not isinstance(result,dict) or result.get('renewed') is not True:_fail('renewal-exclusive-hook-invalid')
  return result
