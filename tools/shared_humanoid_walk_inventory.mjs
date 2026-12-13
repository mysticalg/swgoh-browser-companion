import fs from 'node:fs/promises';import {createHash} from 'node:crypto';
const work='work/shared-humanoid-walk/',assets='assets/cantina/shared-humanoid-walk/',paths=[];
for(const d of ['tools/','tests/'])for(const p of await fs.readdir(d))if(p.startsWith(d==='tools/'?'shared_humanoid_walk':'shared-humanoid-walk'))paths.push(d+p);
for(const p of await fs.readdir(assets))paths.push(assets+p);
paths.push('docs/shared-humanoid-walk.md');
for(const p of await fs.readdir(work))if(!['source-sampler.mjs','bridge-inputs.json','handoff-inventory.json'].includes(p))paths.push(work+p);
const files={};for(const p of paths.sort()){const b=await fs.readFile(p);files[p]={bytes:b.length,sha256:createHash('sha256').update(b).digest('hex')};}
const data={base:'6b6243d88c83219cfa6a14901549983d76f5633d',definition:'THEMANDALORIAN',modelSha256:'9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20',enabled:'Original shared Humanoid Walk on exact corrected rig + optional explicitly APP measured external root support and pre-Avatar transitions; parent integration required',nativeOwnWalk:false,fullNativeAnimatorParity:false,preservedNativeReplayMaxErrorMetres:0.010198656978434186,files};
await fs.writeFile(work+'handoff-inventory.json',JSON.stringify(data,null,2)+'\n');console.log('Scoped inventory',Object.keys(files).length,'files plus inventory; no old assets copied');
