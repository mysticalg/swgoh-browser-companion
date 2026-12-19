import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {rosterModelForUnit,cantinaModelForAccount,publishedModelUrls} from '../roster-models.js';
const catalogue=JSON.parse(fs.readFileSync(new URL('../assets/cantina/roster-models.json',import.meta.url)));
test('native unit definitions keep distinct Kylo, Mandalorian and Luke variants',()=>{
 for(const [definition,model] of [['KYLOREN','kyloren'],['KYLORENUNMASKED','kylo_unmasked'],['THEMANDALORIAN','mandalorian'],['THEMANDALORIANBESKARARMOR','mandalorian_beskar'],['LUKESKYWALKER','luke_ep4']]){
  assert.equal(rosterModelForUnit({definition,portrait:'tex.charui_wrong'},catalogue),model);
 }
 assert.notEqual(rosterModelForUnit({definition:'JEDIKNIGHTLUKE'},catalogue),'luke_ep4');
});
test('missing models and ships never become vaguely similar characters',()=>{
 assert.equal(rosterModelForUnit({definition:'UNKNOWN',portrait:'tex.charui_kyloren'},catalogue),'');
 assert.equal(rosterModelForUnit({definition:'KYLOREN',type:2},catalogue),'');
 assert.equal(cantinaModelForAccount({portraitId:'custom',portraitTexture:'tex.vanity_unknown',fallbackDefinition:'KYLOREN'},catalogue),'');
 assert.equal(cantinaModelForAccount({portraitId:'custom',portraitTexture:'tex.vanity_mandobeskar'},catalogue),'mandalorian_beskar');
 assert.equal(cantinaModelForAccount({fallbackDefinition:'KYLOREN'},catalogue),'kyloren');
});
test('all obtainable character definitions have an explicit native prefab mapping',()=>{
 assert.equal(Object.keys(catalogue.units).length,351);
 assert.equal(catalogue.missingBundles.length,0);
 assert.ok(Object.values(catalogue.units).every(key=>/^[a-z0-9_-]+$/.test(key)));
});

test('incremental model manifest accepts only same-directory fingerprinted files',()=>{
 const hash='a'.repeat(64),base='http://127.0.0.1:5185/character-models/manifest.json';
 const models={kyloren:{sha256:hash,file:'kyloren-'+hash.slice(0,16)+'.glb'},wrong:{sha256:hash,file:'https://example.com/model.glb'},escape:{sha256:hash,file:'../model.glb'},broken:{sha256:'invalid',file:'broken.glb'}};
 const urls=publishedModelUrls({version:1,models},base);
 assert.equal(urls.size,1);assert.equal(urls.get('kyloren'),'http://127.0.0.1:5185/character-models/kyloren-'+hash.slice(0,16)+'.glb');
 assert.equal(publishedModelUrls({version:2,models},base).size,0);
});
