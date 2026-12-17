// Standalone loopback fixture server. Never serves helper, account, main or nav.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
export const routes=new Set([
  '/manual-battle/roster-fixture.html','/tests/fixtures/manual-battle.html','/tests/fixtures/manual-battle-entry.html',
  ...['ui','state','missions','scene','character','cantina-entry','catalogue','native-rules','owned-practice','roster','roster-data','roster-ui'].map(n=>`/manual-battle/${n}.js`),
  '/engine.js','/node_modules/three/build/three.module.js','/node_modules/three/build/three.core.js',
  '/assets/manual-battle/campaign-catalogue.json','/assets/manual-battle/roster-native.json',
  ...['anakin','ahsoka','b1','droideka','ventress'].flatMap(k=>[`/assets/${k}.json`,`/assets/${k}_tex.png`]),
]);
export async function startServer(port=0){
  const metadata=JSON.parse(await readFile(new URL('../assets/manual-battle/roster-native.json',import.meta.url),'utf8'));
  for(const u of Object.values(metadata.units))if(u.portrait)routes.add(u.portrait);
  const server=createServer(async(req,res)=>{
    if(req.method!=='GET'){res.writeHead(405).end();return;}
    const path=new URL(req.url,'http://localhost').pathname;
    if(!routes.has(path)){res.writeHead(404).end();return;}
    try{const data=await readFile(new URL(`..${path}`,import.meta.url));
      res.setHeader('Content-Type',path.endsWith('.html')?'text/html':path.endsWith('.json')?'application/json':path.endsWith('.png')?'image/png':path.endsWith('.webp')?'image/webp':'text/javascript');
      res.setHeader('Cache-Control','no-store');res.end(data);
    }catch{res.writeHead(500).end();}
  });
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',resolve);});return server;
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const server=await startServer(5179);console.log('Local roster fixture: http://127.0.0.1:5179/manual-battle/roster-fixture.html');
  for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>process.exit(0)));
}
