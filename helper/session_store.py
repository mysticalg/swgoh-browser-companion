"""Game-session storage in the current Windows user's Credential Manager vault."""
import ctypes as C,ctypes.wintypes as W,json
from protocol import Session
TARGET='SWGoHBrowserCompanion/GameSession'
GENERIC=1;LOCAL_MACHINE=2;NOT_FOUND=1168;MAX_BLOB=2560
class StoreError(RuntimeError):pass
class Credential(C.Structure):
 _fields_=[('Flags',W.DWORD),('Type',W.DWORD),('TargetName',W.LPWSTR),('Comment',W.LPWSTR),('LastWritten',W.FILETIME),('CredentialBlobSize',W.DWORD),('CredentialBlob',C.POINTER(C.c_ubyte)),('Persist',W.DWORD),('AttributeCount',W.DWORD),('Attributes',C.c_void_p),('TargetAlias',W.LPWSTR),('UserName',W.LPWSTR)]
API=C.WinDLL('Advapi32.dll',use_last_error=True)
API.CredWriteW.argtypes=[C.POINTER(Credential),W.DWORD];API.CredWriteW.restype=W.BOOL
API.CredReadW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.POINTER(C.POINTER(Credential))];API.CredReadW.restype=W.BOOL
API.CredDeleteW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD];API.CredDeleteW.restype=W.BOOL
API.CredFree.argtypes=[C.c_void_p];API.CredFree.restype=None

def validate(record):
 if not isinstance(record,dict) or any(not isinstance(record.get(k),str) or not record[k] for k in ('endpoint','authid','token')):raise StoreError('Saved session data is invalid; link the official game again.')
 safe={k:record[k] for k in ('endpoint','authid','token')}
 try:Session(safe)
 except ValueError:raise StoreError('Saved session endpoint is not approved.') from None
 return safe

def load():
 pointer=C.POINTER(Credential)()
 if not API.CredReadW(TARGET,GENERIC,0,C.byref(pointer)):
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

def save(record):
 raw=json.dumps({'version':1,'session':validate(record)},separators=(',',':')).encode('utf8')
 if len(raw)>MAX_BLOB:raise StoreError('The session is too large for Windows Credential Manager.')
 blob=C.create_string_buffer(raw);credential=Credential();credential.Type=GENERIC;credential.TargetName=TARGET;credential.Comment='SWGoH local browser companion game session';credential.CredentialBlobSize=len(raw);credential.CredentialBlob=C.cast(blob,C.POINTER(C.c_ubyte));credential.Persist=LOCAL_MACHINE;credential.UserName='SWGoHBrowserCompanion'
 try:
  if not API.CredWriteW(C.byref(credential),0):raise StoreError(f'Windows could not save the session (error {C.get_last_error()}).')
 finally:C.memset(blob,0,len(raw))

def forget():
 if not API.CredDeleteW(TARGET,GENERIC,0):
  code=C.get_last_error()
  if code!=NOT_FOUND:raise StoreError(f'Windows could not remove the saved session (error {code}).')

def available():
 try:return load() is not None
 except StoreError:return False
