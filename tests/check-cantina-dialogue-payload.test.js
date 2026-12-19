import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,webcrypto} from 'node:crypto';
import {admitPayload,privateAssetBase,PREFIX,MANIFESTS,checkDialoguePayload} from '../tools/check_cantina_dialogue_payload.mjs';
import {createPrimaryRuntime} from '../cantina-custom-interactions/primary-runtime.js';

function fixture(){
 const original=Buffer.from('reviewed-original'),generated=Buffer.from('reviewed-natural-line');
 const hash=b=>createHash('sha256').update(b).digest('hex'),a=hash(original),b=hash(generated);
 const meta={'database.json':{},'native-definitions.json':{},'audio/delivery-settings.json':{timeStretchAllowed:false,playbackRate:1,baseTempo:1},'audio/dialogue-audio-manifest.json':{entries:[{status:'ready',file:'generated/'+b+'.mp3',sha256:b},{status:'pending-review',file:'generated/unreviewed.mp3'}]},'audio/classic-manifest.json':{clips:[{status:'cached',mappingReviewed:true,definitions:['VADER'],file:a+'.mp3',sha256:a},{status:'cached',mappingReviewed:false,definitions:['VADER'],file:'unmapped.mp3'}]}};
 const rows=MANIFESTS.map(name=>({type:'asset',fileName:PREFIX+name,source:Buffer.from(JSON.stringify(meta[name]))}));
 rows.push({type:'asset',fileName:PREFIX+'audio/classic/'+a+'.mp3',source:original},{type:'asset',fileName:PREFIX+'audio/generated/'+b+'.mp3',source:generated});return rows;
}

test('only exact five manifests and hash-admitted media are accepted',()=>{
 const result=admitPayload(fixture());assert.equal(result.report.files,7);assert.equal(result.report.originalMedia,1);assert.equal(result.report.generatedMedia,1);assert.equal(result.report.jsonManifests.length,5);
});

test('references, auditions, unreviewed speech and additional JSON fail payload admission',()=>{
 for(const name of ['audio/references/voice.wav','audio/auditions/index.html','audio/generated/unreviewed.mp3','audio/withdrawn.mp3','private.json']){
  const rows=fixture();rows.push({type:'asset',fileName:PREFIX+name,source:Buffer.from('must-not-publish')});assert.throws(()=>admitPayload(rows),/Unexpected references/);
 }
});

test('changed, missing, duplicate media and unnatural tempo fail validation',()=>{
 const changed=fixture();changed.at(-1).source=Buffer.from('changed');assert.throws(()=>admitPayload(changed),/hash mismatch/);
 const absent=fixture();absent.pop();assert.throws(()=>admitPayload(absent),/Unexpected references/);
 const duplicate=fixture();duplicate.push(duplicate.at(-1));assert.throws(()=>admitPayload(duplicate),/Duplicate/);
 const tempo=fixture();const row=tempo.find(row=>row.fileName.endsWith('delivery-settings.json'));row.source=Buffer.from(JSON.stringify({timeStretchAllowed:false,playbackRate:.8,baseTempo:1}));assert.throws(()=>admitPayload(tempo));
});

test('packaged metadata resolves private subpath and rejects ambiguous/wrong bases',()=>{
 assert.equal(privateAssetBase('<head><meta name="swgoh-companion-base" content="/starwars/"></head>'),'https://offline.invalid/starwars/assets/cantina-custom-interactions/');
 for(const index of ['<head></head>','<meta name="swgoh-companion-base" content="/">','<meta name="swgoh-companion-base" content="https://external.invalid/">','<meta name="swgoh-companion-base" content="/starwars/"><meta name="swgoh-companion-base" content="/starwars/">'])assert.throws(()=>privateAssetBase(index));
});

test('actual primary runtime refuses external, sibling, query and credential paths before fetch',async()=>{
 for(const override of ['https://external.invalid/database.json','../database.json','database.json?token=never','https://user:pass@offline.invalid/starwars/assets/cantina-custom-interactions/database.json']){
  let calls=0;await assert.rejects(createPrimaryRuntime({assetBase:'https://offline.invalid/starwars/assets/cantina-custom-interactions/',resolveAsset:()=>override,fetcher:()=>{calls++;throw Error('must not fetch');}}),/Static same-origin asset required/);assert.equal(calls,0);
 }
});

test('real local emitter manifests/media and primary runtime paths wait for delayed crypto without network',async(t)=>{
 const digest=webcrypto.subtle.digest.bind(webcrypto.subtle);
 t.mock.method(webcrypto.subtle,'digest',async(...args)=>{await new Promise(resolve=>setTimeout(resolve,30));return digest(...args);});
 const report=await checkDialoguePayload();assert.equal(report.files,1128);assert.equal(report.bytes,30080026);assert.equal(report.originalMedia,1120);assert.equal(report.generatedMedia,3);assert.equal(report.runtime.manifestsFetched,5);assert.equal(report.runtime.mediaFetched,5);assert.equal(report.networkCalls,0);assert.equal(report.runtime.externalRequests,0);assert.equal(report.runtime.speakerAudibilityVerified,false);assert.equal(report.builtRuntime,false);
});
