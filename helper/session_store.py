"""Select the existing Windows vault or the explicit encrypted private service store."""
import os
from pathlib import Path
from runtime_config import server_mode,data_directory

if not server_mode() and os.name=='nt':
 from session_store_windows import *
elif server_mode():
 from private_session_store import PrivateSessionStore,StoreError,validate,normalize_ally_code
 _instance=None
 def _store():
  global _instance
  if _instance is None:
   key=os.environ.get('SWGOH_SESSION_KEY_FILE','')
   if not key:raise StoreError('Configure the private service session key file.')
   _instance=PrivateSessionStore(data_directory()/'sessions',Path(key),web_roots=(Path(__file__).resolve().parents[1]/'dist',))
  return _instance
 def load(ally_code=None):return _store().load(ally_code)
 def save(record,ally_code=None,display_name=None):return _store().save(record,ally_code,display_name)
 def list_accounts():return _store().list_accounts()
 def forget(ally_code=None):return _store().forget(ally_code)
 def available():
  try:return _store().available()
  except StoreError:return False

else:
 class StoreError(RuntimeError):pass
 def normalize_ally_code(value):
  import re
  if not isinstance(value,str):return None
  code=value.replace('-','')
  return code if re.fullmatch(r'[0-9]{9}',code) else None
 def list_accounts():return []
 def available():return False
 def load(ally_code=None):raise StoreError('Configure the encrypted private service store on this platform.')
 def save(record,ally_code=None,display_name=None):raise StoreError('Configure the encrypted private service store on this platform.')
 def forget(ally_code=None):raise StoreError('Configure the encrypted private service store on this platform.')
