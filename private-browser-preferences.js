import {companionEndpoint} from './companion-endpoint.js';
const exact=new Set(['swgoh-progress-history-v1','swgoh-confirmed-telemetry-v1','swgoh-privacy-mode','swgoh-private-account-aliases','swgohAccountPortraits','swgohOperationLogAccounts','swgohOperationLogCategories','swgohOperationLogShowInfo','swgohOperationDockHeight','swgoh-sound-enabled','swgoh-sfx-volume','swgoh-scene-view-v1','swgoh-cantina-variant-v1']);
export const browserPreferenceKey=key=>typeof key==='string'&&(exact.has(key)||key.startsWith('swgoh-ui-setting-v1:')||/^swgoh-cantina-(music|ambience)-(volume|loop)$/.test(key));
export function collectBrowserPreferences(storage){
 const values={};for(let index=0;index<storage.length;index++){const key=storage.key(index);if(browserPreferenceKey(key)){const value=storage.getItem(key);if(typeof value==='string'&&value.length<=8_000_000)values[key]=value;}}
 return {schema:1,values};
}
export async function restorePrivateBrowserPreferences({location=globalThis.location,document=globalThis.document,storage=globalThis.localStorage,fetcher=globalThis.fetch}={}){
 const endpoint=companionEndpoint({location,document}),marker='swgoh-private-preferences-imported-v1';
 if(!endpoint.privateServer)return {imported:0};
 try{
  if(storage.getItem(marker)==='true')return {imported:0};
  const response=await fetcher(endpoint.apiBase+'/api/browser-settings',{cache:'no-store'});if(!response.ok)return {imported:0};
  const saved=await response.json();if(saved.schema!==1||!saved.values||Array.isArray(saved.values)||typeof saved.values!=='object')return {imported:0};
  let imported=0;for(const [key,value] of Object.entries(saved.values)){if(browserPreferenceKey(key)&&typeof value==='string'&&value.length<=8_000_000&&storage.getItem(key)===null){storage.setItem(key,value);imported++;}}
  // A staged server can be visited before its initial history import. An
  // empty response must not permanently suppress that later real transfer.
  if(Object.keys(saved.values).some(browserPreferenceKey))storage.setItem(marker,'true');return {imported};
 }catch{return {imported:0};}
}
