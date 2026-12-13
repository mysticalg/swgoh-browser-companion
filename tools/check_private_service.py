"""Linux/private-mode startup smoke with synthetic keys, no account or game RPC."""
import json,os,subprocess,sys,tempfile,time,urllib.request,urllib.error
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='private-service-smoke-') as temporary:
 private=Path(temporary);private.chmod(0o700);key=private/'sessions.key';key.write_bytes(os.urandom(32));key.chmod(0o600)
 transport=rsa.generate_private_key(public_exponent=65537,key_size=2048);pem=private/'migration.pem';pem.write_bytes(transport.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));pem.chmod(0o600)
 env={**os.environ,'SWGOH_SERVER_MODE':'1','SWGOH_PUBLIC_ORIGIN':'https://private.invalid','SWGOH_PRIVATE_DATA_DIR':str(private/'state'),'SWGOH_SESSION_KEY_FILE':str(key),'SWGOH_MIGRATION_KEY_FILE':str(pem),'SWGOH_PORT':'18865','SWGOH_AUTOMATION_ENABLED':'0','PYTHONDONTWRITEBYTECODE':'1'}
 process=subprocess.Popen([sys.executable,str(root/'helper/server.py'),'--no-browser','--no-auto-connect','--saved-only'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 try:
  data=None
  for attempt in range(80):
   if process.poll() is not None:raise AssertionError('Private helper startup failed: '+process.stderr.read().decode(errors='replace')[-3000:])
   try:
    with urllib.request.urlopen('http://127.0.0.1:18865/api/status',timeout=2) as response:data=json.load(response)
    break
   except (OSError,ValueError):time.sleep(.1)
  assert data is not None and data['busy'] is False and not data['savedAccounts']
  for path in ['/api/connect','/api/live-controls','/api/accounts/action']:
   request=urllib.request.Request('http://127.0.0.1:18865'+path,data=b'{}',headers={'Origin':'https://private.invalid','X-Companion-Nonce':data['nonce'],'Content-Type':'application/json'},method='POST')
   try:urllib.request.urlopen(request,timeout=3);raise AssertionError('Read-only gate did not block '+path)
   except urllib.error.HTTPError as error:assert error.code==423,(path,error.code)
  preferences={'schema':1,'values':{'swgoh-scene-view-v1':'roster-room'}}
  request=urllib.request.Request('http://127.0.0.1:18865/api/browser-settings',data=json.dumps(preferences).encode(),headers={'Origin':'https://private.invalid','X-Companion-Nonce':data['nonce'],'Content-Type':'application/json'},method='POST')
  with urllib.request.urlopen(request,timeout=3) as response:assert json.load(response)==preferences
  with urllib.request.urlopen('http://127.0.0.1:18865/api/browser-settings',timeout=3) as response:assert json.load(response)['values']==preferences['values']
  request=urllib.request.Request('http://127.0.0.1:18865/api/browser-settings',data=b'{"schema":1,"values":{"token":"synthetic-invalid"}}',headers={'Origin':'https://private.invalid','X-Companion-Nonce':data['nonce'],'Content-Type':'application/json'},method='POST')
  try:urllib.request.urlopen(request,timeout=3);raise AssertionError('Scene preference allowlist accepted an unknown key')
  except urllib.error.HTTPError as error:assert error.code==400
  with urllib.request.urlopen('http://127.0.0.1:18865/api/migration/public-key',timeout=3) as response:assert json.load(response)['algorithm']=='RSA-OAEP-SHA256+AES-256-GCM'
  with urllib.request.urlopen('http://127.0.0.1:18865/',timeout=3) as response:
   body=response.read();assert b'swgoh-companion-base' in body or '--allow-local-index' in sys.argv
  print(json.dumps(dict(passed=True,privateStartup=True,readonlyGates=3,scenePreferencePersistence=True,savedAccounts=0,gameOperations=0)))
 finally:
  process.terminate()
  try:process.wait(timeout=8)
  except subprocess.TimeoutExpired:process.kill();process.wait()
  process.stderr.close()
