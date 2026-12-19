// Isolated, read-only Modern Cantina benchmark host. Never proxies assets or
// actions to the live helper. One startup status read becomes a public fixture.
import http from 'node:http';
import {createReadStream} from 'node:fs';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';

const REPO=fileURLToPath(new URL('../',import.meta.url));
const DEFAULT_WORK=path.join(os.homedir(),'Documents','Codex','2026-12-14','we-x20','work');
const FIELDS=['allyCode','name','guild','guildId','guildMemberLevel','portraitId','level','xp','highestGalacticPower','roster','rosterCount','snapshotRevision','snapshotSource','balanceRevision','balanceSyncedAt','syncedAt','serverTime','currencies','energy','dailies','cantinaUnlockHistory','dailyResetAt'];
const FORBIDDEN=/(?:nonce|authid|auth|token|credential|password|session|cookie|secret|rawstatus|history|jobs)/i;
const MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.gltf':'model/gltf+json','.glb':'model/gltf-binary','.wasm':'application/wasm','.ttf':'font/ttf','.otf':'font/otf','.woff':'font/woff','.woff2':'font/woff2','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml','.ico':'image/x-icon','.mp3':'audio/mpeg','.wav':'audio/wav','.ogg':'audio/ogg','.mp4':'video/mp4'};
const inside=(root,candidate)=>{const relative=path.relative(root,candidate);return relative===''||(!relative.startsWith('..'+path.sep)&&relative!=='..'&&!path.isAbsolute(relative));};
const ally=value=>typeof value==='string'&&/^\d{3}-?\d{3}-?\d{3}$/.test(value)?value.replaceAll('-',''):null;

function publicValue(value,depth=0){
 if(depth>24)return null;
 if(value===null||typeof value==='boolean'||typeof value==='string')return value;
 if(typeof value==='number')return Number.isFinite(value)?value:null;
 if(Array.isArray(value))return value.slice(0,8192).map(row=>publicValue(row,depth+1));
 if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).filter(([key])=>!FORBIDDEN.test(key)).map(([key,row])=>[key,publicValue(row,depth+1)]));
 return null;
}
function profile(value){
 if(!value||typeof value!=='object'||Array.isArray(value)||!ally(value.allyCode))return null;
 return Object.fromEntries(FIELDS.filter(key=>Object.hasOwn(value,key)).map(key=>[key,key==='allyCode'?ally(value[key]):publicValue(value[key])]));
}
export function publicRenderFixture(status){
 const current=profile(status?.profile),accounts=(status?.accountBalances?.accounts||[]).map(profile).filter(Boolean);
 const saved=(status?.savedAccounts||[]).filter(row=>ally(row?.allyCode)).map(row=>({name:typeof row.name==='string'?row.name:'Saved account',allyCode:ally(row.allyCode)}));
 return {connected:status?.connected===true,busy:false,savedAccounts:saved,profile:current,accountBalances:{accounts}};
}
export function validateFixtureFile(file,work=DEFAULT_WORK){
 if(typeof file!=='string'||!path.isAbsolute(file))throw Error('SWGOH_FIXTURE_FILE must be an absolute path in the chat work directory.');
 const root=path.resolve(work),resolved=path.resolve(file);if(!inside(root,resolved)||root===resolved)throw Error('Fixture file must remain inside the chat work directory.');return resolved;
}
export async function loadPublicFixture({file,reuse=false,work=DEFAULT_WORK,fetcher=globalThis.fetch}={}){
 const filename=validateFixtureFile(file,work);let fixture;
 if(reuse)fixture=publicRenderFixture(JSON.parse(await fs.readFile(filename,'utf8')));
 else{
  const response=await fetcher('http://127.0.0.1:5185/api/status',{signal:AbortSignal.timeout(30000),cache:'no-store'});if(!response.ok)throw Error('The public render input could not be read.');fixture=publicRenderFixture(await response.json());
  await fs.mkdir(path.dirname(filename),{recursive:true});const parent=await fs.realpath(path.dirname(filename)),realWork=await fs.realpath(path.resolve(work));if(!inside(realWork,parent))throw Error('Fixture parent resolves outside chat work.');
  // Refuse an existing symlink rather than replacing or following it.
  try{if((await fs.lstat(filename)).isSymbolicLink())throw Error('Fixture file must not be a symlink.');}catch(error){if(error.code!=='ENOENT')throw error;}
  await fs.writeFile(filename,JSON.stringify(fixture));
 }
 if(!fixture.savedAccounts.length||!fixture.profile||!fixture.accountBalances.accounts.length)throw Error('The frozen input needs confirmed saved-account render data.');return fixture;
}

function requestPath(target){
 const raw=String(target||'').split(/[?#]/,1)[0];let decoded;
 try{decoded=decodeURIComponent(raw);}catch{throw Object.assign(Error('Malformed static path'),{status:400});}
 if(!decoded.startsWith('/')||decoded.startsWith('//')||decoded.includes('\\')||decoded.includes('\0')||decoded.includes(':')||decoded.split('/').includes('..'))throw Object.assign(Error('Static path refused'),{status:403});
 return decoded;
}
export async function staticAssetPath(dist,target){
 const decoded=requestPath(target);
 const root=await fs.realpath(dist),candidate=path.resolve(root,decoded==='/'?'index.html':decoded.slice(1));if(!inside(root,candidate))throw Object.assign(Error('Static path refused'),{status:403});
 const resolved=await fs.realpath(candidate);if(!inside(root,resolved))throw Object.assign(Error('Static symlink refused'),{status:403});const stat=await fs.stat(resolved);if(!stat.isFile())throw Object.assign(Error('Static file unavailable'),{status:404});return {filename:resolved,size:stat.size,type:MIME[path.extname(resolved).toLowerCase()]||'application/octet-stream'};
}
export function readOnlyApi(pathname,search,fixture){
 if(pathname==='/api/status')return fixture;
 if(pathname==='/api/browser-settings')return {schema:1,values:{}};
 if(pathname==='/api/guild/settings')return {inGuild:false,canEdit:false};
 if(pathname==='/api/accounts/inspect'){
  const code=ally(search.get('allyCode')),row=fixture.profile?.allyCode===code?fixture.profile:fixture.accountBalances.accounts.find(row=>row.allyCode===code);return {profile:row||null};
 }
 return {};
}

export async function startFixtureServer({file,reuse=false,work=DEFAULT_WORK,dist=path.join(REPO,'dist'),port=5191,fetcher=globalThis.fetch}={}){
 const fixture=await loadPublicFixture({file,reuse,work,fetcher}),frozenStatus=JSON.stringify(fixture),distRoot=await fs.realpath(dist);
 const json=(res,body,method,status=200)=>{const encoded=typeof body==='string'?body:JSON.stringify(body);res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Content-Length':Buffer.byteLength(encoded),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(method==='HEAD'?undefined:encoded);};
 const server=http.createServer(async(req,res)=>{
  if(req.method!=='GET'&&req.method!=='HEAD'){json(res,{error:'This benchmark host is read-only.'},req.method,405);return;}
  try{
   requestPath(req.url);const url=new URL(req.url,'http://127.0.0.1:'+port);if(url.pathname.startsWith('/api/')){json(res,url.pathname==='/api/status'?frozenStatus:readOnlyApi(url.pathname,url.searchParams,fixture),req.method);return;}
   const asset=await staticAssetPath(distRoot,req.url);res.writeHead(200,{'Content-Type':asset.type,'Content-Length':asset.size,'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'});if(req.method==='HEAD'){res.end();return;}
   const stream=createReadStream(asset.filename);stream.on('error',()=>res.destroy());res.on('close',()=>stream.destroy());stream.pipe(res);
  }catch(error){if(!res.headersSent)json(res,{error:'Read-only fixture asset unavailable.'},req.method,error.status||(error.code==='ENOENT'?404:500));else res.destroy();}
 });
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen({host:'127.0.0.1',port,backlog:128},resolve);});return {server,savedCount:fixture.savedAccounts.length};
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 try{const running=await startFixtureServer({file:process.env.SWGOH_FIXTURE_FILE,reuse:process.env.SWGOH_FIXTURE_REUSE==='1',work:process.env.SWGOH_CHAT_WORK||DEFAULT_WORK});console.log(JSON.stringify({port:5191,savedCount:running.savedCount}));const close=()=>running.server.close(()=>process.exit(0));process.on('SIGINT',close);process.on('SIGTERM',close);}
 catch{process.stderr.write('Modern benchmark fixture could not start. Check the explicit fixture path and public render input.\n');process.exitCode=1;}
}
