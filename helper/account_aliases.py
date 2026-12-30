"""Private, editable display labels. No credentials or game-account mutations."""
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
import threading

if '_guard' not in globals():_guard=threading.RLock()
MAX_BYTES=65536
MAX_LENGTH=256

def valid_code(value):
 return isinstance(value,str) and (value=='legacy' or re.fullmatch(r'[0-9]{9}',value) is not None)

def location():
 from runtime_config import data_directory
 return data_directory()/'account-aliases-v1.json'

def read(path=None):
 path=Path(path) if path is not None else location()
 with _guard:
  try:
   if path.stat().st_size>MAX_BYTES:raise ValueError('Account alias file is too large')
   value=json.loads(path.read_text(encoding='utf8'))
  except FileNotFoundError:return {}
  if not isinstance(value,dict) or set(value)!={'schema','aliases'} or value['schema']!=1 or not isinstance(value['aliases'],dict):raise ValueError('Invalid account aliases')
  aliases=value['aliases']
  if len(aliases)>100 or any(not valid_code(code) or not isinstance(alias,str) or len(alias)>MAX_LENGTH or not alias.isprintable() for code,alias in aliases.items()):raise ValueError('Invalid account alias')
  return dict(aliases)

def update(code,alias,known_codes,path=None):
 if not valid_code(code) or code not in known_codes:raise ValueError('Choose a saved account')
 if not isinstance(alias,str) or len(alias)>MAX_LENGTH or (alias and not alias.isprintable()):raise ValueError('Use a label of up to 256 characters')
 alias=alias.strip();path=Path(path) if path is not None else location()
 with _guard:
  aliases=read(path)
  if alias:aliases[code]=alias
  else:aliases.pop(code,None)
  if len(aliases)>100:raise ValueError('Too many aliases')
  data=json.dumps(dict(schema=1,aliases=aliases),ensure_ascii=False).encode('utf8')
  if len(data)>MAX_BYTES:raise ValueError('Account alias file is too large')
  path.parent.mkdir(parents=True,exist_ok=True)
  with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as temporary:
   name=temporary.name
   try:
    temporary.write(data);temporary.close();os.replace(name,path)
   finally:
    temporary.close();Path(name).unlink(missing_ok=True)
 return dict(allyCode=code,alias=alias)

def decorate(accounts):
 try:aliases=read()
 except (OSError,ValueError):aliases={}
 return [dict(row,alias=aliases.get(str(row.get('allyCode')),'')) for row in accounts]

def install(server=None):
 server=server or sys.modules.get('__main__')
 if not hasattr(server,'Handler') or not callable(getattr(server,'saved_accounts',None)):return
 if not getattr(server.saved_accounts,'_account_aliases',False):
  original_saved=server.saved_accounts
  def saved_accounts():return decorate(original_saved())
  saved_accounts._account_aliases=True;server.saved_accounts=saved_accounts
 handler=server.Handler
 if handler.__dict__.get('_account_aliases_installed'):return
 original_get,original_post=handler.do_GET,handler.do_POST
 def authorized(request,write=False):
  from web_origin import trusted
  if not request.allowed():request.reply({'error':'Invalid host'},403);return False
  origin=request.headers.get('Origin')
  if origin and not trusted(origin):request.reply({'error':'Untrusted origin'},403);return False
  nonce=request.headers.get('X-Companion-Nonce','')
  if write and (not nonce.isascii() or not secrets.compare_digest(nonce,server.NONCE)):
   request.reply({'error':'Refresh the companion before saving an alias'},403);return False
  return True
 def do_GET(self):
  if self.path!='/api/account-aliases':return original_get(self)
  if not authorized(self):return
  try:
   known={str(row['allyCode']) for row in server.saved_accounts()}
   value={code:alias for code,alias in read().items() if code in known}
   return self.reply(dict(schema=1,aliases=value))
  except (OSError,ValueError):return self.reply({'error':'Account aliases could not be read'},503)
 def do_POST(self):
  if self.path!='/api/account-aliases':return original_post(self)
  if not authorized(self,True):return
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=2048:raise ValueError('Use a label of up to 256 characters')
   payload=json.loads(self.rfile.read(size))
   if not isinstance(payload,dict) or set(payload)!={'allyCode','alias'}:raise ValueError('Choose an account and alias')
   known={str(row['allyCode']) for row in server.saved_accounts()}
   result=update(payload['allyCode'],payload['alias'],known)
  except (OSError,ValueError,TypeError,RecursionError):return self.reply({'error':'Alias could not be saved. Choose a saved account and a label of up to 256 characters.'},400)
  return self.reply(result)
 handler.do_GET=do_GET;handler.do_POST=do_POST;handler._account_aliases_installed=True
