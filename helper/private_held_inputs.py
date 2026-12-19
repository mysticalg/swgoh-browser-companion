"""Seal already-held native cache evidence locally before an idle migration.

This preserves evidence, not playable battle input or a new capture. A mission
text key alone cannot attest the original request/response pairing. Only the
existing packet's own captured mission identifiers are retained as candidates.
No Session method, game request, process-memory scan or remote export is used.
"""
import base64,hashlib,json,os,re,secrets
from pathlib import Path

AAD=b'SWGoH held native cache v1'

def seal_held(session,public_pem,directory):
 from protocol import decode,first
 from activities import mission_key
 held=getattr(session,'_quest_battle_packets',None)
 if not isinstance(held,dict) or not held:return dict(records=0,retained=False)
 if len(held)>8:raise ValueError('Held evidence exceeds the bounded archive')
 records=[]
 for quest,packet in held.items():
  if not isinstance(packet,dict):continue
  raw=packet.get('data');mission=packet.get('mission');initial=packet.get('initial')
  if not isinstance(raw,bytes) or not 0<len(raw)<=8*1024*1024:continue
  if not isinstance(quest,str) or not re.fullmatch(r'[A-Za-z0-9_.:\-]{1,240}',quest):continue
  if not isinstance(mission,str) or not re.fullmatch(r'[A-Za-z0-9_.:\-]{1,240}',mission):continue
  candidates=[]
  if isinstance(initial,dict):
   states=initial.get(62,[])
   if isinstance(states,list) and len(states)<=5000:
    for state in states:
     try:
      identifier=first(decode(state),1,b'')
      if isinstance(identifier,bytes) and 0<len(identifier)<=4096 and mission_key(decode(identifier))==mission:
       candidates.append(base64.b64encode(identifier).decode())
     except (ValueError,TypeError,IndexError):continue
  records.append(dict(questId=quest,mission=mission,battleDataBase64=base64.b64encode(raw).decode(),
                      capturedIdentifierCandidates=sorted(set(candidates)),
                      pairing='held-cache-source-review-required'))
 if not records:return dict(records=0,retained=False)
 from cryptography.hazmat.primitives import hashes,serialization
 from cryptography.hazmat.primitives.asymmetric import padding,rsa
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
 payload=json.dumps(dict(schema=1,kind='held-native-cache-evidence',records=records),sort_keys=True,separators=(',',':')).encode()
 if len(payload)>32*1024*1024:raise ValueError('Held evidence exceeds the bounded archive')
 public=serialization.load_pem_public_key(public_pem)
 if not isinstance(public,rsa.RSAPublicKey) or public.key_size<2048:raise ValueError('Authenticated migration public key required')
 secret=AESGCM.generate_key(bit_length=256);nonce=os.urandom(12)
 wrapped=public.encrypt(secret,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
 encode=lambda value:base64.b64encode(value).decode()
 envelope=dict(schema=1,kind='held-native-cache-evidence',publicKeySha256=hashlib.sha256(public_pem).hexdigest(),
               wrappedKey=encode(wrapped),nonce=encode(nonce),ciphertext=encode(AESGCM(secret).encrypt(nonce,payload,AAD)))
 directory=Path(directory)
 if not directory.is_absolute() or directory.is_symlink():raise ValueError('Private local archive directory required')
 directory.mkdir(parents=True,mode=0o700,exist_ok=True)
 target=directory/('held-native-'+hashlib.sha256(payload).hexdigest()+'.encrypted.json')
 if target.is_symlink() or target.exists() and (not target.is_file() or target.stat().st_nlink!=1):raise ValueError('Unexpected held-evidence archive target')
 temporary=directory/('.held-native-'+secrets.token_hex(16))
 descriptor=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  with os.fdopen(descriptor,'w',encoding='utf-8') as handle:
   json.dump(envelope,handle,separators=(',',':'));handle.flush();os.fsync(handle.fileno())
  # Refresh only the content-addressed archive of this exact held payload;
  # never trust an older/truncated ciphertext as proof of preservation.
  os.replace(temporary,target)
 finally:
  if temporary.exists():temporary.unlink()
 return dict(records=len(records),retained=True,replayed=False)

def preserve_at_handoff(server):
 """Called only by the owner's already-authorized idle feature-load boundary."""
 from runtime_config import data_directory,server_mode
 from maintenance_gate import public
 if server_mode() or not public().get('requested'):return
 with server.lock:
  if (server.state.get('multiRun') or {}).get('running'):return
  session=server.state.get('session')
 if session is None:return
 directory=data_directory()/'private-hosting'
 if not getattr(session,'_quest_battle_packets',None):return
 result=seal_held(session,(directory/'migration-public.pem').read_bytes(),directory)
 with server.lock:server.state['_heldNativePreservation']=result

