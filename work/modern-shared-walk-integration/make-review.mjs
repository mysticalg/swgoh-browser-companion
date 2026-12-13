import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {reviewedWander,reviewedPopulation} from './review-hooks.mjs';
const root=new URL('../../',import.meta.url),out=new URL('./proposed/',import.meta.url);await fs.mkdir(out,{recursive:true});
const receipt={productionFilesModified:false,controllerApplied:false,parents:{}};
for(const [name,transform]of [['modern-source-wander.js',reviewedWander],['cantina-confirmed-population.js',reviewedPopulation]]){
 const raw=await fs.readFile(new URL(name,root)),proposed=Buffer.from(transform(raw));
 await fs.writeFile(new URL(name,out),proposed);receipt.parents[name]={beforeSha256:createHash('sha256').update(raw).digest('hex'),proposedSha256:createHash('sha256').update(proposed).digest('hex')};
}
await fs.writeFile(new URL('./hook-review-receipt.json',import.meta.url),JSON.stringify(receipt,null,2));console.log(JSON.stringify(receipt));
