export const CANTINA_AUDIO_STATE={eventId:3554964874,group:804877345,state:1517901844,musicEventId:935928438,musicContainerId:12003944};
function approvedBase(base,{privateOrigin=null,privateBase=null}={}){
 const url=new URL(base);
 if(['127.0.0.1','localhost','[::1]'].includes(url.hostname))return true;
 return typeof privateOrigin==='string'&&privateOrigin.startsWith('https://')&&new URL(privateOrigin).origin===privateOrigin&&url.origin===privateOrigin&&typeof privateBase==='string'&&/^\/[a-z0-9-]+$/.test(privateBase)&&url.pathname===`${privateBase}/local-native-audio/manifest.json`;
}
/** Native cache derivatives are restricted to loopback or the opted-in private app. */
export function nativeCantinaChannels(manifest,base,context={}){
 const origin=new URL(base);if(!approvedBase(base,context)||manifest?.version!==1||manifest.localOnly!==true)return {};
 const state=manifest.stateEvent;if(state?.id!==CANTINA_AUDIO_STATE.eventId||state.group!==CANTINA_AUDIO_STATE.group||state.state!==CANTINA_AUDIO_STATE.state)return {};
 const result={};
 for(const kind of ['music','ambience']){const row=manifest.channels?.[kind];if(!row||row.eventId!==(kind==='music'?CANTINA_AUDIO_STATE.musicEventId:CANTINA_AUDIO_STATE.eventId)||typeof row.url!=='string'||!/^[-a-z0-9]+\.(ogg|wav|mp3)$/.test(row.url))continue;result[kind]=new URL(row.url,origin).href;}
 return result;
}
export async function loadNativeCantinaChannels({base,fetcher=fetch,...context}){try{if(!approvedBase(base,context))return {};const response=await fetcher(base,{cache:'no-store'});if(!response.ok)return {};return nativeCantinaChannels(await response.json(),base,context);}catch{return {};}}
