import {SELECTED_DIALOGUE_PUBLICATION,publicationOptions,assertPublicationSelection,validatePublicationMetadata,DIALOGUE_METADATA_KEYS} from './cantina-custom-interactions/publication-selection.js';
import {readFile,lstat,realpath} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';

export const LEGACY_DIALOGUE_METADATA=Object.freeze({
 'database.json':{sha256:'8e5c792f00f403bca9a498d14941e3c693994d2dd153d5acaa1e5cb8f795f9cf',bytes:1023706},
 'native-definitions.json':{sha256:'1a5f5d0235d743d825554a4cd54568825d3f97d915b270b778023db0087754d2',bytes:552645},
 'audio/dialogue-audio-manifest.json':{sha256:'5441a7579fe64f990260d0ed119d48df0fed24413821c7604e7acfba0c2533ef',bytes:10990},
 'audio/classic-manifest.json':{sha256:'6d4404697b141b9084997c0d8880bdad7010a95000a5b794dc3f1c6c0565d08c',bytes:1713380},
 'audio/delivery-settings.json':{sha256:'701b0d2f211c884f25e319c5c90efb01cdd6412902d74432a665cb148e0162f3',bytes:1004}
});

for(const receipt of Object.values(LEGACY_DIALOGUE_METADATA))Object.freeze(receipt);
// Publish only runtime manifests and their admitted recordings. Never recurse
// into references, auditions, or unreviewed/withdrawn generated speech.
export async function emitCantinaDialogueAssets(root,emitFile,{publicationSelection=SELECTED_DIALOGUE_PUBLICATION}={}){
 const prefix='assets/cantina-custom-interactions/',base=path.join(root,prefix);
 try{await lstat(base);}catch(e){if(e.code==='ENOENT')return;throw e;}
 const sourceRoot=await realpath(root),seen=new Map();
 async function bytes(relative){
  const absolute=path.resolve(base,relative),stat=await lstat(absolute);
  if(stat.isSymbolicLink()||!stat.isFile()||stat.size>4*1024*1024||!(await realpath(absolute)).startsWith(sourceRoot+path.sep))throw Error('Invalid dialogue runtime asset');
  return readFile(absolute);
 }
 async function emit(relative,sha,size){
  if(!/^[A-Za-z0-9_./-]+$/.test(relative)||relative.split('/').includes('..')||relative.startsWith('/'))throw Error('Invalid static dialogue path');
  const prior=seen.get(relative);if(prior){if((sha&&prior.sha!==sha)||(size!==undefined&&prior.source.length!==size))throw Error('Conflicting immutable shared dialogue receipt');return;}
  const source=await bytes(relative),actual=createHash('sha256').update(source).digest('hex');
  if((sha&&actual!==sha)||(size!==undefined&&source.length!==size))throw Error('Dialogue audio fingerprint or byte count mismatch');
  seen.set(relative,{sha:actual,source});
 }
 const files=['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json'];
 const metadata={};for(const file of files){metadata[file]=JSON.parse(await bytes(file));const pin=publicationSelection?LEGACY_DIALOGUE_METADATA[file]:null;await emit(file,pin?.sha256,pin?.bytes);}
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
 // Add only ONE explicitly pinned immutable publication; old flat paths never
 // receive its JSON. Validate all bytes before emitting any build asset.
 if(publicationSelection){
  assertPublicationSelection(publicationSelection);await emit(publicationSelection.path,publicationSelection.sha256,publicationSelection.bytes);const pub=JSON.parse(seen.get(publicationSelection.path).source),versioned={};publicationOptions(pub,publicationSelection);
  for(const r of pub.metadata){await emit(r.path,r.sha256,r.bytes);const key=DIALOGUE_METADATA_KEYS.find(k=>pub.metadataPaths[k]===r.path);versioned[key]=JSON.parse(seen.get(r.path).source);}
  validatePublicationMetadata(pub,versioned,publicationSelection);
  for(const r of pub.media)await emit(r.path,r.sha256,r.bytes);
 }
 for(const [relative,row]of seen)emitFile({type:'asset',fileName:prefix+relative,source:row.source});

}
