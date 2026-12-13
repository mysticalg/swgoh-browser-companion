import {readFile,lstat,realpath} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';

// Publish only runtime manifests and their admitted recordings. Never recurse
// into references, auditions, or unreviewed/withdrawn generated speech.
export async function emitCantinaDialogueAssets(root,emitFile){
 const prefix='assets/cantina-custom-interactions/',base=path.join(root,prefix);
 try{await lstat(base);}catch(e){if(e.code==='ENOENT')return;throw e;}
 const sourceRoot=await realpath(root),seen=new Set();
 async function bytes(relative){
  const absolute=path.resolve(base,relative),stat=await lstat(absolute);
  if(stat.isSymbolicLink()||!stat.isFile()||stat.size>4*1024*1024||!(await realpath(absolute)).startsWith(sourceRoot+path.sep))throw Error('Invalid dialogue runtime asset');
  return readFile(absolute);
 }
 async function emit(relative,sha){
  if(seen.has(relative))return;const source=await bytes(relative);
  if(sha&&createHash('sha256').update(source).digest('hex')!==sha)throw Error('Dialogue audio fingerprint mismatch');
  seen.add(relative);emitFile({type:'asset',fileName:prefix+relative,source});
 }
 const files=['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json'];
 const metadata={};for(const file of files){metadata[file]=JSON.parse(await bytes(file));await emit(file);}
 const delivery=metadata['audio/delivery-settings.json'];
 if(delivery.timeStretchAllowed!==false||delivery.playbackRate!==1||delivery.baseTempo!==1)throw Error('Natural dialogue timing required');
 const ready=metadata['audio/dialogue-audio-manifest.json'].entries.filter(r=>r.status==='ready');
 if(ready.length>4)throw Error('Unreviewed dialogue expansion');
 for(const row of ready){
  if(!/^(classic|generated)\/[a-f0-9]{64}\.mp3$/.test(row.file)||!/^[a-f0-9]{64}$/.test(row.sha256))throw Error('Invalid dialogue audio receipt');
  await emit('audio/'+row.file,row.sha256);
 }
 for(const row of metadata['audio/classic-manifest.json'].clips){
  if(row.status!=='cached'||row.mappingReviewed!==true||!row.definitions?.length)continue;
  if(!/^[a-f0-9]{64}\.mp3$/.test(row.file)||!/^[a-f0-9]{64}$/.test(row.sha256))throw Error('Invalid classic audio receipt');
  await emit('audio/classic/'+row.file,row.sha256);
 }
}
