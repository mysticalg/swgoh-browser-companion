import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import {createHash} from 'node:crypto';import {spawnSync} from 'node:child_process';
test('immutable publisher is repeatable and rejects changed admitted media',()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'cantina-publication-')),root=path.join(dir,'root'),out=path.join(dir,'out'),id='a'.repeat(64),bytes=Buffer.from([1,2,3]),sha=createHash('sha256').update(bytes).digest('hex');
 try{fs.mkdirSync(path.join(root,'audio','classic'),{recursive:true});for(const n of ['database.json','native-definitions.json'])fs.writeFileSync(path.join(root,n),'{}');fs.writeFileSync(path.join(root,'audio','classic',id+'.mp3'),bytes);
 const write=(name,value)=>fs.writeFileSync(path.join(root,'audio',name),JSON.stringify(value));write('delivery-settings.json',{timeStretchAllowed:false,baseTempo:1,playbackRate:1});write('dialogue-audio-manifest.json',{entries:[{id,status:'ready',kind:'original-recording',file:'classic/'+id+'.mp3',sha256:sha}]});write('classic-manifest.json',{clips:[]});
 const run=()=>spawnSync('python',['tools/cantina_custom_interactions_publish.py','--root',root,'--output',out],{encoding:'utf8'});const a=run(),b=run();assert.equal(a.status,0,a.stderr);assert.equal(b.status,0,b.stderr);assert.equal(a.stdout,b.stdout);const revision=JSON.parse(a.stdout).revision;const receipt=JSON.parse(fs.readFileSync(path.join(out,'metadata',revision,'publication.json')));assert.equal(receipt.metadata.length,5);assert.equal(receipt.media.length,1);
 fs.writeFileSync(path.join(root,'audio','classic',id+'.mp3'),'changed');assert.notEqual(run().status,0);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
