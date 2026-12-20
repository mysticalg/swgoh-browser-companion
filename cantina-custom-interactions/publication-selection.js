// Explicit source-reviewed immutable publication. No filesystem/JSON imports:
// the SAME pins and policy are consumed by the browser and Node asset emitter.
export const DIALOGUE_METADATA_KEYS=Object.freeze(['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json']);
export const SELECTED_DIALOGUE_PUBLICATION=Object.freeze({revision:'efa559ecd5c7b4cd1edae0291879b35426cdc111c1f97fadd8ca7b6dab4fbdd0',path:'metadata/efa559ecd5c7b4cd1edae0291879b35426cdc111c1f97fadd8ca7b6dab4fbdd0/publication.json',sha256:'d86713e558f9b16f670ed8ebd9c8f7f1fd343fbfc826fa7d74a3cb6322b7328c',bytes:446191});
const HASH=/^[a-f0-9]{64}$/;
export function assertPublicationSelection(s){if(!s||!HASH.test(s.revision||'')||s.path!==`metadata/${s.revision}/publication.json`||!HASH.test(s.sha256||'')||!Number.isSafeInteger(s.bytes)||s.bytes<1||s.bytes>4*1024**2)throw Error('Invalid static dialogue publication selection');return s;}
export function publicationOptions(p,s=SELECTED_DIALOGUE_PUBLICATION){
 assertPublicationSelection(s);const keys=DIALOGUE_METADATA_KEYS;
 if(p?.schema!=='cantina-immutable-publication/v1'||p.revision!==s.revision||!p.metadataPaths||Object.keys(p.metadataPaths).length!==5||!Array.isArray(p.metadata)||p.metadata.length!==5)throw Error('Publication metadata shape mismatch');
 const paths=keys.map(k=>{const expected=`metadata/${s.revision}/${k.split('/').at(-1)}`;if(p.metadataPaths[k]!==expected)throw Error('Publication metadata path outside selected immutable prefix');return expected;});
 const receiptPaths=new Set();for(const r of p.metadata){if(!paths.includes(r.path)||receiptPaths.has(r.path)||!HASH.test(r.sha256||'')||!Number.isSafeInteger(r.bytes)||r.bytes<1||r.bytes>4*1024**2)throw Error('Publication metadata receipt mismatch');receiptPaths.add(r.path);}
 const ids=p.approvedDialogueIds;if(!Array.isArray(ids)||ids.length>1024||new Set(ids).size!==ids.length||ids.some(id=>!HASH.test(id||'')))throw Error('Publication approved IDs invalid');
 if(!Number.isInteger(p.preloadDialogueLimit)||p.preloadDialogueLimit<0||p.preloadDialogueLimit>64||p.preloadDialogueLimit>ids.length)throw Error('Publication preload bound invalid');
 if(!Array.isArray(p.media)||p.media.length>4096)throw Error('Publication media receipt bound invalid');const media=new Set();for(const r of p.media){if(!/^audio\/(classic|generated)\/[a-f0-9]{64}\.mp3$/.test(r.path||'')||media.has(r.path)||!HASH.test(r.sha256||'')||!Number.isSafeInteger(r.bytes)||r.bytes<1||r.bytes>4*1024**2)throw Error('Publication media receipt invalid');media.add(r.path);}
 return Object.freeze({metadataPaths:Object.freeze({...p.metadataPaths}),approvedDialogueIds:Object.freeze(ids.slice()),preloadDialogueLimit:p.preloadDialogueLimit});
}
/** Versioned JSON must justify the EXACT ready IDs and admitted media set. */
export function validatePublicationMetadata(p,metadata,s=SELECTED_DIALOGUE_PUBLICATION){
 const options=publicationOptions(p,s),delivery=metadata['audio/delivery-settings.json'];if(delivery?.timeStretchAllowed!==false||delivery.playbackRate!==1||delivery.baseTempo!==1)throw Error('Natural publication speech timing required');
 const entries=metadata['audio/dialogue-audio-manifest.json']?.entries,clips=metadata['audio/classic-manifest.json']?.clips;if(!Array.isArray(entries)||!Array.isArray(clips))throw Error('Publication audio manifests invalid');const ready=entries.filter(r=>r.status==='ready');
 if(ready.length!==options.approvedDialogueIds.length||new Set(ready.map(r=>r.id)).size!==ready.length||ready.some(r=>!options.approvedDialogueIds.includes(r.id)))throw Error('Publication contains unapproved ready dialogue IDs');
 const expected=new Map();const add=(path,sha)=>{if(!HASH.test(sha||'')||(expected.has(path)&&expected.get(path)!==sha))throw Error('Publication media identity conflict');expected.set(path,sha);};
 for(const r of ready){if(!Number.isFinite(r.duration)||r.duration<=0||r.duration>30)throw Error('Publication ready duration invalid');if(!HASH.test(r.id||'')||!['classic/'+r.id+'.mp3','generated/'+r.id+'.mp3'].includes(r.file))throw Error('Publication ready media identity invalid');if(r.kind==='original-generated-dialogue'&&(r.userApproved!==true||r.identity?.engine?.postprocess?.tempo!==1||r.identity?.engine?.postprocess?.timeStretch!==false||r.duration!==r.unprocessedDuration))throw Error('Unapproved or stretched generated publication speech');add('audio/'+r.file,r.sha256);}
 for(const r of clips){if(r.status!=='cached'||r.mappingReviewed!==true||!r.definitions?.length)continue;if(!/^[a-f0-9]{64}\.mp3$/.test(r.file||''))throw Error('Publication original media path invalid');add('audio/classic/'+r.file,r.sha256);}
 if(expected.size!==p.media.length||p.media.some(r=>expected.get(r.path)!==r.sha256))throw Error('Publication media set differs from approved manifests');return options;
}
