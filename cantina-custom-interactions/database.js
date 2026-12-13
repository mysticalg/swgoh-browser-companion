const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
export function validateDatabase(db) {
 if(db?.schema!=='cantina-custom-interactions/v1'||!db.characters||!db.exchanges||!db.sources)throw Error('Unsupported dialogue database');
 for(const [id,c] of Object.entries(db.characters)) {
  if(c.id!==id||c.type!==1||!c.question.includes('{topic}')||!c.answer||!c.topic||!c.voiceMode)throw Error('Incomplete character '+id);
 }
 const ids=new Set();
 for(const e of db.exchanges) {
  if(ids.has(e.id)||!own(db.characters,e.from)||!own(db.characters,e.to)||!db.sources[e.source]||e.turns.length<2)throw Error('Invalid exchange '+e.id);
  ids.add(e.id);
  e.turns.forEach((t,i)=>{
   if(t.speaker!==(i%2?e.to:e.from)||!t.text||t.text.length>300||!['original','quote','user-authored'].includes(t.kind))throw Error('Broken reply chain '+e.id);
   if(t.kind==='quote'&&!db.sources[e.source].quotes?.includes(t.text))throw Error('Unverified quotation '+e.id);
  });
 }
 return true;
}

export function createDialogueDatabase(db) {
 validateDatabase(db);
 const freeze=value=>{if(value&&typeof value==='object'&&!Object.isFrozen(value)){Object.values(value).forEach(freeze);Object.freeze(value);}return value;};freeze(db);
 let auditCache=null;
 const pairs=new Map(), families=new Map();
 for(const [family,ids] of Object.entries(db.families))for(const id of ids)families.set(id,family);
 for(const e of db.exchanges){const k=e.from+'>'+e.to;if(!pairs.has(k))pairs.set(k,[]);pairs.get(k).push(e);}
 function coreLookup(from,to,{variant=0}={}) {
  const a=db.characters[from],b=db.characters[to];if(!a||!b)return null;
  const custom=pairs.get(from+'>'+to);
  if(custom)return structuredClone(custom[((variant%custom.length)+custom.length)%custom.length]);
  const same=from===to,era=!same&&families.has(from)&&families.get(from)===families.get(to);
  const shared=a.categories.filter(c=>b.categories.includes(c)&&c.startsWith('affiliation_'));
  // Four linked turns. Each speaker has a distinct authored question in their
  // own voice addressing the OTHER's specific topic, and their own answer.
  // These are compact compositional records, not asserted shared canon history.
  const ask=(speaker,target)=>speaker.question.replace('{topic}',target.topic);
  const turns=era?[
   {speaker:from,text:`Another version of me: ${ask(a,b)}`},
   {speaker:to,text:b.answer},
   {speaker:to,text:`And from your point in our story: ${ask(b,a)}`},
   {speaker:from,text:a.answer},
  ]:same?[
   {speaker:from,text:ask(a,b)}, {speaker:to,text:b.answer},
  ]:[{speaker:from,text:ask(a,b)},{speaker:to,text:b.answer},{speaker:to,text:ask(b,a)},{speaker:from,text:a.answer}];
  // Nonverbal identities retain stage directions/subtitles; no human TTS.
  for(const t of turns){t.kind='original';t.voiceMode=db.characters[t.speaker].voiceMode;}
  return {id:`composed:${from}>${to}`,from,to,relationship:era?'same-person-crossover':same?'same-identity-crossover':shared.length?'shared-affiliation-only':'unknown',
   sharedAffiliations:shared,source:era?'user':'editorial',contentClass:'composed-character-specific',conditions:{setting:'cantina-crossover',canonMeetingClaim:false},turns};
 }
 function supportsDefinition(id){return Boolean(db.characters[id]||db.characters[db.dialogueAliases?.[id]?.dialogueIdentity]);}
 function lookup(from,to,options={}){
  const a=db.characters[from]?from:db.dialogueAliases?.[from]?.dialogueIdentity,b=db.characters[to]?to:db.dialogueAliases?.[to]?.dialogueIdentity;
  if(!a||!b)return null;const e=coreLookup(a,b,options);if(!e)return null;if(a===from&&b===to)return e;
  const same=a===b;
  return {...e,id:e.id+':runtime:'+from+'>'+to,from,to,dialogueIdentities:[a,b],identitySource:'native-definition-alias',turns:e.turns.map((t,i)=>({...t,speaker:e.contentClass==='bespoke'?(i%2?to:from):same?(i%2?to:from):(i===0||i===3?from:to)}))};
 }
 return Object.freeze({version:db.version,characters:db.characters,ownershipDefinitions:db.ownershipDefinitions||db.characters,sources:db.sources,lookup,supportsDefinition,
  audit(){if(auditCache)return structuredClone(auditCache);const ids=Object.keys(db.characters);let composed=0,bespoke=0,era=0,unknown=0;const gaps=[];
   for(const a of ids)for(const b of ids)if(a!==b){const e=lookup(a,b);if(!e){gaps.push([a,b]);continue;}if(e.contentClass==='bespoke')bespoke++;else composed++;if(e.relationship==='same-person-crossover')era++;if(e.relationship==='unknown')unknown++;}
   const nativeIds=Object.keys(db.ownershipDefinitions||db.characters).filter(k=>(db.ownershipDefinitions||db.characters)[k].type===1);let nativeCovered=0;
   for(const a of nativeIds)for(const b of nativeIds)if(a!==b){const e=lookup(a,b);if(e){if(e.from!==a||e.to!==b||e.turns.some(t=>![a,b].includes(t.speaker)))throw Error('Runtime identity remapping failed');nativeCovered++;}}
   auditCache={characters:ids.length,meshCataloguePersonas:db.nativeCounts?.meshCataloguePersonas??ids.length,nativeDefinitionCounts:db.nativeCounts,runtimeDialogueIdentities:ids.length+Object.keys(db.dialogueAliases||{}).length,fullNativeDirectedPairs:nativeIds.length*(nativeIds.length-1),nativeRuntimeCoveredPairs:nativeCovered,nativeRuntimePairGaps:nativeIds.length*(nativeIds.length-1)-nativeCovered,nativeIdentityGaps:db.nativeIdentityGaps||[],directedPairs:ids.length*(ids.length-1),coveredPairs:composed+bespoke,bespokeDirectedPairs:bespoke,composedDirectedPairs:composed,samePersonDirectedPairs:era,unknownRelationshipPairs:unknown,missingPairs:gaps,
    limitations:['Composed dialogue is character-authored topic/question/answer composition, not hand-written prose for every Cartesian pair.','Shared game affiliation does not establish acquaintance. Unknown relationships stay unknown.','Significant relationships beyond the explicit relationship table still need editorial bespoke expansion.','Voice, model, idle and social-gesture coverage are separate audits.']};return structuredClone(auditCache);}});
}
