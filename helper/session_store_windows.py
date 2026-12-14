"""Game-session storage in the current Windows user's Credential Manager vault."""
import ctypes as C,ctypes.wintypes as W,json,re,threading
from protocol import Session
TARGET='SWGoHBrowserCompanion/GameSession'
ACCOUNT_PREFIX=TARGET+'/'
GENERIC=1;LOCAL_MACHINE=2;NOT_FOUND=1168;MAX_BLOB=2560
# Keep one owner across idle feature reloads and every helper writer, including
# Link running game threads allowed while an ordinary activity is running.
if '_write_lock' not in globals():_write_lock=threading.RLock()
class StoreError(RuntimeError):pass
class Credential(C.Structure):
 _fields_=[('Flags',W.DWORD),('Type',W.DWORD),('TargetName',W.LPWSTR),('Comment',W.LPWSTR),('LastWritten',W.FILETIME),('CredentialBlobSize',W.DWORD),('CredentialBlob',C.POINTER(C.c_ubyte)),('Persist',W.DWORD),('AttributeCount',W.DWORD),('Attributes',C.c_void_p),('TargetAlias',W.LPWSTR),('UserName',W.LPWSTR)]
API=C.WinDLL('Advapi32.dll',use_last_error=True)
API.CredWriteW.argtypes=[C.POINTER(Credential),W.DWORD];API.CredWriteW.restype=W.BOOL
API.CredReadW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.POINTER(C.POINTER(Credential))];API.CredReadW.restype=W.BOOL
API.CredDeleteW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD];API.CredDeleteW.restype=W.BOOL
API.CredEnumerateW.argtypes=[W.LPCWSTR,W.DWORD,C.POINTER(W.DWORD),C.POINTER(C.POINTER(C.POINTER(Credential)))];API.CredEnumerateW.restype=W.BOOL
API.CredFree.argtypes=[C.c_void_p];API.CredFree.restype=None

def normalize_ally_code(value):
 if not isinstance(value,str):return None
 code=''.join(c for c in value if c.isdigit())
 return code if len(code)==9 else None

def validate(record):
 if not isinstance(record,dict) or any(not isinstance(record.get(k),str) or not record[k] for k in ('endpoint','authid','token')):raise StoreError('Saved session data is invalid; link the official game again.')
 safe={k:record[k] for k in ('endpoint','authid','token')}
 try:Session(safe)
 except ValueError:raise StoreError('Saved session endpoint is not approved.') from None
 return safe

def _read(target):
 pointer=C.POINTER(Credential)()
 if not API.CredReadW(target,GENERIC,0,C.byref(pointer)):
  code=C.get_last_error()
  if code==NOT_FOUND:return None
  raise StoreError(f'Windows could not read the saved session (error {code}).')
 try:
  size=pointer.contents.CredentialBlobSize
  if not 0<size<=MAX_BLOB:raise StoreError('Saved session data is invalid; link the official game again.')
  raw=C.string_at(pointer.contents.CredentialBlob,size)
 finally:API.CredFree(pointer)
 try:data=json.loads(raw.decode('utf8'))
 except (ValueError,UnicodeError):raise StoreError('Saved session data is invalid; link the official game again.') from None
 if not isinstance(data,dict) or data.get('version')!=1:raise StoreError('Saved session format is unsupported; link the official game again.')
 return validate(data.get('session'))

def list_accounts():
 count=W.DWORD();items=C.POINTER(C.POINTER(Credential))()
 if not API.CredEnumerateW('SWGoHBrowserCompanion/*',0,C.byref(count),C.byref(items)):
  code=C.get_last_error()
  if code==NOT_FOUND:return []
  raise StoreError(f'Windows could not list saved accounts (error {code}).')
 accounts=[]
 try:
  for i in range(count.value):
   item=items[i].contents;target=item.TargetName or ''
   if target==TARGET:
    accounts.append({'allyCode':'legacy','name':item.UserName or 'Saved account','legacy':True});continue
   if not target.startswith(ACCOUNT_PREFIX):continue
   ally_code=normalize_ally_code(target[len(ACCOUNT_PREFIX):])
   if ally_code:accounts.append({'allyCode':ally_code,'name':item.UserName or 'SWGoH account','legacy':False})
 finally:API.CredFree(items)
 accounts.sort(key=lambda row:(row['legacy'],row['name'].casefold(),row['allyCode']))
 return accounts

def load(ally_code=None):
 if ally_code is None:return _read(TARGET)
 target=TARGET if ally_code=='legacy' else ACCOUNT_PREFIX+(normalize_ally_code(ally_code) or '')
 if not target or target.endswith('/'):
  raise StoreError('Choose a valid saved account.')
 return _read(target)

def _save_unlocked(record,ally_code=None,display_name=None):
 target=TARGET if ally_code is None else ACCOUNT_PREFIX+(normalize_ally_code(ally_code) or '')
 if not target or target.endswith('/'):
  raise StoreError('The account did not return a valid Ally Code; its session was not saved.')
 raw=json.dumps({'version':1,'session':validate(record)},separators=(',',':')).encode('utf8')
 if len(raw)>MAX_BLOB:raise StoreError('The session is too large for Windows Credential Manager.')
 blob=C.create_string_buffer(raw);credential=Credential();credential.Type=GENERIC;credential.TargetName=target;credential.Comment='SWGoH local browser companion game session';credential.CredentialBlobSize=len(raw);credential.CredentialBlob=C.cast(blob,C.POINTER(C.c_ubyte));credential.Persist=LOCAL_MACHINE;credential.UserName=(display_name or 'SWGoH account')[:256]
 try:
  if not API.CredWriteW(C.byref(credential),0):raise StoreError(f'Windows could not save the session (error {C.get_last_error()}).')
 finally:C.memset(blob,0,len(raw))

def save(record,ally_code=None,display_name=None):
 with _write_lock:return _save_unlocked(record,ally_code,display_name)

def save_if_absent(record,ally_code,display_name=None):
 """Atomically create a missing local slot; never replace another sign-in.

 Coordinates writers using this helper module, not external vault editors.
 Return created/already-saved/different; the last two perform no write.
 """
 code=normalize_ally_code(ally_code)
 if not code:raise StoreError('Choose a valid saved account to restore.')
 record=validate(record)
 with _write_lock:
  existing=load(code)
  if existing is not None:return 'already-saved' if existing==record else 'different'
  _save_unlocked(record,code,display_name)
  return 'created'

def _forget_unlocked(ally_code=None):
 target=TARGET if ally_code is None or ally_code=='legacy' else ACCOUNT_PREFIX+(normalize_ally_code(ally_code) or '')
 if target.endswith('/'):
  raise StoreError('Choose a valid saved account.')
 if not API.CredDeleteW(target,GENERIC,0):
  code=C.get_last_error()
  if code!=NOT_FOUND:raise StoreError(f'Windows could not remove the saved session (error {code}).')

def forget(ally_code=None):
 with _write_lock:return _forget_unlocked(ally_code)

def available():
 try:return bool(list_accounts())
 except StoreError:return False
