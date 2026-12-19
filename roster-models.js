// Native UnitDef mappings; never use a substring match for character variants.
export function rosterModelForUnit(unit,catalogue){
 if(unit?.type===2)return '';
 const base=String(unit?.definition||'').split(':')[0];
 if(base)return catalogue.units?.[base]||'';
 return catalogue.portraits?.[unit?.portrait]||'';
}
export function cantinaModelForAccount(account,catalogue){
 const exact=catalogue.playerPortraits?.[account?.portraitId];if(exact)return exact;
 // Native portrait ID/texture spellings differ from the roster's UnitDef.
 // This explicit Consular identity is not a species/substring fallback.
 if(account?.portraitId==='PLAYERPORTRAIT_JEDICONSULAR'&&account.portraitTexture==='tex.vanity_jediconsular')return catalogue.units?.JEDIKNIGHTCONSULAR||'';
 const texture=String(account?.portraitTexture||'');
 if(texture){
  const direct=catalogue.portraits?.[texture]||catalogue.portraitAliases?.[texture];
  if(direct)return direct;
 }
 // A selected vanity portrait must not silently become the account's
 // strongest unrelated character when it has no matching native model.
 if(account?.portraitId&&String(account.portraitId)!=='0')return '';
 return catalogue.portraits?.[account?.fallbackPortrait]||catalogue.units?.[account?.fallbackDefinition]||'';
}

// The local exporter publishes immutable, fingerprinted files. Reject paths
// or external URLs supplied in a malformed manifest.
export function publishedModelUrls(manifest,baseUrl){
 const result=new Map();if(manifest?.version!==1)return result;
 for(const [key,row] of Object.entries(manifest.models||{})){
  if(!/^[a-z0-9_-]+$/.test(key)||!/^[a-f0-9]{64}$/.test(row?.sha256||''))continue;
  if(row.file!==`${key}-${row.sha256.slice(0,16)}.glb`)continue;
  result.set(key,new URL(row.file,baseUrl).href);
 }
 return result;
}

export function publishedAnimationUrls(manifest,baseUrl){
 const result=new Map();if(manifest?.version!==1)return result;
 for(const [key,row] of Object.entries(manifest.models||{})){
  const animation=row?.animation;
  if(!/^[a-z0-9_-]+$/.test(key)||!/^[a-f0-9]{64}$/.test(animation?.sha256||''))continue;
  if(animation.file!==`${key}-idle-${animation.sha256.slice(0,16)}.json`)continue;
  result.set(key,new URL(animation.file,baseUrl).href);
 }
 return result;
}
