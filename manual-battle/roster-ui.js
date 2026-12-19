import { OwnedPracticeSession, OWNED_PRACTICE_NOTICE, TRAINING_ACTIONS } from './owned-practice.js';
import { browseMissions } from './catalogue.js';
import { nativeCooldownDefinition } from './native-rules.js';
import { nativePortraitUrl } from './roster-data.js';

export function mountRosterManualBattle(host,{roster,nativeData,catalogue=null,catalogueError='',onReturn=()=>{},onOpeningPractice=null}={}) {
  if(!host?.attachShadow || host.shadowRoot || !roster)throw Error('Fresh manual roster mount and reducer required');
  const root=host.attachShadow({mode:'open'});
  let session=new OwnedPracticeSession(),disposed=false,scene=null,sceneGeneration=0,lastDiagnostics=null,sceneEnabled=true,ownerVisible=true;
  let messageText='',query='',missionId='',missionDifficulty='',detailUnit=null;
  const style=document.createElement('style');
  style.textContent=`:host{display:block;background:#111b2c;color:#e8eef8;border:1px solid #49647f;border-radius:18px;padding:22px;margin:10px auto;max-width:1160px;font:16px var(--game-ui-font, sans-serif)}:host([hidden]){display:none}*{box-sizing:border-box}h1,h2,h3{font-family:var(--game-ui-heading-font, sans-serif);color:#ffe09a}button,select,input{font:inherit;color:inherit;background:#213750;border:1px solid #7396b9;border-radius:8px;padding:10px;margin:4px;max-width:100%}button{cursor:pointer}button:disabled{opacity:.45;cursor:default}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #ffe09a}.notice{color:#c8d8ec;line-height:1.5}p,li{overflow-wrap:anywhere}.layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(280px,.75fr);gap:20px}.roster{display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:8px}.card{display:flex;align-items:center;gap:8px;text-align:left;width:100%;min-height:84px;margin:0}.portrait{width:56px;height:56px;object-fit:contain;flex:none;background:#112338;border-radius:8px}.card small,.unit small{display:block;color:#c6d8ed;line-height:1.4}.selected{outline:3px solid #f3cd73}.side{display:flex;flex-wrap:wrap;gap:6px}.side button[aria-pressed=true]{background:#426b74;border-color:#f3cd73}.badge{display:inline-block;background:#304353;border-radius:5px;padding:3px 6px;font-size:13px;margin:2px}.teams{display:grid;grid-template-columns:1fr 1fr;gap:18px}.unit{display:flex;align-items:center;text-align:left;gap:8px;width:100%;margin:6px 0}.active{color:#ffe09a}progress{width:100%;accent-color:#6fd9b3}.controls{border:1px solid #66849d;border-radius:12px;padding:12px}.fallback{color:#ffdb9c}.alert{color:#ffccaa}.squad{padding:12px;background:#172b3a;border-radius:12px}@media(max-width:760px){.layout,.teams{grid-template-columns:1fr}:host{padding:12px}.roster{grid-template-columns:repeat(auto-fill,minmax(145px,1fr))}.card{font-size:14px}.portrait{width:42px;height:42px}}`;
  const heading=document.createElement('h1');heading.textContent='Manual battles · confirmed roster';
  const notice=document.createElement('p');notice.className='notice';notice.textContent=OWNED_PRACTICE_NOTICE;
  const viewport=document.createElement('div'),sceneStatus=document.createElement('p'),panel=document.createElement('section');sceneStatus.className='notice';panel.setAttribute('aria-label','Manual roster battles');
  style.textContent+='.card span{min-width:0;overflow-wrap:anywhere}.unit:disabled{opacity:1;cursor:default;background:#182b3c}.unit.dead{opacity:.7}';
  root.append(style,heading,notice,viewport,sceneStatus,panel);
  function stopScene(){sceneGeneration++;if(scene){scene.dispose();lastDiagnostics=scene.diagnostics();scene=null;}viewport.replaceChildren();viewport.hidden=true;sceneStatus.textContent='';}
  async function syncScene(s){
    if(s.phase==='selection'||!sceneEnabled){stopScene();return;}
    viewport.hidden=!ownerVisible;if(scene){scene.update(s);return;}
    const generation=++sceneGeneration;sceneStatus.textContent='Loading exact local 3D assets. Manual controls remain available.';
    try{const {createManualBattleScene}=await import('./scene.js');if(disposed||generation!==sceneGeneration||!host.isConnected)return;
      scene=createManualBattleScene(viewport,{onTarget(id){try{session.selectTarget(id);render();}catch(error){show(error.message);}},onStatus(text){sceneStatus.textContent=text;}});
      scene.setVisible(ownerVisible);scene.update(session.snapshot());
    }catch(error){if(!disposed&&generation===sceneGeneration)sceneStatus.textContent=`3D unavailable: ${error.message}. Portrait/text controls remain available.`;}
  }
  function node(tag,text,parent=panel){const el=document.createElement(tag);if(text!=null)el.textContent=text;parent.append(el);return el;}
  function button(text,fn,parent=panel,disabled=false){const el=node('button',text,parent);el.type='button';el.disabled=disabled;el.addEventListener('click',()=>{try{fn();}catch(error){show(error.message);}});return el;}
  function show(text){messageText=text;const el=panel.querySelector('[role=alert]');if(el)el.textContent=text;}
  function image(unit,parent){
    const url=nativePortraitUrl(unit.portrait);if(!url)return;
    const img=node('img',null,parent);img.src=url;img.alt='';img.loading='lazy';img.decoding='async';img.className='portrait';img.onerror=()=>{const fallback=document.createElement('span');fallback.textContent='Portrait unavailable';fallback.className='badge';img.replaceWith(fallback);};
  }
  function abilityAudit(unit,parent){
    const details=node('details',null,parent);node('summary','Original ability data · execution unavailable',details);
    const supplied=unit.abilities ?? [];
    if(!supplied.length)node('p','No original ability levels supplied. No native unlocks inferred.',details);
    for(const ability of supplied){
      const skill=ability.referenceKnown?nativeData.skills?.[ability.id]:null,native=ability.referenceKnown?nativeData.abilities?.[skill?.abilityId ?? ability.id]:null;
      let suffix=ability.referenceKnown?'Native cooldown tier is unknown.':'No matching original reference for this character; retained as unverified owner data.';
      if(native && ability.tierIndex!=null){try{const c=nativeCooldownDefinition(native,ability.tierIndex);suffix=`Native ${c.timing}; maximum ${c.maximum}.`;}catch{suffix='Native cooldown variant is unsupported.';}}
      node('p',`${native?.name ?? ability.id} [${ability.id}] · supplied level ${ability.level ?? 'unknown'} · tier index ${ability.tierIndex ?? 'unknown'}. ${suffix}`,details);
    }
    node('p','Training moves below are generic local actions. These original character ability graphs/passives are not executed.',details);
  }
  function campaignReference(parent,alignment){
    node('h2','Original campaign reference',parent);
    if(!catalogue){node('p',catalogueError||'Campaign metadata unavailable. Local roster training remains separate.',parent);return;}
    const all=browseMissions(catalogue,{campaign:alignment==='light'?'C01L':'C01D',difficulty:missionDifficulty});
    const label=node('label','Difficulty ',parent),difficulty=node('select',null,label);difficulty.setAttribute('aria-label','Campaign difficulty');
    for(const [value,text] of [['','All'],['4','Normal'],['5','Hard']]){const o=node('option',text,difficulty);o.value=value;}difficulty.value=missionDifficulty;
    difficulty.onchange=()=>{missionDifficulty=difficulty.value;render();};
    if(!all.length){node('p','No supported campaign nodes match.',parent);return;}
    if(!all.some(m=>m.id===missionId))missionId=all[0].id;
    const select=node('select',null,parent);select.setAttribute('aria-label','Original campaign mission');
    for(const m of all){const o=node('option',`${m.mode} ${m.label} · ${m.id}`,select);o.value=m.id;}select.value=missionId;select.onchange=()=>{missionId=select.value;render();};
    const mission=all.find(m=>m.id===missionId);node('p',`${mission.id} · ${mission.description}`,parent);
    const eligibility=roster.eligibility(missionId);
    node('p','Known entry requirements are checked against original node metadata. Account unlock, energy and complete native eligibility remain unknown.',parent).className='notice';
    node('p',JSON.stringify(eligibility),node('details',null,parent)).parentElement.insertAdjacentHTML('afterbegin','<summary>Native squad entry checks</summary>');
    node('p',`Original encounter IDs: ${mission.waves.map(w=>w.id).join(', ')}. No admitted original paired BattleData supplies ordered enemy squads and UnitDefs.`,parent);
    button('Native campaign start unavailable',()=>{},parent,true);
    node('p','Enemy previews are not wave assignments. Training below does not play this campaign node.',parent).className='notice';
  }
  function selection(){
    const r=roster.snapshot();
    const banner=node('p',r.projection?`Account ${r.accountId} · roster revision ${r.revision} · ${r.projection.source}`:'No owner-confirmed roster supplied. Ownership is unknown.');banner.className='notice';
    if(r.counts.neutral||r.counts.unknown)node('p',`${r.counts.neutral} neutral and ${r.counts.unknown} unknown-side owned units cannot be assigned to a Light/Dark squad without matching original side metadata.`).className='notice';
    const side=node('div');side.className='side';
    for(const [alignment,text] of [['light','Light Side'],['dark','Dark Side']]){const b=button(text,()=>{roster.setAlignment(alignment);detailUnit=null;missionId='';query='';render();},side);b.setAttribute('aria-pressed',String(r.alignment===alignment));}
    const layout=node('div');layout.className='layout';const left=node('div',null,layout),right=node('aside',null,layout);
    node('h2',`${r.alignment==='light'?'Light Side':'Dark Side'} owned characters`,left);
    const label=node('label','Search owned roster ',left),search=node('input',null,label);search.type='search';search.value=query;search.setAttribute('aria-label','Search owned roster');
    search.oninput=()=>{const p=search.selectionStart;query=search.value;render();const n=panel.querySelector('input');n?.focus();n?.setSelectionRange(p,p);};
    const units=r.units.filter(u=>`${u.name} ${u.baseId} ${u.categories.join(' ')}`.toLowerCase().includes(query.trim().toLowerCase()));
    node('p',`${units.length} confirmed-owned ${r.alignment} characters · select up to five`,left);
    const grid=node('div',null,left);grid.className='roster';
    for(const unit of units){
      const b=button('',()=>{roster.toggle(unit.instanceId);detailUnit=unit.instanceId;render();},grid,!unit.selectable || (!unit.selected && r.selected.length>=5));
      b.className=`card${unit.selected?' selected':''}`;b.setAttribute('aria-pressed',String(unit.selected));b.setAttribute('aria-label',`${unit.selected?'Remove':'Select'} ${unit.name} [${unit.instanceId}]`);
      image(unit,b);const text=node('span',unit.name,b);node('small',`${unit.baseId} · level ${unit.level ?? '?'}`,text);
      node('small',unit.modelKind?'Exact local 3D model':unit.portrait?'Original portrait · exact model missing':'Text fallback · exact model missing',text);
    }
    if(!units.length)node('p','No confirmed-owned characters for this side/filter. Shards and similarly named characters do not establish ownership.',left);
    const squad=node('div',null,right);squad.className='squad';node('h2',`Selected squad · ${r.selected.length}/5`,squad);
    for(const unit of roster.selectedUnits()){
      const row=node('p',`${unit.name} · ${unit.instanceId}`,squad);row.className='notice';
      button(`Inspect ${unit.name}`,()=>{detailUnit=unit.instanceId;render();},squad);
    }
    button('Start roster practice',()=>{
      const current=roster.snapshot();session.start({accountId:current.accountId,rosterRevision:current.revision,alignment:current.alignment,units:roster.selectedUnits()});messageText='';render('Execute training action');
    },squad,!r.selectionValid);
    node('p','One local training drill using your selected squad. Opponents are reconstructed opening-practice units; no native mission starts.',squad).className='notice';
    const selected=r.projection?.units.find(u=>u.instanceId===detailUnit);
    if(selected){
      node('h3',selected.name,squad);node('p',`${selected.baseId} · ${selected.instanceId}`,squad);
      node('p',`Original factions: ${selected.categories.filter(c=>c.startsWith('affiliation_')||c.startsWith('profession_')).join(', ')||'none supplied by metadata'}`,squad);
      node('p',`Supplied progression: level ${selected.level??'unknown'}, native rarity value ${selected.rarity??'unknown'}, gear tier ${selected.gearTier??'unknown'}, relic tier ${selected.relicTier??'unknown'}.`,squad);
      node('p',selected.stats?`Supplied original stats (${selected.stats.source}): HP ${selected.stats.maxHealth??'unknown'}, protection ${selected.stats.protection??'unknown'}, speed ${selected.stats.speed??'unknown'}, physical damage ${selected.stats.physicalDamage??'unknown'}, special damage ${selected.stats.specialDamage??'unknown'}.`:'No original combat stats supplied; practice will use explicitly labelled generic baselines.',squad);
      abilityAudit(selected,squad);
    }
    campaignReference(right,r.alignment);
    if(onOpeningPractice){button('Open original practice presets',onOpeningPractice);node('p','The original fixed Anakin/Ahsoka opening practice is available separately, including when no owned roster is supplied.').className='notice';}
    button('Return to owner',leave);
  }
  function battle(s){
    node('p',`Account ${s.accountId} · frozen roster revision ${s.rosterRevision} · ${s.alignment==='light'?'Light Side':'Dark Side'} local practice`).className='notice';
    const title=node('h2',s.result?`Local practice ${s.result}`:`Local practice · Wave ${s.wave} · Turn ${s.turn} · ${s.actor.name}`);title.setAttribute('role','status');
    if(s.phase==='player'){
      const controls=node('div');controls.className='controls';node('h3','Generic training actions',controls);
      for(const action of TRAINING_ACTIONS){const b=button(`${action.name} · cooldown ${s.actor.cooldowns[action.id]}`,()=>{session.selectAction(action.id);render();},controls,s.actor.cooldowns[action.id]>0);b.setAttribute('aria-pressed',String(s.selectedAction===action.id));}
      const action=TRAINING_ACTIONS.find(a=>a.id===s.selectedAction);node('p',`${action.description} Choose a living ${s.targetSide==='ally'?'teammate':'opponent'}, then execute.`,controls);
      button('Execute training action',()=>{session.act();render('Execute training action');},controls,!s.target);
      abilityAudit(s.actor.original,controls);
    }
    if(s.phase==='enemy')button('Resolve training enemy turn',()=>{session.enemyStep();render('Execute training action');});
    if(['player','enemy'].includes(s.phase))button('Retreat local practice',()=>{session.retreat();render();});
    const teams=node('div');teams.className='teams';
    for(const [title,units,side] of [['Your selected squad',s.allies,'ally'],['Training opponents',s.enemies,'enemy']]){
      const group=node('div',null,teams);node('h3',title,group);
      for(const unit of units){
        const canTarget=s.phase==='player'&&s.targetSide===side&&unit.hp>0;
        const b=button('',()=>{session.selectTarget(unit.id);render();},group,!canTarget);b.className=`unit${s.target===unit.id?' selected':''}${unit.hp===0?' dead':''}`;
        b.setAttribute('aria-label',`Target ${unit.name} [${unit.id}]`);b.setAttribute('aria-pressed',String(s.target===unit.id));image(unit,b);
        const info=node('span',`${unit.name} · ${unit.hp}/${unit.maxHp} HP${unit.hp===0?' · defeated':''}${s.actor?.id===unit.id?' · acting':''}`,b);
        node('small',unit.baseId?`${unit.baseId} · ${unit.instanceId}`:'Fixed local training identity',info);
        if(side==='ally')node('small',unit.kind?'Exact local 3D model':unit.portrait?'Original portrait fallback · exact model missing':'Text fallback · exact model missing',info).className=unit.kind?'':'fallback';
        node('small',`Protection ${unit.shield}/${unit.maxShield} · ${unit.statsNotice}`,info);
        const hp=node('progress',null,group);hp.max=unit.maxHp;hp.value=unit.hp;hp.setAttribute('aria-label',`${unit.name} training health`);
      }
    }
    if(s.phase==='result'){
      node('p','Local training outcome only. No native campaign win, reward, star, quest, energy or account change is submitted.');
      button('Return to roster',()=>{session.returnToSelection();messageText='';render();});button('Return to owner',leave);
    }
    const display=node('details');node('summary','Camera and local action log',display);
    button(sceneEnabled?'Use DOM only':'Enable 3D',()=>{sceneEnabled=!sceneEnabled;render();},display);button('Reset camera',()=>scene?.reset(),display);
    node('p','Drag / scroll the 3D stage, or focus it and use arrows, +/− and Home. Reduced motion uses static poses. Manual target buttons remain available for every exact model or portrait fallback.',display);
    const log=node('ol',null,display);for(const text of s.log)node('li',text,log);
  }
  function render(focus){
    if(disposed)return;const s=session.snapshot();syncScene(s);panel.replaceChildren();
    const message=node('p',messageText);message.setAttribute('role','alert');message.className='alert';
    if(s.phase==='selection')selection();else battle(s);
    if(focus)[...panel.querySelectorAll('button')].find(b=>b.textContent===focus&&!b.disabled)?.focus();
  }
  function rosterUpdated(previousAccountId){
    const current=roster.snapshot(),s=session.snapshot();
    const removed=s.allies.some(u=>!current.projection?.units.some(v=>v.instanceId===u.instanceId&&v.baseId===u.baseId));
    if(previousAccountId!==current.accountId || removed){session.close();session=new OwnedPracticeSession();stopScene();detailUnit=null;query='';missionId='';messageText=previousAccountId!==current.accountId?'Account changed. Local squad and practice were cleared.':'Owned roster changed. Local practice was cleared.';}
    else if(s.phase!=='selection' && current.revision!==s.rosterRevision)messageText='New roster revision received. This local practice keeps its frozen original inputs; return to roster to apply updates.';
    render();
  }
  function unmount(){if(disposed)return;disposed=true;stopScene();session.close();root.replaceChildren();}
  function leave(){unmount();onReturn();}
  render();
  return Object.freeze({unmount,rosterUpdated,isRoster:true,
    snapshot:()=>({...session.snapshot(),roster:roster.snapshot(),selectedNativeMission:missionId||null}),
    diagnostics:()=>scene?.diagnostics()??lastDiagnostics,
    setVisible(value){ownerVisible=Boolean(value);viewport.hidden=!ownerVisible;scene?.setVisible(value);}});
}
