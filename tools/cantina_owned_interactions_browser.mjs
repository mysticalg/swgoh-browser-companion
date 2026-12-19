// One isolated local static GET browser, always closed with its owned server.
import http from 'node:http';import fs from 'node:fs';import path from 'node:path';import {chromium} from 'playwright';
const root=process.cwd(),out=path.join(root,'work/cantina-owned-interactions/visual-proof');fs.mkdirSync(out,{recursive:true});
const requests=[],errors=[],rejected=[];
const server=http.createServer((req,res)=>{const pathname=decodeURIComponent(new URL(req.url,'http://localhost').pathname),file=path.resolve(root,'.'+pathname);if(req.method!=='GET'||!file.startsWith(root+path.sep)||!['/assets/','/node_modules/','/work/cantina-owned-interactions/'].some(prefix=>pathname.startsWith(prefix))){res.writeHead(403).end();return;}requests.push({method:req.method,path:pathname});try{const data=fs.readFileSync(file),mime={'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.glb':'model/gltf-binary','.f32':'application/octet-stream'}[path.extname(file)]||'application/octet-stream';res.writeHead(200,{'Content-Type':mime});res.end(data);}catch(e){res.writeHead(404).end();errors.push('Static GET '+pathname+' '+e.message);}});
let browser;
try{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin=`http://127.0.0.1:${server.address().port}`;
 browser=await chromium.launch({channel:'chrome',headless:true,args:['--renderer-process-limit=1','--num-raster-threads=1','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const context=await browser.newContext({viewport:{width:1600,height:1120},deviceScaleFactor:1});
 await context.route('**/*',async route=>{const request=route.request(),url=new URL(request.url());if(url.origin!==origin||request.method()!=='GET'){rejected.push({url:request.url(),method:request.method()});return route.abort();}return route.continue();});
 const page=await context.newPage();page.on('pageerror',e=>errors.push(e.stack));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 await page.goto(origin+'/work/cantina-owned-interactions/fixture.html');await page.waitForFunction(()=>window.fixtureState?.().ready,{},{timeout:60000});
 const evidence=[];await page.evaluate(()=>window.showIdle());await page.screenshot({path:path.join(out,'00-idle.png')});evidence.push(await page.evaluate(()=>window.fixtureState()));
 for(let i=0;i<7;i++){await page.evaluate(i=>window.showSource(i),i);await page.screenshot({path:path.join(out,`0${i+1}-gesture.png`)});evidence.push(await page.evaluate(()=>window.fixtureState()));}
 const lifecycle=await page.evaluate(()=>window.lifecycle());await page.evaluate(()=>window.showIdle());await page.screenshot({path:path.join(out,'08-restored-idle.png')});
 if(errors.length||rejected.length)throw Error(JSON.stringify({errors,rejected}));
 fs.writeFileSync(path.join(out,'browser-proof.json'),JSON.stringify({origin:'Ephemeral loopback static fixture; not a deployed app',errors,rejected,requests,evidence,lifecycle},null,2)+'\n');console.log(JSON.stringify({frames:evidence.length,errors,externalOrNonGET:rejected.length,requests:requests.length,lifecycle}));
}finally{if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
