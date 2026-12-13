/** Exact one-prefab capability; no account access, renderer, timer or shader fallback. */
const ADDON='assets/ship-hangar-tie-silencer/',ID='TIESILENCER',PREFAB='unit.tie_silencer_pre',DEFS='74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8',BUNDLE='5347505661d1b4d5f039d0526667b1a112dc16beb04b920e182071e8297aaa98',SHADER='05931039c79d81e64be518de90327fa2d86d49951986fc1a8bd4b6b235ff4448';
const validated=new WeakSet(),abort=s=>{if(s?.aborted)throw s.reason??new DOMException('Cancelled','AbortError');};
export async function sha256(bytes){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(b=>b.toString(16).padStart(2,'0')).join('');}
function freeze(v){if(v&&typeof v==='object'&&!Object.isFrozen(v)){Object.values(v).forEach(freeze);Object.freeze(v);}return v;}
function guard(c){if(!validated.has(c)||c.schema!=='exact-tie-silencer-capability/1'||c.definition.id!==ID||c.definition.type!==2||c.definition.unitPrefab!==PREFAB||c.definitionSourceSha256!==DEFS||c.model.prefab!==PREFAB||c.model.bundle!=='tie_silencer_pre'||c.model.bundleSha256!==BUNDLE||c.model.originalSourceUnitScale!==1||c.model.normalization!==null||c.ready!==true)throw Error('Exact validated native TIE Silencer capability required');}
function relative(p){if(typeof p!=='string'||!p||p.startsWith('/')||p.includes('..')||!/^[a-zA-Z0-9_./-]+$/.test(p))throw Error('Unpinned source asset path');return p;}
export async function loadTieSilencerCapability({resolveAsset,expectedSha256,fetcher=globalThis.fetch,signal}){
 if(typeof resolveAsset!=='function'||!/^[a-f0-9]{64}$/.test(expectedSha256??''))throw TypeError('Pinned descriptor SHA and project-relative asset resolver required');abort(signal);const response=await fetcher(resolveAsset(ADDON+'capability.json'),{method:'GET',credentials:'omit',signal});if(!response.ok)throw Error('Native capability fetch '+response.status);const raw=await response.arrayBuffer();abort(signal);if(await sha256(raw)!==expectedSha256)throw Error('Native capability hash mismatch');const c=JSON.parse(new TextDecoder().decode(raw));validated.add(c);try{guard(c);if(!c.ownedAssets.some(a=>a.file===c.model.file&&a.sha256===c.model.sha256))throw Error('Native model content pin absent');for(const a of [...c.ownedAssets,...c.sharedBaseTextures]){relative(a.file);if(!/^[a-f0-9]{64}$/.test(a.sha256))throw Error('Native asset hash absent');}if(c.dependencies['ship-hangar/materials.mjs'].commit!=='f96d4f14cb53b23a1bc1d1a92783e0266d3db3ae')throw Error('Pinned native shader dependency absent');return freeze(c);}catch(e){validated.delete(c);throw e;}
}
export function getTieSilencerRecord({capability,definitions}){
 guard(capability);const d=definitions?.byId?.[ID];if(definitions?.verified!==true||definitions.sourceSha256!==DEFS||d?.id!==ID||d.type!==2||d.unitPrefab!==PREFAB)throw Error('Exact authoritative native UnitDef TIESILENCER/type2/unit.tie_silencer_pre join required');return capability.model;
}
export function addTieSilencerToCatalogue({catalogue,capability,definitions}){
 const model=getTieSilencerRecord({capability,definitions});if(!catalogue?.models)throw TypeError('Original catalogue required');const previous=catalogue.models[PREFAB];if(previous){if(['prefab','bundle','bundleSha256','sha256','file'].some(k=>previous[k]!==model[k]))throw Error('Existing native prefab/content substitution');return catalogue;}return {...catalogue,models:{...catalogue.models,[PREFAB]:model}};
}
/** Base requests are delegated unchanged; only this descriptor's owned files reroute. */
export function createTieSilencerResolver({capability,baseResolver,addonResolver}){
 guard(capability);if(typeof baseResolver!=='function'||typeof addonResolver!=='function')throw TypeError('Existing base and project add-on resolvers required');const owned=new Set(capability.ownedAssets.map(a=>a.file)),shared=new Set(capability.sharedBaseTextures.map(a=>a.file));if([...owned].some(p=>shared.has(p)))throw Error('Ambiguous source route');return file=>{relative(file);return owned.has(file)?addonResolver(ADDON+file):baseResolver(file);};
}
/** Cache/THREE/material/texture leases and display lighting are injected by parent. */
export async function acquireTieSilencer({capability,definitions,cache,signal,detail='overview'}){
 const record=getTieSilencerRecord({capability,definitions});if(!cache?.acquire)throw TypeError('Injected original compatible hangar cache required');abort(signal);let lease,released=false,onAbort;
 try{lease=await cache.acquire(record,{signal,detail});abort(signal);let hull=0;lease.object.traverse(o=>{if(!o.isMesh||o.name!=='tie_silencer_mesh')return;const m=o.material;if(!m?.isShaderMaterial||m.userData?.nativeShader!=='Custom/MatCap/Master Lit Ship'||m.userData.shaderSha256!==SHADER||m.toneMapped!==false)throw Error('Exact original native hull shader required; transport PBR/other-hull fallback rejected');if(!o.geometry.getAttribute('position')||!o.geometry.getAttribute('normal')||!o.geometry.getAttribute('uv'))throw Error('Original hull vertex inputs missing');hull++;});if(hull!==1)throw Error('Original complete hull unavailable');
  function release(){if(released)return;released=true;signal?.removeEventListener('abort',onAbort);lease.object.removeFromParent();lease.release();}
  onAbort=release;signal?.addEventListener('abort',onAbort,{once:true});abort(signal);return {object:lease.object,record,omitted:lease.omitted,staticReferencePose:true,release,get disposed(){return released;}};
 }catch(e){if(onAbort)signal?.removeEventListener('abort',onAbort);if(!released)lease?.release();throw e;}
}
