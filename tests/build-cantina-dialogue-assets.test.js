import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {emitCantinaDialogueAssets} from '../build-cantina-dialogue-assets.js';

async function fixture(run){
 const root=await fs.mkdtemp(path.join(os.tmpdir(),'swgoh-dialogue-'));
 const base=path.join(root,'assets/cantina-custom-interactions');
 const write=async(file,value)=>{const p=path.join(base,file);await fs.mkdir(path.dirname(p),{recursive:true});await fs.writeFile(p,typeof value==='object'&&!Buffer.isBuffer(value)?JSON.stringify(value):value);};
 const sound=Buffer.from('reviewed-natural-recording'),hash=createHash('sha256').update(sound).digest('hex'),file=hash+'.mp3';
 await write('database.json',{});await write('native-definitions.json',{});
 await write('audio/delivery-settings.json',{timeStretchAllowed:false,playbackRate:1,baseTempo:1});
 await write('audio/dialogue-audio-manifest.json',{entries:[{status:'ready',file:'generated/'+file,sha256:hash},{status:'pending-review',file:'generated/unreviewed.mp3'}]});
 await write('audio/classic-manifest.json',{clips:[{status:'cached',mappingReviewed:true,definitions:['VADER'],file,sha256:hash},{status:'cached',mappingReviewed:false,file:'unmapped.mp3'}]});
 await write('audio/generated/'+file,sound);await write('audio/classic/'+file,sound);
 await write('audio/references/private.wav','not-runtime');await write('audio/generated/unreviewed.mp3','not-runtime');
 try{await run({root,write,file});}finally{assert.equal(path.dirname(root),path.resolve(os.tmpdir()));await fs.rm(root,{recursive:true,force:true});}
}
test('emits exact admitted media, excludes references and pending/unmapped recordings',()=>fixture(async({root,file})=>{
 const rows=[];await emitCantinaDialogueAssets(root,row=>rows.push(row),{publicationSelection:null});
 assert.equal(rows.length,7);assert(rows.some(r=>r.fileName.endsWith('generated/'+file)));
 assert(!rows.some(r=>/references|unreviewed|unmapped/.test(r.fileName)));
}));
test('changed audio and changed natural timing stop the build',()=>fixture(async({root,write,file})=>{
 await write('audio/generated/'+file,'changed');await assert.rejects(emitCantinaDialogueAssets(root,()=>{},{publicationSelection:null}),/fingerprint/);
 await write('audio/delivery-settings.json',{timeStretchAllowed:true,playbackRate:1,baseTempo:1});await assert.rejects(emitCantinaDialogueAssets(root,()=>{},{publicationSelection:null}),/Natural/);
}));
