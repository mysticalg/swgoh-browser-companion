import test from 'node:test';import assert from 'node:assert/strict';import {spawnSync} from 'node:child_process';
test('offline resume keeps unchanged pending review speech and retries only missing or changed assets',()=>{
 const script=`import sys,tempfile,json,hashlib
from pathlib import Path
sys.path.insert(0,'tools')
from cantina_custom_interactions_audio import cached_line_valid
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/('a'*64+'.mp3');p.write_bytes(b'cached audio');key='a'*64
 receipt=json.dumps({'id':key,'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 assert cached_line_valid(key,('pending-review',receipt,1),p)
 assert cached_line_valid(key,('ready',receipt,1),p)
 assert not cached_line_valid(key,('failed',receipt,1),p)
 assert not cached_line_valid(key,('pending-review','{bad',1),p)
 p.write_bytes(b'changed');assert not cached_line_valid(key,('pending-review',receipt,1),p)
 p.unlink();assert not cached_line_valid(key,('pending-review',receipt,1),p)
print('cache resume verified')`;
 const result=spawnSync('python',['-c',script],{encoding:'utf8'});assert.equal(result.status,0,result.stderr);assert.match(result.stdout,/cache resume verified/);
});
