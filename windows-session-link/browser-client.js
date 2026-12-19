import {companionEndpoint} from '../companion-endpoint.js';
/** Optional owner hook for an existing Reconnect UI. Downloads public config
 * and the one-shot launcher only; browser never receives a session/export. */
export function createWindowsRenewalClient({location=globalThis.location,document=globalThis.document,fetcher=globalThis.fetch,getNonce}={}){
 const endpoint=companionEndpoint({location,document});
 return {async launcher(allyCode){
  if(!endpoint.privateServer||!/^\d{9}$/.test(allyCode||''))throw Error('Choose a saved private-companion account.');
  const nonce=getNonce?.();if(typeof nonce!=='string'||nonce.length<16||nonce.length>256)throw Error('The ordinary companion request nonce is unavailable.');
  const response=await fetcher(endpoint.apiBase+'/api/session-renewal/launcher',{method:'POST',mode:'same-origin',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify({schema:1,allyCode})});
  if(!response?.ok||!response.headers.get('content-type')?.startsWith('application/zip'))throw Error('The Windows account-link launcher is unavailable.');
  const bytes=await response.arrayBuffer();if(!bytes.byteLength||bytes.byteLength>524288)throw Error('The Windows account-link launcher exceeded its bound.');
  return {filename:'SWGoH-account-link.zip',blob:new Blob([bytes],{type:'application/zip'}),targetAllyCode:allyCode};
 }};
}
