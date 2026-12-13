import {cantinaModelForAccount} from './roster-models.js';
/** Missing status metadata can retain a known selected portrait; it proves no ownership. */
export function selectedCantinaPortrait({reported,cached,definitions={}}){
 if(reported!==undefined&&reported!==null&&reported!=='')return {portraitId:String(reported)==='0'?'':String(reported),portraitSource:'confirmed-status'};
 const id=String(cached||'').startsWith('playerportrait:')?String(cached).slice('playerportrait:'.length):'';
 return id&&definitions[id]?{portraitId:id,portraitSource:'last-confirmed-local'}:{portraitId:'',portraitSource:'unavailable'};
}
/** Selected vanity appearance wins; no unknown portrait becomes a random unit. */
export function accountActorIdentity(account,catalogue){
 const modelKey=cantinaModelForAccount(account,catalogue),portrait=Boolean(account.portraitId&&String(account.portraitId)!=='0'||account.portraitTexture),source=portrait?'selected-account-portrait':'confirmed-owned-roster-fallback';
 const matches=modelKey?Object.entries(catalogue.units||{}).filter(([,key])=>key===modelKey).map(([id])=>id):[];
 const definition=!portrait&&catalogue.units?.[account.fallbackDefinition]===modelKey?account.fallbackDefinition:matches.length===1?matches[0]:'';
 return {modelKey,definition,source,role:'account',id:'account-avatar',selectionReason:source+(account.portraitSource==='last-confirmed-local'?' · last confirmed local portrait':''),modelMissing:!modelKey,reason:!modelKey?'Exact selected portrait model is not available':source==='confirmed-owned-roster-fallback'?'No selected portrait was supplied; showing the identified owned roster character':'Exact selected portrait identity'};
}
