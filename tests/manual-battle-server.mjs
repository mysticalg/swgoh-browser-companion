import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

export const routes = new Set(['/tests/fixtures/manual-battle.html','/manual-battle/ui.js',
  '/tests/fixtures/manual-battle-entry.html','/manual-battle/catalogue.js','/manual-battle/cantina-entry.js',
  '/assets/manual-battle/campaign-catalogue.json',
  '/manual-battle/state.js','/manual-battle/missions.js','/manual-battle/scene.js',
  '/manual-battle/character.js','/engine.js','/node_modules/three/build/three.module.js',
  '/node_modules/three/build/three.core.js',
  ...['anakin','ahsoka','b1','droideka','ventress'].flatMap(k=>[`/assets/${k}.json`,`/assets/${k}_tex.png`])]);
export async function startServer(port=0) {
  const server=createServer(async(req,res)=>{
    const path=new URL(req.url,'http://localhost').pathname;
    if(!routes.has(path)){res.writeHead(404).end();return;}
    try {
      const data=await readFile(new URL(`..${path}`,import.meta.url));
      res.setHeader('Content-Type',path.endsWith('.html')?'text/html':path.endsWith('.png')?'image/png':path.endsWith('.json')?'application/json':'text/javascript');res.end(data);
    } catch {res.writeHead(500).end();}
  });
  await new Promise(resolve=>server.listen(port,'127.0.0.1',resolve));return server;
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const server=await startServer(5179);console.log('Local practice only: http://127.0.0.1:5179/tests/fixtures/manual-battle.html (Ctrl+C stops)');
  for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>process.exit(0)));
}
