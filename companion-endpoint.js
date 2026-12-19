// Private deployment opts into a protected same-origin backend through build metadata.
// No private hostnames, credentials or remote account sessions belong in this bundle.
export function companionEndpoint({location=globalThis.location,document=globalThis.document}={}){
 const local=location?.hostname==='127.0.0.1'&&location?.port==='5185';
 const meta=document?.querySelector('meta[name="swgoh-companion-base"]')?.content;
 const privateServer=Boolean(location?.protocol==='https:'&&typeof meta==='string'&&/^\/[a-z0-9-]+\/$/.test(meta)&&location.pathname?.startsWith(meta));
 const supported=local||privateServer||location?.origin==='https://mysticalg.github.io';
 return {local,privateServer,supported,apiBase:privateServer?meta.slice(0,-1):local?'':'http://127.0.0.1:5185'};
}
