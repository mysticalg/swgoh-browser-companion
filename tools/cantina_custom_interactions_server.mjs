import http from 'node:http';import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url)),primary=process.env.CANTINA_PRIMARY_ROOT||'C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/outputs/swgoh-browser';
const routes=[['/vendor/three/',path.join(primary,'node_modules/three')],['/character-models/',path.join(primary,'dist/character-models')],['/',root]];
const types={'.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.css':'text/css','.html':'text/html','.glb':'model/gltf-binary','.f32':'application/octet-stream','.mp3':'audio/mpeg'};
http.createServer((req,res)=>{try{const url=new URL(req.url,'http://127.0.0.1');if(req.method!=='GET'||url.pathname.includes('/api/')){res.writeHead(405);res.end();return;}
 const [prefix,base]=routes.find(([p])=>url.pathname.startsWith(p)),relative=decodeURIComponent(url.pathname.slice(prefix.length)),file=path.resolve(base,relative||'cantina-custom-interactions/fixture.html');
 if(!file.startsWith(path.resolve(base)+path.sep)){res.writeHead(403);res.end();return;}const stat=fs.statSync(file);if(!stat.isFile())throw Error();res.writeHead(200,{'Content-Type':types[path.extname(file)]||'application/octet-stream','Cache-Control':'no-store'});fs.createReadStream(file).pipe(res);
 }catch{res.writeHead(404);res.end('Fixture file unavailable');}}).listen(Number(process.env.PORT||5197),'127.0.0.1',()=>console.log('Private localhost fixture listening on port '+(process.env.PORT||5197)));
