import {SELECTED_DIALOGUE_PUBLICATION,validatePublicationMetadata} from '../cantina-custom-interactions/publication-selection.js';
import {loadDialoguePublication} from '../cantina-custom-interactions/load-publication.js';
/** Offline emitter/built-payload audit. No network, speech generation or builds. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash,webcrypto} from 'node:crypto';
import assert from 'node:assert/strict';
import {emitCantinaDialogueAssets,LEGACY_DIALOGUE_METADATA} from '../build-cantina-dialogue-assets.js';
import {createPrimaryRuntime} from '../cantina-custom-interactions/primary-runtime.js';

export const PREFIX='assets/cantina-custom-interactions/';
export const MANIFESTS=['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json'];
const sha=b=>createHash('sha256').update(b).digest('hex');
const ROOT=fileURLToPath(new URL('../',import.meta.url));

export function admitPayload(rows){
 const files=new Map();
 for(const row of rows){
  assert.equal(row.type,'asset');assert(!files.has(row.fileName),'Duplicate emitted dialogue path');
  assert(row.fileName.startsWith(PREFIX),'Unexpected dialogue namespace');
  files.set(row.fileName,Buffer.from(row.source));
 }
 const metadata=Object.fromEntries(MANIFESTS.map(name=>[name,JSON.parse(files.get(PREFIX+name)?.toString()??'null')]));
 assert(MANIFESTS.every(name=>metadata[name]),'Missing runtime manifest');
 const delivery=metadata['audio/delivery-settings.json'];
 assert.equal(delivery.timeStretchAllowed,false);assert.equal(delivery.playbackRate,1);assert.equal(delivery.baseTempo,1);
 const allowed=new Map(MANIFESTS.map(name=>[PREFIX+name,null]));
 const ready=metadata['audio/dialogue-audio-manifest.json'].entries.filter(row=>row.status==='ready');
 assert(ready.length<=4,'Unexpected unreviewed dialogue expansion');
 function add(name,digest){
  assert(/^[a-f0-9]{64}$/.test(digest),'Invalid media SHA');
  if(allowed.has(name)&&allowed.get(name)!==null)assert.equal(allowed.get(name),digest,'Conflicting shared media receipt');
  allowed.set(name,digest);
 }
 for(const row of ready){assert(/^(classic|generated)\/[a-f0-9]{64}\.mp3$/.test(row.file),'Invalid ready media path');add(PREFIX+'audio/'+row.file,row.sha256);}
 const classic=metadata['audio/classic-manifest.json'].clips.filter(row=>row.status==='cached'&&row.mappingReviewed===true&&row.definitions?.length);
 for(const row of classic){assert(/^[a-f0-9]{64}\.mp3$/.test(row.file),'Invalid reviewed original media path');add(PREFIX+'audio/classic/'+row.file,row.sha256);}
 const legacyNames=new Set(allowed.keys());let publication=null;
 const selection=SELECTED_DIALOGUE_PUBLICATION,pubName=PREFIX+selection.path;
 if(files.has(pubName)){
  const bytes=files.get(pubName);assert.equal(bytes.length,selection.bytes);assert.equal(sha(bytes),selection.sha256,'Selected publication SHA mismatch');const receipt=JSON.parse(bytes);const versioned={};
  for(const r of receipt.metadata){const bytes=files.get(PREFIX+r.path);assert(bytes,'Missing selected immutable metadata');assert.equal(bytes.length,r.bytes);assert.equal(sha(bytes),r.sha256,'Selected metadata SHA mismatch');const key=MANIFESTS.find(k=>receipt.metadataPaths[k]===r.path);versioned[key]=JSON.parse(bytes);add(PREFIX+r.path,r.sha256);}
  const options=validatePublicationMetadata(receipt,versioned);add(pubName,selection.sha256);for(const r of receipt.media){add(PREFIX+r.path,r.sha256);assert.equal(files.get(PREFIX+r.path)?.length,r.bytes,'Selected media byte count mismatch');}
  for(const [key,r]of Object.entries(LEGACY_DIALOGUE_METADATA)){assert.equal(files.get(PREFIX+key).length,r.bytes,'Legacy flat metadata changed');assert.equal(sha(files.get(PREFIX+key)),r.sha256,'Legacy flat metadata changed');}
  publication={receipt,options,metadata:versioned};
 }
 assert.deepEqual([...files.keys()].sort(),[...allowed.keys()].sort(),'Unexpected references/auditions/pending/withdrawn/unmapped payload');
 for(const [name,digest] of allowed)if(digest)assert.equal(sha(files.get(name)),digest,'Admitted media hash mismatch');
 const original=[...legacyNames].filter(name=>name.startsWith(PREFIX+'audio/classic/'));
 const generated=[...legacyNames].filter(name=>name.startsWith(PREFIX+'audio/generated/'));
 const inventory=Object.fromEntries([...files].sort(([a],[b])=>a.localeCompare(b)).map(([name,raw])=>[name,{size:raw.length,sha256:sha(raw)}]));
 return {files,metadata,publication,report:{files:legacyNames.size,bytes:[...legacyNames].reduce((n,k)=>n+files.get(k).length,0),totalFiles:files.size,totalBytes:[...files.values()].reduce((n,b)=>n+b.length,0),activePublication:publication?{revision:selection.revision,sha256:selection.sha256,readyDialogue:publication.options.approvedDialogueIds.length,metadataFiles:6,media:publication.receipt.media.length,addedFiles:files.size-legacyNames.size,addedBytes:[...files].filter(([k])=>!legacyNames.has(k)).reduce((n,[,b])=>n+b.length,0)}:null,jsonManifests:MANIFESTS.slice(),originalMedia:original.length,generatedMedia:generated.length,readyDialogue:ready.length,inventorySha256:sha(JSON.stringify(Object.fromEntries(Object.entries(inventory).filter(([name])=>legacyNames.has(name))))),totalInventorySha256:sha(JSON.stringify(inventory))}};
}

export function privateAssetBase(index,origin='https://offline.invalid'){
 const matches=[...index.matchAll(/<meta\s+name=["']swgoh-companion-base["']\s+content=["']([^"']+)["']\s*\/?\s*>/g)];
 assert.equal(matches.length,1,'Exactly one private base meta required');assert.equal(matches[0][1],'/starwars/');
 return new URL(PREFIX,new URL(matches[0][1],origin+'/')).href;
}

export async function exerciseStaticRuntime(payload,assetBase,{publication=false}={}){
 const calls=[],base=new URL(assetBase),decoded=new Map(),metadata=publication?payload.publication.metadata:payload.metadata;let starts=0;
 for(const row of metadata['audio/dialogue-audio-manifest.json'].entries)if(row.status==='ready')decoded.set(row.sha256,row.duration);
 for(const row of metadata['audio/classic-manifest.json'].clips)if(row.status==='cached')decoded.set(row.sha256,row.duration||1);
 const context={state:'running',destination:{},createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),createBufferSource:()=>({connect(){},disconnect(){},start(){starts++;},stop(){}}),decodeAudioData:async bytes=>({duration:decoded.get(sha(Buffer.from(bytes)))||1})};
 const fetcher=async value=>{
  const url=new URL(value);assert.equal(url.origin,base.origin,'External fetch rejected');assert(url.href.startsWith(base.href),'Outside dialogue namespace');
  assert.equal(url.search,'');assert.equal(url.hash,'');assert.equal(url.username,'');assert.equal(url.password,'');
  const name=PREFIX+url.pathname.slice(base.pathname.length);assert(payload.files.has(name),'Runtime path was not emitted: '+name);
  calls.push(name);return new Response(payload.files.get(name));
 };
 const options=publication?await loadDialoguePublication({assetBase,fetcher,crypto:webcrypto}):{},loaderRequests=calls.length;
 const runtime=await createPrimaryRuntime({assetBase,...options,fetcher,nativeEffectsContext:()=>context,nativeEffectsEnabled:()=>true,nativeEffectsVolume:()=>.5,isCurrent:()=>true,seed:'offline-payload-check',host:{hidden:false},projectHead:()=>null,safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){}}),crypto:webcrypto});
 try{
  assert.deepEqual(calls.slice(loaderRequests),MANIFESTS.map(name=>PREFIX+(options.metadataPaths?.[name]||name)),'Runtime must load exactly five static manifests');
  runtime.frame(0);
  const expected=options.preloadDialogueLimit??metadata['audio/dialogue-audio-manifest.json'].entries.filter(r=>r.status==='ready').length,deadline=performance.now()+5000;
  let preload;do{await new Promise(resolve=>setTimeout(resolve,10));preload=runtime.inspect().dialogue;}while((preload.loading!==0||preload.cached!==expected)&&performance.now()<deadline);
  assert.equal(preload.cached,expected,'Ready dialogue failed static preload');
  assert.equal(preload.loading,0,'Dialogue preload did not settle');
  const definition=metadata['audio/classic-manifest.json'].clips.find(row=>row.status==='cached'&&row.mappingReviewed===true&&row.definitions?.some(id=>metadata['native-definitions.json'].definitions[id]?.type===1))?.definitions.find(id=>metadata['native-definitions.json'].definitions[id]?.type===1);
  assert(definition,'A reviewed original identity is required for path proof');
  const accountKey='111111111',instanceId='offline-owned-instance';
  runtime.confirmedProjection({ready:true,scope:{accounts:[accountKey]},frames:[{source:'confirmed-snapshot',confirmed:true,profile:{allyCode:accountKey,snapshotRevision:'offline-fixture',syncedAt:1,rosterCount:1,roster:[{definition,instanceId,type:1}]}}]});
  runtime.setScenePolicy('roster');
  const sound=await runtime.clickCharacter({accountKey,instanceId,definition,id:accountKey+':'+instanceId},{scope:'roster'});
  assert(sound,'Reviewed original click media failed static resolution');
  return {loaderRequests,manifestsFetched:5,mediaFetched:calls.length-5-loaderRequests,requests:calls,externalRequests:0,syntheticAccountFixture:true,audioDecodeStub:true,speakerAudibilityVerified:false,bufferSourceStarts:starts};
 }finally{runtime.dispose();}
}

async function diskFiles(directory,prefix=''){
 const rows=[];
 for(const entry of await fs.readdir(directory,{withFileTypes:true})){assert(!entry.isSymbolicLink(),'Built payload links forbidden');const name=prefix+entry.name;if(entry.isDirectory())rows.push(...await diskFiles(path.join(directory,entry.name),name+'/'));else {assert(entry.isFile());rows.push(name);}}
 return rows;
}

export async function checkDialoguePayload({root=ROOT,buildDir=null,includePublication=true}={}){
 const rows=[];await emitCantinaDialogueAssets(root,row=>rows.push(row),includePublication?{}:{publicationSelection:null});const payload=admitPayload(rows);
 let index='<head><meta name="swgoh-companion-base" content="/starwars/"></head>',builtRuntime=false;
 if(buildDir){
  buildDir=path.resolve(buildDir);const directory=path.join(buildDir,PREFIX),actual=await diskFiles(directory);
  assert.deepEqual(actual.map(name=>PREFIX+name).sort(),[...payload.files.keys()].sort(),'Built payload differs from emitter admission');
  for(const [name,raw] of payload.files)assert.equal(sha(await fs.readFile(path.join(buildDir,name))),sha(raw),'Built media/manifest mismatch');
  index=await fs.readFile(path.join(buildDir,'index.html'),'utf8');
  // Root adds this meta only to packaged bytes; prove the SAME injection here,
  // without modifying the frozen build while its owner/browser is reading it.
  if(!index.includes('swgoh-companion-base')){assert.equal(index.split('<head>').length,2);index=index.replace('<head>','<head><meta name="swgoh-companion-base" content="/starwars/">');}
  const scripts=[...index.matchAll(/<script[^>]+src=["']([^"']+)["']/g)].map(match=>match[1]);assert(scripts.length);
  let code='';for(const script of scripts){assert(!/^(?:https?:)?\/\//.test(script),'External entry script');const url=new URL(script,'https://offline.invalid/starwars/');assert(url.pathname.startsWith('/starwars/'));code+=await fs.readFile(path.join(buildDir,url.pathname.slice('/starwars/'.length)),'utf8');}
  assert(code.includes('Natural speech timing required')&&code.includes('Static same-origin asset required'),'Built primary runtime is not mounted in the entry bundle');builtRuntime=true;
 }
 const runtime=await exerciseStaticRuntime(payload,privateAssetBase(index));const activeRuntime=payload.publication?await exerciseStaticRuntime(payload,privateAssetBase(index),{publication:true}):null;
 return {...payload.report,mode:buildDir?'actual-built-entry-and-payload':'actual-emitter-preview',builtRuntime,base:'/starwars/',runtime,activeRuntime,generatedOrSourceChanged:false,networkCalls:0};
}

if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url){
 const args=process.argv.slice(2),value=flag=>{const at=args.indexOf(flag);return at<0?null:args[at+1];};
 const report=await checkDialoguePayload({root:value('--root')||ROOT,buildDir:value('--build'),includePublication:!args.includes('--legacy-only')});
 if(args.includes('--expect-current-payload')){assert.equal(report.files,1128);assert.equal(report.bytes,30080026);assert.equal(report.originalMedia,1120);assert.equal(report.generatedMedia,3);}
 if(args.includes('--expect-active-publication')){assert(report.activePublication,'Selected publication missing');assert.equal(report.activePublication.revision,SELECTED_DIALOGUE_PUBLICATION.revision);assert.equal(report.activePublication.sha256,SELECTED_DIALOGUE_PUBLICATION.sha256);assert.equal(report.activePublication.readyDialogue,686);assert.equal(report.totalFiles,1817);assert.equal(report.totalBytes,78556209);}
 const out=value('--output');if(out){await fs.mkdir(path.dirname(out),{recursive:true});await fs.writeFile(out,JSON.stringify(report,null,2)+'\n');}
 console.log(JSON.stringify({...report,runtime:{...report.runtime,requests:report.runtime.requests.length},activeRuntime:report.activeRuntime?{...report.activeRuntime,requests:report.activeRuntime.requests.length}:null}));
}
