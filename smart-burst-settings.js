// Payload settings are independent of browser-only icon and rendering modules.
export function supportsNativeSimBursts(data){return Number.isInteger(data?.profile?.smartNativeBurstVersion)&&data.profile.smartNativeBurstVersion>=1;}
export function nativeSimBurstSettings(data,value){
 if(data?.busy||!supportsNativeSimBursts(data))return {};
 const selected=typeof value==='number'||typeof value==='string'?Number(value):NaN;
 return {nativeSimBurstLimit:Number.isInteger(selected)&&selected>=1&&selected<=3?selected:1};
}
