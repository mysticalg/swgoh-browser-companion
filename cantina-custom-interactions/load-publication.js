import {SELECTED_DIALOGUE_PUBLICATION,publicationOptions,validatePublicationMetadata,DIALOGUE_METADATA_KEYS} from './publication-selection.js';
/** Six static hash-checked JSON reads only. No polling, context, playback,
 * runtime registration or fallback to mutable flat metadata. */
export async function loadDialoguePublication({assetBase,fetcher=globalThis.fetch,crypto=globalThis.crypto}={}){
 if(typeof fetcher!=='function'||!crypto?.subtle)throw TypeError('Static publication fetcher and crypto required');const base=new URL(assetBase);if(!base.pathname.endsWith('/assets/cantina-custom-interactions/')||base.username||base.password||base.search||base.hash||!['https:','http:'].includes(base.protocol))throw Error('Static dialogue asset prefix required');
 const s=SELECTED_DIALOGUE_PUBLICATION,digest=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(v=>v.toString(16).padStart(2,'0')).join('');
 async function json(receipt){const url=new URL(receipt.path,base);if(url.origin!==base.origin||!url.href.startsWith(base.href))throw Error('Publication URL outside same prefix');const response=await fetcher(url,{cache:'force-cache',redirect:'error',credentials:'same-origin'});if(!response?.ok)throw Error('Static publication asset unavailable');const bytes=await response.arrayBuffer();if(bytes.byteLength!==receipt.bytes||await digest(bytes)!==receipt.sha256)throw Error('Static publication SHA or byte count mismatch');return JSON.parse(new TextDecoder().decode(bytes));}
 const p=await json(s);publicationOptions(p);const metadata={};await Promise.all(DIALOGUE_METADATA_KEYS.map(async key=>{const path=p.metadataPaths[key];metadata[key]=await json(p.metadata.find(r=>r.path===path));}));return validatePublicationMetadata(p,metadata);
}
