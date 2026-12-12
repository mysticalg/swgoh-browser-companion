export const CANTINA_AUDIO_STATE={eventId:3554964874,group:804877345,state:1517901844,musicEventId:935928438,musicContainerId:12003944};
/** Only accept the per-PC, same-origin cache derivative. Never load a remote soundtrack. */
export function nativeCantinaChannels(manifest,base){
 const origin=new URL(base);if(!['127.0.0.1','localhost','[::1]'].includes(origin.hostname)||manifest?.version!==1||manifest.localOnly!==true)return {};
 const state=manifest.stateEvent;if(state?.id!==CANTINA_AUDIO_STATE.eventId||state.group!==CANTINA_AUDIO_STATE.group||state.state!==CANTINA_AUDIO_STATE.state)return {};
 const result={};
 for(const kind of ['music','ambience']){const row=manifest.channels?.[kind];if(!row||row.eventId!==(kind==='music'?CANTINA_AUDIO_STATE.musicEventId:CANTINA_AUDIO_STATE.eventId)||typeof row.url!=='string'||!/^[-a-z0-9]+\.(ogg|wav|mp3)$/.test(row.url))continue;result[kind]=new URL(row.url,origin).href;}
 return result;
}
export async function loadNativeCantinaChannels({base,fetcher=fetch}){try{if(!['127.0.0.1','localhost','[::1]'].includes(new URL(base).hostname))return {};const response=await fetcher(base,{cache:'no-store'});if(!response.ok)return {};return nativeCantinaChannels(await response.json(),base);}catch{return {};}}
