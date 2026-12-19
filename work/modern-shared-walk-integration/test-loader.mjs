import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {resolve as parentResolve,load as parentLoad} from '../../tools/modern_cantina_shared_walk_loader.mjs';
export const resolve=parentResolve;
export async function load(url,context,next){
 if(url.endsWith('/tests/shared-humanoid-walk.test.js')){
  let source=fs.readFileSync(fileURLToPath(url),'utf8');
  const original="fs.readFile('assets/cantina/mandalorian-relaxed-walk/target-native.f32')",replacement="fs.readFile('work/modern-shared-walk-integration/source/target-native.f32')";
  if(source.split(original).length!==2)throw Error('Historical source trace test path changed');
  const bytes=fs.readFileSync('work/modern-shared-walk-integration/source/target-native.f32');
  if(createHash('sha256').update(bytes).digest('hex')!=='6d4d724b7008d79f8ad54253cfbe2a1ef0e350c416782ae4f538e26e1f2e8be0')throw Error('Pinned historical trace changed');
  return {format:'module',source:source.replace(original,replacement),shortCircuit:true};
 }
 return parentLoad(url,context,next);
}
