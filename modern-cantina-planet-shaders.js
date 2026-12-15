// Exact selected resources.assets:837 _HOLOGRAM_ON VS2/PS6. Raw Gamma output.
// No scheduler, scene state, default lighting or account visibility policy.
export const PLANET837_PROGRAM_PINS=Object.freeze({
 vertex:'c3d6be866d5b076527bc45f6e17fed20aaa55e239ca8625862f3c9658514c57e',
 fragment:'c907b92c6a661ed4651ea9e243fe557190cae24b0396506b5d09fec5ad732f27'
});
export const planet837VertexShader=`
uniform vec4 cb0[19],cb1[7],cb2[46],cb3[4],cb4[21];
varying vec4 pUV01,pUV23,pScreen;
varying vec3 pUV4Rim,pLight;
void main(){
 vec4 world=position.y*cb3[1];
 world=cb3[0]*position.x+world;
 world=cb3[2]*position.z+world;
 world=world+cb3[3];
 vec4 clip=world.y*cb4[18];
 clip=cb4[17]*world.x+clip;
 clip=cb4[19]*world.z+clip;
 clip=cb4[20]*world.w+clip;
 gl_Position=vec4(clip.xy,clip.z*2.-clip.w,clip.w);
 pUV01.xy=uv*cb0[1].xy+cb0[1].zw;
 pUV01.zw=uv*cb0[0].xy+cb0[0].zw;
 pUV23.xy=uv*cb0[2].xy+cb0[2].zw;
 pUV23.zw=uv*cb0[3].xy+cb0[3].zw;
 pUV4Rim.xy=uv*cb0[4].xy+cb0[4].zw;
 vec3 worldPoint=position.y*cb3[1].xyz;
 worldPoint=cb3[0].xyz*position.x+worldPoint;
 worldPoint=cb3[2].xyz*position.z+worldPoint;
 worldPoint=cb3[3].xyz+worldPoint;
 vec3 view=cb1[4].xyz-worldPoint;
 view=inversesqrt(dot(view,view))*view;
 // Native linear object-normal transform, NOT inverse transpose.
 vec3 n=normal.y*cb3[1].xyz;
 n=cb3[0].xyz*normal.x+n;
 n=cb3[2].xyz*normal.z+n;
 n=inversesqrt(dot(n,n))*n;
 float edge=1.-abs(dot(view,n));
 float rim=exp2(log2(edge)*cb0[13].x);
 rim=rim*edge;
 pUV4Rim.z=rim*4.;
 float quadratic=n.x*n.x-n.y*n.y;
 vec4 products=n.yzzx*n.xyzz;
 vec3 shB=vec3(dot(cb2[42],products),dot(cb2[43],products),dot(cb2[44],products));
 vec3 sh=cb2[45].xyz*quadratic+shB;
 vec4 normal4=vec4(n,1.);
 vec3 shA=vec3(dot(cb2[39],normal4),dot(cb2[40],normal4),dot(cb2[41],normal4));
 float direct=max(dot(n,cb2[0].xyz),0.);
 sh=max(sh+shA,vec3(0.));
 // Original Float32 literal bits: 3ed55555,3f870a3d,bd6147ae.
 sh=exp2(log2(sh)*0.4166666567325592041015625);
 sh=sh*1.05499994754791259765625-0.054999999701976776123046875;
 sh=max(sh,vec3(0.));
 vec3 lit=cb4[0].xyz+cb4[0].xyz;
 lit=direct*cb0[6].xyz+lit;
 pLight=sh+lit;
 vec4 screenClip=clip;
 screenClip.y=screenClip.y*cb1[5].x;
 pScreen=vec4(screenClip.xy*.5+screenClip.ww*.5,clip.zw);
}`;
export const planet837FragmentShader=`
uniform vec4 cb0[19],cb1[7];
uniform sampler2D pBlend1,pBlend2,pSea,pHeight,pAtmo,pIllum,pScan;
varying vec4 pUV01,pUV23,pScreen;
varying vec3 pUV4Rim,pLight;
void main(){
 vec2 surfaceScroll=cb0[7].xy*cb1[0].x;
 vec2 heightBlendUV=surfaceScroll*cb0[0].xy;
 heightBlendUV=pUV01.zw*cb0[16].z+heightBlendUV;
 vec3 blend=texture2D(pHeight,heightBlendUV).rgb*cb0[5].x;
 vec2 surfaceUV=surfaceScroll*cb0[1].xy+pUV01.xy;
 vec3 second=texture2D(pBlend2,surfaceUV).rgb;
 vec3 first=texture2D(pBlend1,surfaceUV).rgb;
 vec3 surface=blend*(second-first)+first;
 vec2 seaUV=surfaceScroll*cb0[4].xy+pUV4Rim.xy;
 vec2 heightSeaUV=surfaceScroll*cb0[0].xy+pUV01.zw;
 float seaMask=clamp((texture2D(pHeight,heightSeaUV).r-cb0[16].x)*cb0[16].y,0.,1.);
 vec3 sea=texture2D(pSea,seaUV).rgb*cb0[14].rgb+cb0[14].aaa;
 vec3 base=seaMask*(sea-surface)+surface;
 float land=1.-seaMask;
 vec2 atmoUV=cb1[0].x*cb0[8].xy+pUV23.xy;
 vec3 cloud=texture2D(pAtmo,atmoUV).rgb*cb0[15].rgb;
 cloud=cloud+cloud;
 vec2 shadowUV=pUV23.xy+cb0[9].xy;
 shadowUV=cb1[0].x*cb0[8].xy+shadowUV;
 cloud=-texture2D(pAtmo,shadowUV).rgb*cb0[10].x+cloud;
 // Retain the two original divisions before addition.
 vec2 maskUV=(cb0[8].xy*cb1[0].x)/cb0[13].y;
 maskUV=maskUV+pUV23.xy/cb0[13].y;
 vec3 cloudMask=texture2D(pAtmo,maskUV).rgb;
 base=cloud*cloudMask+base;
 vec3 illuminationMask=-cloud*cloudMask+vec3(1.);
 vec3 light=min(pLight+vec3(0.4000000059604644775390625),vec3(1.));
 light=-light*cb0[11].a+vec3(1.);
 vec3 illumination=texture2D(pIllum,pUV23.zw).rgb*cb0[11].rgb;
 illumination=light*illumination;
 illumination=illuminationMask*illumination;
 illumination=land*illumination;
 vec3 rim=pUV4Rim.z*cb0[12].rgb;
 illumination=illumination*(1.-pUV4Rim.z)+rim;
 base=base*pLight+illumination;
 vec2 time=cb1[0].x*vec2(100.,3.);
 vec2 screen=pScreen.xy/pScreen.w;
 vec2 scanY=vec2(screen.y*0.20000000298023223876953125+time.x,screen.y*2.+time.y);
 vec3 slow=texture2D(pScan,vec2(screen.x,scanY.y)).rgb;
 vec3 fast=texture2D(pScan,vec2(screen.x,scanY.x)).rgb;
 float stripeCoord=screen.y*cb1[6].y;
 stripeCoord=stripeCoord*.25;
 vec3 effect=fast*.25;
 effect=base*cb0[17].rgb+effect;
 effect=slow+effect;
 effect=effect*1.5-base;
 vec3 color=cb0[18].x*effect+base;
 float signedFraction=stripeCoord>=-stripeCoord?fract(abs(stripeCoord)):-fract(abs(stripeCoord));
 float stripe=floor(signedFraction+signedFraction);
 float alpha=(1.-cb0[18].x)+stripe;
 gl_FragColor=vec4(color,alpha);
}`;

const finite=n=>typeof n==='number'&&Number.isFinite(n)&&Number.isFinite(Math.fround(n));
const array=(value,count,name)=>{if(!Array.isArray(value)||value.length!==count)throw TypeError('Complete finite planet frame '+name+' required');const copy=[];for(let i=0;i<count;i++){const n=value[i];if(!finite(n))throw TypeError('Complete finite planet frame '+name+' required');copy.push(n);}return copy;};
const materialRows=[['_Heightfield_ST',0],['_BlendTex1_ST',1],['_AtmoTex_ST',2],['_IllumTex_ST',3],['_SeaTex_ST',4],['_BlendAmount',5,0],['_SurfaceScroll',7],['_AtmoScroll',8],['_AtmoOffset',9],['_AtmoShadow',10,0],['_IllumTint',11],['_RimColor',12],['_RimPower',13,0],['_AtmoMaskScale',13,1],['_SeaColor',14],['_AtmoColor',15],['_SeaLevel',16,0],['_CoastHard',16,1],['_BlendOffset',16,2],['_HoloColor',17],['_EffectBlend',18,0]];
const lightingRows=[['_WorldSpaceLightPos0',0],['unity_SHAr',39],['unity_SHAg',40],['unity_SHAb',41],['unity_SHBr',42],['unity_SHBg',43],['unity_SHBb',44],['unity_SHC',45]];
/** Explicit caller buffers only. Validation precedes all destination writes.
 * Returned rows are independent staging storage for an atomic uniform commit. */
export function packPlanet837Uniforms(materialValues,frame){
 const policy=frame?.policy,provenance=frame?.provenance,coordinates=frame?.coordinates;
 if(!['APP-explicit-review','parent-supplied-native-frame'].includes(policy)||typeof provenance!=='string'||!provenance.trim()||coordinates!=='Unity-local-LH/column-major/D3D-clip01')throw TypeError('Explicit planet frame policy/provenance/coordinates required');
 const supplied=frame.named;if(!supplied||typeof supplied!=='object')throw TypeError('Complete planet named buffers required');const named={},values={};
 const required=[['unity_ObjectToWorld',16],['unity_MatrixVP',16],['_WorldSpaceCameraPos',4],['_Time',4],['_ProjectionParams',4],['_ScreenParams',4],['_LightColor0',4],['glstate_lightmodel_ambient',4],...lightingRows.map(([n])=>[n,4])];
 for(const[n,count]of required)named[n]=array(supplied[n],count,n);
 const screen=named._ScreenParams,projection=named._ProjectionParams;
 if(screen[0]<=0||screen[1]<=0||![1,-1].includes(projection[0])||projection[1]<=0||projection[2]<=projection[1]||projection[3]<=0)throw TypeError('Actual planet viewport and explicit projection convention required');
 for(const[n,,lane]of materialRows){const value=materialValues[n];if(lane===undefined)values[n]=array(value,4,n);else{if(!finite(value))throw TypeError('Finite pinned planet material '+n+' required');values[n]=value;}}
 const packed={cb0:new Float32Array(19*4),cb1:new Float32Array(7*4),cb2:new Float32Array(46*4),cb3:new Float32Array(4*4),cb4:new Float32Array(21*4)};
 Object.defineProperty(packed,'frame',{value:Object.freeze({policy,provenance}),enumerable:false});
 for(const[n,row,lane]of materialRows)if(lane===undefined)packed.cb0.set(values[n],row*4);else packed.cb0[row*4+lane]=values[n];
 packed.cb0.set(named._LightColor0,24);
 packed.cb1.set(named._Time,0);packed.cb1.set(named._WorldSpaceCameraPos,16);packed.cb1.set(named._ProjectionParams,20);packed.cb1.set(named._ScreenParams,24);
 for(const[n,row]of lightingRows)packed.cb2.set(named[n],row*4);
 packed.cb3.set(named.unity_ObjectToWorld);packed.cb4.set(named.glstate_lightmodel_ambient,0);packed.cb4.set(named.unity_MatrixVP,68);
 return packed;
}
