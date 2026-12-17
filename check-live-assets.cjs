(async()=>{ const fs=require('fs'); const path=require('path'); 
const root=process.argv[2], out=process.argv[3];
function walk(d,a=[]){for(const e of fs.readdirSync(d,{withFileTypes:true})){const p=path.join(d,e.name);if(e.isDirectory())walk(p,a);else a.push(p)}return a}
const files=walk(root).filter(p=>p.includes(`${path.sep}assets${path.sep}`)||path.basename(p)==='index.html');
const base='https://id-recordings.com/starwars/';
let missing=[]; let done=0; const queue=files.slice();
async function worker(){while(queue.length){const p=queue.shift();const rel=path.relative(root,p).split(path.sep).join('/');let ok=false;try{const res=await fetch(base+rel,{method:'HEAD',redirect:'manual'});ok=res.status===200;}catch{}if(!ok)missing.push(rel);done++;if(done%250===0)console.error(done+'/'+files.length)}}
await Promise.all(Array.from({length:40},worker)); fs.writeFileSync(out,JSON.stringify({total:files.length,missing:missing.sort()},null,2)); console.log(JSON.stringify({total:files.length,missing:missing.length}));
})();
