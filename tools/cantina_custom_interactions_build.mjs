import fs from 'node:fs';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {sources,families,bespoke} from '../cantina-custom-interactions/content.js';
import {humorousBespoke} from '../cantina-custom-interactions/humour.js';
import {createDialogueDatabase} from '../cantina-custom-interactions/database.js';
const root=fileURLToPath(new URL('../',import.meta.url));
const path=p=>root+p, read=p=>fs.readFileSync(path(p),'utf8'), sha=s=>crypto.createHash('sha256').update(s).digest('hex');
const raw=read('assets/roster/catalogue.json'), catalogue=JSON.parse(raw),native=JSON.parse(read('assets/cantina-custom-interactions/native-definitions.json')),characters={};
const rows=read('assets/cantina-custom-interactions/profiles.txt').split(/\r?\n/).filter(s=>s&&!s.startsWith('#'));
for(const line of rows){const [id,topic,question,answer,...rest]=line.split('|'),unit=catalogue.units[id]||native.definitions[id];
 if(rest.length||!unit||unit.type!==1||characters[id]||!answer)throw Error('Invalid authored profile '+id);
 const gesture=/^\[/.test(answer),translated=/^(In Huttese|In Ugnaught):/.test(answer);
 characters[id]={id,...unit,name:id==='BIBFORTUNA'?'Bib Fortuna':id==='ASAJVENTRESS_BOUNTYHUNTER'?'Asajj Ventress (Bounty Hunter)':unit.name,categories:unit.categories||[],topic,question,answer,personality:{inquiry:question,priority:topic,answer},voiceMode:gesture?'vocalization-subtitle':translated?'alien-language-subtitle':'speech',source:'editorial',identitySource:catalogue.units[id]?'catalogue':'native-definition',voice:{status:'pending-reference',profileVersion:1,identity:id,traitsSource:'editorial',delivery:gesture?'native vocalization with explanatory subtitle':translated?'native alien speech with translated subtitle':'character-specific authored diction; timbre requires evidenced reference'}};
}
const missing=Object.keys(catalogue.units).filter(id=>catalogue.units[id].type===1&&!characters[id]);if(missing.length)throw Error('Missing character profiles: '+missing.join(','));
const exchanges=[];
for(const [i,row] of [...bespoke,...humorousBespoke].entries())for(const reverse of [false,true]){
 const from=reverse?row.b:row.a,to=reverse?row.a:row.b,lines=reverse?row.ba:row.ab;
 exchanges.push({id:(row.id||`bespoke-${i}`)+(reverse?':reverse':':forward'),from,to,relationship:row.type,source:row.source,contentClass:'bespoke',conditions:{setting:'cantina-crossover',canonMeetingClaim:false,...(row.humor?{humor:row.humor,parodyOf:row.parodyOf}: {})},
  turns:lines.map((text,j)=>({speaker:j%2?to:from,text,kind:!reverse?row.turnKinds?.[j]||'original':row.source==='user'?'user-authored':'original',voiceMode:characters[j%2?to:from]?.voiceMode,...(!reverse&&j===0&&row.classicSourceURL?{classicAudioId:sha(row.classicSourceURL)}:{})}))});
}
for(const e of exchanges)for(const turn of e.turns){turn.textHash=sha(turn.text);turn.audioLookup={speaker:turn.speaker,textHash:turn.textHash};}
const relationships=[...new Map(exchanges.map(e=>[e.from+'>'+e.to,{from:e.from,to:e.to,kind:e.relationship,source:e.source,claimScope:e.source==='user'?'user-authored-crossover':'sourced-relationship-original-dialogue'}])).values()];
const db={schema:'cantina-custom-interactions/v1',version:'1.1.0',catalogue:{version:catalogue.version,file:'assets/roster/catalogue.json',sha256:sha(raw),nativeSourceSha256:native.sourceSha256},nativeCounts:native.counts,ownershipDefinitions:native.definitions,dialogueAliases:native.dialogueAliases,nativeIdentityGaps:native.pending,sources,families,characters,relationships,exchanges};
const library=createDialogueDatabase(db),audit=library.audit();
const strings=new Map();let maxTurnLength=0;
// Audit EVERY directed pair; collect exact content hashes for offline audio.
for(const from of Object.keys(characters))for(const to of Object.keys(characters)) {
 const choices=exchanges.filter(e=>e.from===from&&e.to===to),variants=choices.length||1;
 for(let variant=0;variant<variants;variant++)for(const turn of library.lookup(from,to,{variant}).turns){
  maxTurnLength=Math.max(maxTurnLength,turn.text.length);
  const textHash=sha(turn.text),key=turn.speaker+':'+textHash;
  if(!strings.has(key))strings.set(key,{speaker:turn.speaker,text:turn.text,textHash,voiceMode:turn.voiceMode,kind:turn.kind});
 }
}
if(maxTurnLength>300)throw Error('Overlong turn '+maxTurnLength);
const output='assets/cantina-custom-interactions/';
fs.writeFileSync(path(output+'database.json'),JSON.stringify(db));
const audition=JSON.parse(read(output+'audio/audition-status.json'));
fs.writeFileSync(path(output+'coverage.json'),JSON.stringify({...audit,maxTurnLength,uniqueSpeakerLines:strings.size,speechLines:[...strings.values()].filter(x=>x.voiceMode==='speech').length,generatedAuditionLines:audition.generatedAuditionLines,liveReadyGeneratedMP3s:audition.liveReadyGeneratedLines,fullBatchApproved:audition.fullBatchApproved},null,2)+'\n');
// Audio queue is a deterministic, inspectable line catalogue. Kept separate
// from runtime payload, deduplicated by exact speaker and text hash.
fs.mkdirSync(path('work/cantina-custom-interactions'),{recursive:true});
fs.writeFileSync(path('work/cantina-custom-interactions/audio-lines.jsonl'),[...strings.values()].sort((a,b)=>a.speaker.localeCompare(b.speaker)||a.textHash.localeCompare(b.textHash)).map(x=>JSON.stringify(x)).join('\n')+'\n');
console.log(JSON.stringify({...audit,maxTurnLength,uniqueSpeakerLines:strings.size,runtimeBytes:fs.statSync(path(output+'database.json')).size},null,2));
