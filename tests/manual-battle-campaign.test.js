import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { spawnSync } from 'node:child_process';
import { validateCatalogue, browseMissions, readConfirmedOwnedSquad } from '../manual-battle/catalogue.js';
import { ManualBattleSession } from '../manual-battle/state.js';

const json=path=>JSON.parse(readFileSync(new URL(path,import.meta.url)));
const raw=json('../assets/manual-battle/campaign-catalogue.json');
const source=json('../assets/manual-battle/campaign-source.json');
const catalogue=validateCatalogue(raw);
const hash=b=>createHash('sha256').update(b).digest('hex');
test('offline import reproduces the checked-in catalogue and rejects corrupt/ambiguous wire records',()=>{
  const check=spawnSync('python',['manual-battle/import-campaign.py','--check'],{encoding:'utf8'});
  assert.equal(check.status,0,check.stderr);
  const checkErrors=spawnSync('python',['-c',`
import importlib.util,json,copy
s=importlib.util.spec_from_file_location('campaign','manual-battle/import-campaign.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
source=json.loads(open('assets/manual-battle/campaign-source.json').read())
for raw in [bytes([0]),bytes([10,10,1]),bytes([128])*11,bytes([15])]:
 try:m.wire(raw)
 except ValueError:pass
 else:raise AssertionError('Malformed wire accepted')
for kind in ['duplicate','hash','outside','identity']:
 d=copy.deepcopy(source)
 if kind=='duplicate':d['missions'].append(d['missions'][0])
 if kind=='hash':d['missions'][0]['sha256']='0'*64
 if kind=='outside':d['missions'][0]['id']='C01SP:M01:N01:4:Mi01'
 if kind=='identity':d['modelUnits'][0]['sha256']='0'*64
 try:m.compile_catalogue(d,{})
 except ValueError:pass
 else:raise AssertionError('Invalid source accepted: '+kind)
print('corrupt, duplicate, out-of-scope and identity records rejected')
`],{encoding:'utf8'});
  assert.equal(checkErrors.status,0,checkErrors.stderr);
});

test('27 real first-map nodes match read-only helper IDs; source bytes and localization are pinned',()=>{
  const helper=JSON.parse(gunzipSync(readFileSync(new URL('../helper/activity-catalogue.json.gz',import.meta.url))));
  const ids=new Set(helper.missions.map(m=>[m.campaign,m.map,m.node,m.difficulty,m.mission].join(':')));
  assert.equal(catalogue.missions.length,27);
  assert.deepEqual([...new Set(catalogue.missions.map(m=>m.campaign))].sort(),['C01D','C01H','C01L']);
  assert.equal(hash(readFileSync(new URL('../helper/localization.json.gz',import.meta.url))),source.localizationSource.sha256);
  for(const m of catalogue.missions){
    assert.ok(ids.has(m.id),m.id);assert.equal(m.nativePlayable,false);
    assert.ok(m.waves.every(w=>w.units===null));
    const record=source.missions.find(s=>s.id===m.id);
    assert.equal(hash(Buffer.from(record.wire,'base64')),m.provenance.missionSha256);
    assert.ok(m.enemyPreviews.every(u=>u.definitionId && u.prefab));
  }
});

test('filters are detached, exact and bounded; unknown search does not fall back to a preset',()=>{
  const before=structuredClone(catalogue);
  const rows=browseMissions(catalogue,{campaign:'C01H',difficulty:'4'});
  assert.equal(rows.length,7);assert.ok(rows.every(m=>m.campaign==='C01H'));
  const one=browseMissions(catalogue,{query:'C01L:M01:N01:4:Mi03'});
  assert.equal(one.length,1);one[0].waves[0].id='changed';
  assert.deepEqual(catalogue,before);
  assert.deepEqual(browseMissions(catalogue,{query:'does-not-exist'}),[]);
  assert.deepEqual(browseMissions(catalogue,{campaign:'multiplayer'}),[]);
});

test('confirmed owned projection binds exact identities only, never an NPC/variant alias',()=>{
  const input={schema:1,confirmedOwned:true,source:'Owner memory snapshot',observedAt:'2026-12-12T23:00:00Z',units:[
    {instanceId:'1',baseId:'AHSOKATANO',owned:true},{instanceId:'2',baseId:'GLAHSOKATANO',owned:true},
    {instanceId:'3',baseId:'PVE_ANAKINKNIGHT',owned:true},{instanceId:'4',baseId:'B1BATTLEDROID',owned:true}]};
  const before=structuredClone(input);const result=readConfirmedOwnedSquad(input,catalogue);
  assert.equal(result.units[0].modelKind,'ahsoka');
  assert.ok(result.units.slice(1).every(u=>u.modelKind===null && /no character substitution/.test(u.presentation)));
  result.units[0].baseId='changed';assert.deepEqual(input,before);
  assert.equal(readConfirmedOwnedSquad(null,catalogue).units.length,0);
  for(const bad of [{...input,confirmedOwned:false},{...input,observedAt:'bad'}, {...input,units:[input.units[0],input.units[0]]},
    {...input,units:[{...input.units[0],owned:false}]},{...input,units:[]}, {...input,units:[{...input.units[0],baseId:'ahsoka'}]},
    {...input,units:[input.units[0],{...input.units[0],instanceId:'another-instance'}]}])
    assert.throws(()=>readConfirmedOwnedSquad(bad,catalogue));
  const missing=readConfirmedOwnedSquad(input,null);assert.equal(missing.units[0].modelKind,null);
});

test('catalogue validation fails closed and native selection never starts a practice alias',()=>{
  for(const mutate of [d=>d.missions.push(d.missions[0]),d=>d.missions[0].nativePlayable=true,
    d=>d.missions[0].waves[0].units=['b1'],d=>d.missions[0].id='practice-0',d=>d.missions=[],
    d=>d.modelUnits[0].baseId='GLAHSOKATANO',d=>d.modelUnits[0].prefab='unit.char_anakinknight_pre']){
    const d=structuredClone(raw);mutate(d);assert.throws(()=>validateCatalogue(d));
  }
  assert.throws(()=>validateCatalogue(null));
  const session=new ManualBattleSession();const before=session.snapshot();
  for(const m of catalogue.missions)assert.throws(()=>session.start(m.id),/Unknown practice mission/);
  assert.deepEqual(session.snapshot(),before);
  session.start('practice-0');assert.equal(session.snapshot().phase,'player');session.close();
  assert.equal(session.snapshot().phase,'closed');
});
