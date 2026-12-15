// Static, loopback-only server for the opt-in offline fixture. No browser launch,
// helper imports, API endpoints, game requests or production integration.
import {createServer} from 'node:http';
import {readFile,stat} from 'node:fs/promises';
import {resolve,relative,extname,sep} from 'node:path';
import {fileURLToPath} from 'node:url';

export async function createPlanet837OracleServer({projectRoot=resolve(fileURLToPath(new URL('..',import.meta.url))),port=0}={}){
 const root=resolve(projectRoot),allowed=pathname=>
  /^\/tests\/fixtures\/planet837(?:\.html|\.mjs|-vs2\.dxbc|-ps6\.dxbc)$/.test(pathname)||
  /^\/tools\/planet837-dxbc-oracle\.mjs$/.test(pathname)||
  /^\/modern-cantina-(?:planet-shaders|planets|draw-context)\.js$/.test(pathname)||
  /^\/assets\/cantina-modern\/[A-Za-z0-9 _./:-]+$/.test(pathname)||
  /^\/node_modules\/three\/build\/[A-Za-z0-9_.-]+\.js$/.test(pathname);
 const mime={'.html':'text/html; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json; charset=utf-8','.bin':'application/octet-stream','.dxbc':'application/octet-stream','.png':'image/png'};
 const server=createServer(async(request,response)=>{
  try{
   if(!['GET','HEAD'].includes(request.method)){response.writeHead(405);response.end();return;}
   const pathname=decodeURIComponent(new URL(request.url,'http://127.0.0.1').pathname);
   if(!allowed(pathname)||pathname.split('/').some(p=>p==='..'||p==='.'||p.startsWith('.'))){response.writeHead(404);response.end();return;}
   const path=resolve(root,'.'+pathname),inside=relative(root,path);
   if(!inside||inside.startsWith('..'+sep)||inside==='..'||!((await stat(path)).isFile())){response.writeHead(404);response.end();return;}
   const bytes=await readFile(path);
   response.writeHead(200,{'content-type':mime[extname(path)]||'application/octet-stream','content-length':bytes.length,'cache-control':'no-store','x-content-type-options':'nosniff'});
   response.end(request.method==='HEAD'?undefined:bytes);
  }catch{response.writeHead(404);response.end();}
 });
 await new Promise((accept,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',accept);});
 const address=server.address();
 return {server,url:`http://127.0.0.1:${address.port}/tests/fixtures/planet837.html`,close:()=>new Promise((accept,reject)=>server.close(error=>error?reject(error):accept()))};
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const port=process.argv[2]===undefined?0:Number(process.argv[2]);
 if(!Number.isInteger(port)||port<0||port>65535)throw Error('Optional port must be 0–65535');
 const fixture=await createPlanet837OracleServer({port});
 console.log(JSON.stringify({fixture:'planet837-original-DXBC-comparison',url:fixture.url,execution:'not started; open URL explicitly',stop:'Ctrl+C'}));
 for(const signal of ['SIGINT','SIGTERM'])process.once(signal,()=>fixture.server.close(()=>process.exit(0)));
}
