// Pure output-boundary advice. Never mutates a renderer, material or global color policy.
export const OUTPUT_EVIDENCE_PATH='assets/cantina-modern-home-state/output-boundary.json';
export const OUTPUT_EVIDENCE_SHA256='b6d64b7103769ee133d97c96ad3de25eeea6fec37b5dcee2102d777e05a80e50';
export const UNITY_PLAYER_SHA256='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324';

/** No claim about active native state is implied by the default review policy. */
export function resolveModernOutputPolicy({mode='preserve-parent-review',originalPass}={}){
 if(mode==='preserve-parent-review')return Object.freeze({mode,rendererChange:null,materialChange:null,nativePresentedParity:false,
  reason:'Active native target/view, sRGB-write and final blit/output descriptor are unproved; retain the parent labelled review pipeline.'});
 if(mode!=='confirmed-gamma-unorm-pass')throw new RangeError('Unknown output policy');
 const p=originalPass;
 if(!p||p.unityPlayerSha256!==UNITY_PLAYER_SHA256||p.activeColorSpace!==0||p.sourceProgramDomain!=='Gamma'
  ||p.targetGraphicsFormat!==8||p.targetHDR!==false||p.sRGBWrite!==false||p.laterTransfer!=='none'
  ||typeof p.evidenceReference!=='string'||!p.evidenceReference.trim())throw new Error('Original active pass evidence required: matching binary, Gamma source program, UNorm=8, HDR=false, sRGBWrite=false and no later transfer');
 return Object.freeze({mode,sourceToTarget:'identity',materialColorspaceFragment:'bypass-only-for-confirmed-source-domain-pass',
  rendererChange:null,nativePresentedParity:false,evidenceAuthority:'explicit parent-provided original pass evidence; not observed by this package',
  evidenceReference:p.evidenceReference,reason:'The confirmed source-domain result already represents display-domain values. An additional linear-to-sRGB encoding changes them. Parent owns pass isolation and final presentation.'});
}

/** Diagnostic transfer in Three's colorspace_fragment, RGB only, before RGBA8 quantization. */
export function linearToSrgbForComparison(value){
 if(!Number.isFinite(value)||value<0)throw new TypeError('Nonnegative finite RGB required');
 return value<=0.0031308?12.92*value:1.055*Math.pow(value,1/2.4)-0.055;
}
export function expectedPresentedRGBA8(rgba,{transfer}={}){
 if(!Array.isArray(rgba)||rgba.length!==4||rgba.some(x=>!Number.isFinite(x)))throw new TypeError('Four finite source channels required');
 if(!['identity','linear-to-srgb'].includes(transfer))throw new RangeError('Explicit diagnostic transfer required');
 return rgba.map((v,i)=>Math.round(255*Math.max(0,Math.min(1,i<3&&transfer==='linear-to-srgb'?linearToSrgbForComparison(Math.max(0,v)):v))));
}
