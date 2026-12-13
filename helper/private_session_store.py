"""Encrypted private-server session records. No vault access, RPC or key creation."""
import hashlib,hmac,json,os,re,secrets,stat,tempfile,threading
from pathlib import Path
from protocol import Session

try:
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
 AESGCM=None

MAGIC=b'SWGS\x01'
MAX_PLAINTEXT=16384
MAX_FILE=len(MAGIC)+12+MAX_PLAINTEXT+16
RECORD_NAME=re.compile(r'[0-9a-f]{64}\.session\Z')
DOMAIN=b'SWGoHBrowserCompanion/private-session/v1/'


class StoreError(RuntimeError):
 pass


def normalize_ally_code(value):
 """Accept native nine digits or the familiar 123-456-789 display format."""
 if not isinstance(value,str):return None
 if re.fullmatch(r'[0-9]{9}',value):return value
 if re.fullmatch(r'[0-9]{3}-[0-9]{3}-[0-9]{3}',value):return value.replace('-','')
 return None


def validate(record):
 """Validate through the existing endpoint constructor; never invoke .rpc()."""
 try:
  if type(record) is not dict or set(record)!={'endpoint','authid','token'}:raise ValueError()
  limits={'endpoint':2048,'authid':4096,'token':8192}
  if any(type(record[k]) is not str or not 0<len(record[k])<=limits[k] or not record[k].strip() or any(ord(c)<32 for c in record[k]) for k in limits):raise ValueError()
  safe={k:record[k] for k in limits}
  Session(safe)
  return safe
 except Exception:
  raise StoreError('Saved session data or endpoint is invalid.') from None


def _path(value):
 try:
  raw=os.fspath(value)
  if not isinstance(raw,str) or not raw or '\0' in raw:raise ValueError()
  result=Path(raw)
  if not result.is_absolute() or '..' in result.parts:raise ValueError()
  return result
 except Exception:
  raise StoreError('Private storage paths must be absolute and contain no traversal.') from None


def _no_links(path):
 """Check existing components without following links or Windows junctions."""
 current=Path(path.anchor)
 for part in path.parts[1:]:
  current=current/part
  try:info=current.lstat()
  except FileNotFoundError:continue
  if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):raise StoreError('Private storage paths may not contain links.')


def _private_file(info,*,key=False):
 if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:raise StoreError('Private storage file is invalid.')
 if os.name=='posix':
  allowed=(0o400,0o600) if key else (0o600,)
  if stat.S_IMODE(info.st_mode) not in allowed or info.st_uid!=os.geteuid():raise StoreError('Private storage file permissions or owner are invalid.')


def _directory_info(path):
 _no_links(path);info=path.lstat()
 if not stat.S_ISDIR(info.st_mode):raise StoreError('Private storage directory is invalid.')
 if os.name=='posix' and (stat.S_IMODE(info.st_mode)!=0o700 or info.st_uid!=os.geteuid()):raise StoreError('Private storage directory permissions or owner are invalid.')
 return info


def _read_file(path,limit,*,key=False):
 _no_links(path);before=path.lstat();_private_file(before,key=key)
 flags=os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0)
 descriptor=os.open(path,flags)
 try:
  opened=os.fstat(descriptor);_private_file(opened,key=key)
  if (opened.st_dev,opened.st_ino)!=(before.st_dev,before.st_ino):raise StoreError('Private storage file changed during access.')
  with os.fdopen(descriptor,'rb',closefd=False) as stream:value=stream.read(limit+1)
  if len(value)>limit:raise StoreError('Private storage file exceeds its bound.')
  return value,opened
 finally:os.close(descriptor)


class PrivateSessionStore:
 """Session-store API with encrypted metadata and opaque account filenames."""
 normalize_ally_code=staticmethod(normalize_ally_code)

 def __init__(self,directory,key_file,web_roots=()):
  if AESGCM is None:raise StoreError('Encrypted session storage requires the cryptography dependency; no plaintext fallback is available.')
  try:
   self.directory=_path(directory);self.key_file=_path(key_file)
   if isinstance(web_roots,(str,bytes,os.PathLike)):raise ValueError()
   self.web_roots=tuple(_path(root) for root in web_roots)
   self.lock=threading.RLock();self._outside_web_roots();_no_links(self.directory)
   key,key_info=_read_file(self.key_file,32,key=True)
   if len(key)!=32:raise StoreError('The caller-provisioned master key must contain exactly 32 raw bytes.')
   if self.key_file.parent==self.directory and RECORD_NAME.fullmatch(self.key_file.name):raise StoreError('Master key path conflicts with an account record.')
   # Create only the caller-selected private directory tree, never a key.
   missing=[];cursor=self.directory
   while not cursor.exists():missing.append(cursor);cursor=cursor.parent
   for path in reversed(missing):
    path.mkdir(mode=0o700)
    if os.name=='posix':path.chmod(0o700)
   info=_directory_info(self.directory)
   self._directory_identity=(info.st_dev,info.st_ino)
   self._key_identity=(key_info.st_dev,key_info.st_ino,key_info.st_size,key_info.st_mtime_ns)
   self._cipher=AESGCM(key)
   self._names_key=hmac.digest(key,DOMAIN+b'filename-key','sha256')
   # Authenticate an existing directory before permitting any new writes.
   # A wrong key must not look like an empty account list merely because its
   # keyed filenames differ, or create mixed-key records in that directory.
   self.list_accounts()
  except StoreError:raise
  except Exception:raise StoreError('Encrypted session storage could not be opened securely.') from None

 def _outside_web_roots(self):
  for root in self.web_roots:
   for public in (root,root.resolve(strict=False)):
    if self.directory.is_relative_to(public) or public.is_relative_to(self.directory) or self.key_file.is_relative_to(public):raise StoreError('Session records and master keys must remain outside web roots.')

 def _guard(self):
  self._outside_web_roots();info=_directory_info(self.directory)
  if (info.st_dev,info.st_ino)!=self._directory_identity:raise StoreError('Private storage directory changed.')
  _no_links(self.key_file);key_info=self.key_file.lstat();_private_file(key_info,key=True)
  if (key_info.st_dev,key_info.st_ino,key_info.st_size,key_info.st_mtime_ns)!=self._key_identity:raise StoreError('Master key changed; reopen encrypted storage explicitly.')

 def _account(self,value):
  if value is None or value=='legacy':return 'legacy'
  code=normalize_ally_code(value)
  if code is None:raise StoreError('Choose a valid saved account.')
  return code

 def _name(self,account):return hmac.digest(self._names_key,DOMAIN+b'account/'+account.encode('ascii'),'sha256').hex()+'.session'
 def _aad(self,filename):return DOMAIN+b'account-tag/'+filename.encode('ascii')

 def _decode(self,path):
  raw,_=_read_file(path,MAX_FILE)
  if not raw.startswith(MAGIC) or len(raw)<len(MAGIC)+12+16:raise StoreError('Encrypted session record is invalid.')
  start=len(MAGIC);plain=self._cipher.decrypt(raw[start:start+12],raw[start+12:],self._aad(path.name))
  if len(plain)>MAX_PLAINTEXT:raise StoreError('Encrypted session record exceeds its bound.')
  document=json.loads(plain)
  if type(document) is not dict or set(document)!={'version','account','name','session'} or type(document['version']) is not int or document['version']!=1:raise StoreError('Encrypted session format is invalid.')
  account=self._account(document['account'])
  if document['account']!=account or self._name(account)!=path.name:raise StoreError('Encrypted session account binding is invalid.')
  if type(document['name']) is not str or not 0<len(document['name'])<=256 or '\0' in document['name']:raise StoreError('Encrypted session metadata is invalid.')
  document['session']=validate(document['session'])
  return document

 def _sync_directory(self):
  if os.name!='posix':return
  descriptor=os.open(self.directory,os.O_RDONLY|getattr(os,'O_DIRECTORY',0)|getattr(os,'O_NOFOLLOW',0))
  try:os.fsync(descriptor)
  finally:os.close(descriptor)

 def load(self,ally_code=None):
  try:
   with self.lock:
    self._guard();account=self._account(ally_code);path=self.directory/self._name(account)
    try:document=self._decode(path)
    except FileNotFoundError:return None
    return dict(document['session'])
  except StoreError:raise
  except Exception:raise StoreError('Saved session could not be read securely.') from None

 def save(self,record,ally_code=None,display_name=None):
  temporary=None
  try:
   account=self._account(ally_code);safe=validate(record)
   name=display_name if display_name not in (None,'') else 'Saved account' if account=='legacy' else 'SWGoH account'
   if type(name) is not str or not 0<len(name)<=256 or '\0' in name:raise StoreError('Saved account metadata is invalid.')
   plain=json.dumps(dict(version=1,account=account,name=name,session=safe),ensure_ascii=False,separators=(',',':')).encode('utf8')
   if len(plain)>MAX_PLAINTEXT:raise StoreError('Saved session exceeds its storage bound.')
   with self.lock:
    self._guard();filename=self._name(account);path=self.directory/filename
    if path.exists() or path.is_symlink():_no_links(path);_private_file(path.lstat())
    nonce=secrets.token_bytes(12);encrypted=MAGIC+nonce+self._cipher.encrypt(nonce,plain,self._aad(filename))
    descriptor,temporary=tempfile.mkstemp(prefix='.pending-',suffix='.enc',dir=self.directory)
    try:
     if os.name=='posix':os.fchmod(descriptor,0o600)
     with os.fdopen(descriptor,'wb') as stream:
      descriptor=None;stream.write(encrypted);stream.flush();os.fsync(stream.fileno())
    finally:
     if descriptor is not None:os.close(descriptor)
    self._guard()
    if path.exists() or path.is_symlink():_no_links(path);_private_file(path.lstat())
    os.replace(temporary,path);temporary=None;self._sync_directory()
  except StoreError:raise
  except Exception:raise StoreError('Saved session could not be written securely.') from None
  finally:
   if temporary is not None:
    try:os.unlink(temporary)
    except OSError:pass

 def list_accounts(self):
  try:
   with self.lock:
    self._guard();rows=[]
    for path in self.directory.iterdir():
     if path.is_symlink() or getattr(path.lstat(),'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):raise StoreError('Private storage contains a link.')
     if not RECORD_NAME.fullmatch(path.name):continue
     document=self._decode(path);account=document['account']
     rows.append(dict(allyCode=account,name=document['name'],legacy=account=='legacy'))
    return sorted(rows,key=lambda row:(row['legacy'],row['name'].casefold(),row['allyCode']))
  except StoreError:raise
  except Exception:raise StoreError('Saved accounts could not be listed securely.') from None

 def forget(self,ally_code=None):
  try:
   with self.lock:
    self._guard();path=self.directory/self._name(self._account(ally_code))
    try:_no_links(path);_private_file(path.lstat());path.unlink()
    except FileNotFoundError:return
    self._sync_directory()
  except StoreError:raise
  except Exception:raise StoreError('Saved session could not be removed securely.') from None

 def available(self):
  try:return bool(self.list_accounts())
  except StoreError:return False
