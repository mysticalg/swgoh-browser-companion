// Adapter for the immutable b904 room API. No Three instance, renderer or game API.
export const RUNTIME_COMMIT='b9040af366bb75357cfdc731f08c863859b8fe28';
export const CATALOGUE_PATH='assets/cantina-modern-engine-globals/catalogue.json';
export const CATALOGUE_SHA256='4a7cbaf82e274fb83d6a6f83d9fce0aaadf0ef0d23f7c4db9b95c8502c1858d6';
const PLAYER_SHA='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324';
const f32=Math.fround;

export async function loadEngineInputCatalogue({resolveAsset,fetcher=globalThis.fetch,signal}={}){
 if(typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject resolveAsset and fetch-compatible fetcher');
 signal?.throwIfAborted();
 const response=await fetcher(resolveAsset(CATALOGUE_PATH),{signal,credentials:'same-origin'});
 if(!response.ok)throw new Error('Engine catalogue HTTP '+response.status);
 const bytes=await response.arrayBuffer();signal?.throwIfAborted();
 const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
 signal?.throwIfAborted();
 if(hash!==CATALOGUE_SHA256)throw new Error('Engine catalogue hash mismatch; re-audit required');
 return JSON.parse(new TextDecoder().decode(bytes));
}

export function validateFog(fog){
 if(!fog||typeof fog.enabled!=='boolean'||![1,2,3].includes(fog.mode)||
    !Array.isArray(fog.color)||fog.color.length!==3||
    ![fog.start,fog.end,fog.density,...fog.color].every(x=>Number.isFinite(x)&&Number.isFinite(f32(x)))||
    fog.end<=fog.start||fog.density<0||fog.color.some(x=>x<0))throw new TypeError('Fog must be a finite Gamma-domain native record with end > start');
 return {enabled:fog.enabled,mode:fog.mode,start:fog.start,end:fog.end,density:fog.density,color:[...fog.color]};
}

/** catalogue must come from loadEngineInputCatalogue, or equivalently hash-verified bytes. */
export function createModernEngineInputs(catalogue,{runtimeCommit,fogProfile=null,confirmedFog=null}={}){
 if(runtimeCommit!==RUNTIME_COMMIT||catalogue?.schema!==1||catalogue.baseRuntimeCommit!==RUNTIME_COMMIT||
    catalogue.unityPlayer?.sha256!==PLAYER_SHA||catalogue.projectColorSpace?.value!==0||
    catalogue.lightmap?.id!=='sharedassets2.assets:222'||catalogue.lightmap.metadata.m_LightmapFormat!==2||
    JSON.stringify(catalogue.bakedLightmapHDR?.value)!=='[5,1,0,1]')throw new Error('Unsupported runtime/source/color/encoding guard; re-audit required');
 if(fogProfile!==null&&confirmedFog!==null)throw new TypeError('Select one explicit fog source');
 if(fogProfile!==null&&!['scene-authored','environment-authored'].includes(fogProfile))throw new TypeError('Unknown authored fog profile');
 const fog=confirmedFog!==null?validateFog(confirmedFog):fogProfile!==null?validateFog(catalogue.fogProfiles[fogProfile]):null;
 if(fog?.enabled&&fog.mode===1&&f32(f32(fog.end)-f32(fog.start))<=9.999999747378752e-5)throw new TypeError('b904 Linear fog range is degenerate at native float32 precision');
 return {
  nativeGlobals:{lightmapDecodeMultiplier:5,fog},
  evidence:{lightmap:'original baked cache builder/decoder/upload; authored Gamma project',
   fog:confirmedFog!==null?'parent-confirmed input; helper does not independently verify current game state':fogProfile!==null?fogProfile+'; authored data, active selection unproven':'not selected; b904 fog remains disabled',
   nativeHDRVector:[5,1,0,1],runtimeCommit:RUNTIME_COMMIT},
  renderingContract:{arithmeticDomain:'authored Gamma project; raw source texture samples and fog RGB',
   sourceTexturePolicy:'keep b904 NoColorSpace sampling; no implicit sRGB-to-linear conversion',
   outputBoundary:'active native render-target/HDR/output transfer not proved; parent owns final compositing',
   isolatedNumericComparison:'LinearSRGBColorSpace float target disables extra output transfer; this is a numeric test, not swapchain proof'},
  limitations:[...catalogue.unknowns]
 };
}

/** Exact native float32 packing for enabled nondegenerate ranges supported by b904. */
export function packFog(fog){
 const f=validateFog(fog),density=f32(f.density),range=f32(f32(f.end)-f32(f.start));
 if(!f.enabled)return [0,0,0,0];
 const reciprocal=Math.abs(range)>9.999999747378752e-5?f32(1/range):0;
 return [f32(density*1.2011224031448364),f32(density*1.4426950216293335),
         f.mode===1?-reciprocal:0,f.mode===1?f32(f32(f.end)*reciprocal):0];
}

/** fogCoordinate is the native vertex-computed/interpolated fog coordinate. */
export function fogFactor(fog,fogCoordinate){
 if(!Number.isFinite(fogCoordinate)||fogCoordinate<0)throw new TypeError('Nonnegative native fog coordinate required');
 const f=validateFog(fog),p=packFog(f);
 if(!f.enabled)return 1;
 return Math.min(1,Math.max(0,f.mode===1?f32(f32(fogCoordinate*p[2])+p[3]):
  f.mode===2?2**(-p[1]*fogCoordinate):2**(-((p[0]*fogCoordinate)**2))));
}
