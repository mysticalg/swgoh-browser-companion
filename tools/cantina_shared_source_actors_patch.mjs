import {createHash} from 'node:crypto';
export const PARENT_POPULATION_SHA256='9db10ea70581b7589aae2522673d603b18dfa7625bb2fccf4ef64fa74323ac8b';
const digest=b=>createHash('sha256').update(b).digest('hex');
const replace=(s,a,b,count=1)=>{if(s.split(a).length!==count+1)throw Error('Parent population hook moved or is ambiguous: '+a);return s.split(a).join(b);};
/** Reviewable in-memory overlay. The primary applies the equivalent tiny
 * changes to its evolving file; this tool never rewrites production source. */
export function patchSharedSourcePopulation(bytes){
  if(digest(bytes)!==PARENT_POPULATION_SHA256)throw Error('Parent population snapshot changed; re-review integration hook');
  let s=bytes.toString();
  s=replace(s,"modelKey:'mandalorian'","modelKey:special.modelKey||'mandalorian'",3);
  s=replace(s,"motionSource:'original-run-mandalorian'","motionSource:special.motionSource||'original-run-mandalorian'");
  s=replace(s,"sourceCapability:'original-run-mandalorian'","sourceCapability:special.sourceCapability||'original-run-mandalorian'");
  return s;
}
