import {combinedCantinaPlayers,cantinaPlayerSummary,cantinaEventGroups,eventPlayerProgress,nativeEventTitle} from './cantina-dashboard-data.js';
import {eventTableView} from './cantina-event-data.js';
import {gameIcon,unitIcon,unitName} from './game-icons.js';
import {cantinaEventArt,cantinaEventSprite} from './cantina-event-art.js';
import {privateText} from './privacy-mode.js';

const icons={'1':'icon_guild_raid_points','2':'icon_territory_credit','3':'icon_guild_raid_points','4':'icon_currency_arena','5':'icon_pvp_credit','6':'icon_dailybox','7':'icon_currency_eralevels','8':'icon_overcharge_point','9':'icon_energy_pve','10':'events_icon_tournament_generic','11':'icon_energy_pathofconquest','12':'icon_scavenger'};
const amount=value=>typeof value==='number'&&Number.isFinite(value)?value.toLocaleString('en-GB'):'—';
const time=value=>value?new Date(value*1000).toLocaleString():'Not checked';
const list=value=>Array.isArray(value)?value:[];

export function updateCantinaCountdowns(root,now=Date.now()){
 for(const node of root.querySelectorAll('[data-ce-deadline]')){
  const left=Math.max(0,Math.ceil((Number(node.dataset.ceDeadline)*1000-now)/1000));
  const days=Math.floor(left/86400),hours=Math.floor(left%86400/3600),minutes=Math.floor(left%3600/60),seconds=left%60;
  node.textContent=left===0?'Refresh phase status':`${days?days+'d ':''}${hours}h ${minutes}m ${seconds}s`;
 }
}

/** Render only supplied native snapshots and explicitly labelled activity history. */
export function renderCantinaDashboard(dialog,{catalogue,view,store,dashboard,status,onClose,onOpen,onChange,onInspect,onRefresh,refreshing=false,note='',renderRecord}={}){
 const doc=dialog.ownerDocument;
 const el=(tag,text,className)=>{const n=doc.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;};
 const button=(text,click,classes='',iconKey)=>{const n=el('button',text,classes);n.type='button';n.onclick=click;const image=iconKey&&icon(iconKey,'ce-button-icon');if(image)n.prepend(image);return n;};
 const badge=(value,tone='unknown')=>{const n=el('span',value,'ce-badge ce-'+tone);if(tone==='complete')n.prepend(cantinaEventSprite('complete'));return n;};
 const icon=(key,classes='')=>{const n=gameIcon(key);if(n)n.className='ce-icon '+classes;return n;};
 const portrait=player=>{const selected=player.portraitId&&gameIcon('playerportrait:'+player.portraitId),image=selected||(player.fallbackDefinition&&unitIcon(player.fallbackDefinition));if(image){image.className='ce-portrait';image.alt=privateText(player.name);if(!selected)image.title='Owned character portrait';return image;}const n=el('span',player.name?.slice(0,1)?.toUpperCase()||'?','ce-avatar-fallback');n.setAttribute('aria-hidden','true');return n;};
 const identity=player=>{const n=el('div',undefined,'ce-player');n.append(portrait(player));const text=el('div',undefined,'ce-player-name');text.append(el('strong',privateText(player.name)));const title=player.title&&!player.title.startsWith('PLAYERTITLE_')?player.title:'';const small=[player.level?`Level ${player.level}`:'',title||player.role,player.saved?'Saved alt':'Guild member'].filter(Boolean);text.append(el('small',privateText(small.join(' · '))));n.append(text);return n;};
 const deadline=(end,label)=>{const n=el('span',undefined,'ce-countdown');if(label)n.append(el('small',label));const value=el('b');value.dataset.ceDeadline=String(end);n.append(value);return n;};
 const station=catalogue.stations.find(s=>s.id===view.tableId),tableId=station?.id;
 const allPlayers=combinedCantinaPlayers(dashboard,{includeGuild:view.includeGuild!==false});
 const records=tableId?eventTableView(store,tableId):null;
 const saved=allPlayers.filter(p=>p.saved),guildCount=list(dashboard.guilds).reduce((s,g)=>s+list(g.members).length,0);
 const panel=el('div',undefined,'ce-page');dialog.replaceChildren(panel);
 const header=el('header',undefined,'ce-header'),heading=el('div',undefined,'ce-heading'),headingIcon=icon(icons[tableId]||'icon_dailybox','ce-heading-icon');
 if(headingIcon)heading.append(headingIcon);const headings=el('div');headings.append(el('h2',station?.title||'Cantina event tables'));
 const latest=Math.max(0,...allPlayers.map(p=>p.syncedAt||p.serverTime||0));
 headings.append(el('p',`${saved.length} saved alts${guildCount?' · '+guildCount+' guild members':''} · Checked ${time(latest)}`,'ce-subtitle'));heading.append(headings);
 header.append(heading,button('Close',onClose,'ce-close'));panel.append(header);
 const nav=el('nav',undefined,'ce-nav');nav.setAttribute('aria-label','Event table navigation');
 if(station)nav.append(button('All event tables',()=>onOpen(null),'ce-secondary','events_icon_tournament_generic'));
 if(view.code||view.eventId)nav.append(button(view.code?'Back to players':'Back to events',()=>onChange(view.code?{code:null}:{eventId:null}),'ce-secondary'));
 const refresh=button(refreshing?'Refreshing…':'Refresh overview',onRefresh,'ce-refresh');refresh.disabled=refreshing||Boolean(status?.busy);nav.append(refresh);panel.append(nav);
 if(note)panel.append(el('p',note,'ce-notice'));
 const account=view.code?allPlayers.find(p=>p.key===view.code||p.allyCode===view.code):null;
 if(account){
  const top=el('section',undefined,'ce-detail-heading');top.append(identity(account));
  if(account.saved)top.append(button('Inspect account',()=>onInspect(account.allyCode)));panel.append(top);
  const summary=cantinaPlayerSummary(account,tableId,{arenaMode:view.arenaMode});
  renderMetrics(summary.metrics,panel);
  if(summary.phase){const phase=el('div',undefined,'ce-phase-card');phase.append(badge(summary.phase.phase||'Current phase','active'));if(summary.detail)phase.append(el('strong',summary.detail));if(summary.phase.endsAt)phase.append(deadline(summary.phase.endsAt,'Phase ends in'));panel.append(phase);}
  if(tableId==='8'&&account.era){const list=el('ul',undefined,'ce-upgrade-list');for(const unit of account.era.upgradePreview||[]){list.append(el('li',`${unitName(unit.base)} · Era level ${unit.level} · ${unit.available?'Upgrade available':unit.shortfalls?.map(s=>`${s.name}: ${s.owned}/${s.required}`).join(', ')||unit.reason}`));}panel.append(list);
   if(account.era.overcharge?.units?.length){panel.append(el('h3','Overcharge allocations'));const allocations=el('ul',undefined,'ce-upgrade-list');for(const unit of account.era.overcharge.units)allocations.append(el('li',`${unitName(unit.base)}${unit.loaned?' · Loaned':''} · ${unit.applied}/${unit.allowance} points applied · ${unit.unallocated} unallocated`));panel.append(allocations);}
  }
  const detailEvents=(account.events||[]).filter(e=>view.eventId?e.id===view.eventId:tableId==='10'||tableId==='8'&&/marquee/i.test(e.id));
  for(const event of detailEvents)panel.append(eventResult(event));
  if(view.eventId&&!detailEvents.length)panel.append(el('p','This event was not returned for this account in its latest overview.','ce-notice'));
  const history=records?.records.filter(r=>r.code===account.allyCode)||[];
  if(history.length){panel.append(el('h3','Recent recorded activity'));for(const record of history.slice(0,8))panel.append(renderRecord(record));}
  else panel.append(el('p','This account has no saved result history for this table yet.','ce-subtitle'));
  panel.append(el('p',`Account checked ${time(account.syncedAt||account.serverTime)}`,'ce-footnote'));updateCantinaCountdowns(dialog);return;
 }
 if(!station){
  const grid=el('div',undefined,'ce-stations');for(const s of catalogue.stations.filter(s=>!view.choices||view.choices.includes(s.id))){
   const b=button('',()=>onOpen(s.id),'ce-station'),image=icon(icons[s.id]||'icon_dailybox');if(image)b.append(image);b.append(el('strong',s.title));
   const observed=eventTableView(store,s.id);b.append(el('small',`${saved.length} alts · ${observed.playedAccounts.length} with recorded participation`));grid.append(b);
  }panel.append(grid);return;
 }
 const filters=el('div',undefined,'ce-filters');
 const guildLabel=el('label'),guildToggle=doc.createElement('input');guildToggle.type='checkbox';guildToggle.checked=view.includeGuild!==false;guildToggle.onchange=()=>onChange({includeGuild:guildToggle.checked});guildLabel.append(guildToggle,doc.createTextNode('Include guild members'));filters.append(guildLabel);
 const playedLabel=el('label'),playedToggle=doc.createElement('input');playedToggle.type='checkbox';playedToggle.checked=Boolean(view.playedOnly);playedToggle.onchange=()=>onChange({playedOnly:playedToggle.checked});playedLabel.append(playedToggle,doc.createTextNode('Only recorded participation'));filters.append(playedLabel);panel.append(filters);
 if(tableId==='4'){
  const tabs=el('div',undefined,'ce-tabs');tabs.setAttribute('aria-label','Arena modes');
  for(const [id,title] of [['era','Era Arena'],['fleet','Fleet Arena'],['grand','Grand Arena']]){const b=button(title,()=>onChange({arenaMode:id}),'',id==='fleet'?'icon_pvp_credit_ship':id==='grand'?'icon_championshippoints':'icon_currency_arena');b.setAttribute('aria-pressed',String((view.arenaMode||'era')===id));tabs.append(b);}panel.append(tabs);
 }
 if(tableId==='10'||tableId==='8'){
  if(tableId==='10'){
   const tabs=el('div',undefined,'ce-tabs');tabs.setAttribute('aria-label','Event categories');
   for(const [id,title] of [['solo','Solo events'],['challenges','Challenges'],['journeys','Journey guide'],['all','All events']]){
    const b=button(title,()=>onChange({eventCategory:id,eventId:null}),'',id==='challenges'?'challenge_skill':id==='journeys'?'icon_questreward_title':'events_icon_tournament_generic');b.setAttribute('aria-pressed',String((view.eventCategory||'solo')===id));tabs.append(b);
   }panel.append(tabs);
  }
  const groups=cantinaEventGroups(dashboard,{marqueeOnly:tableId==='8',category:tableId==='10'?view.eventCategory||'solo':'all'});
  if(groups.length){
   if(!view.eventId){const grid=el('div',undefined,'ce-events');for(const event of groups){const card=button('',()=>onChange({eventId:event.id}),'ce-event');card.dataset.eventId=event.id;
     card.append(eventMedia(event));
     const body=el('div',undefined,'ce-event-body');body.append(el('h3',event.title));if(event.endsAt&&event.endsAt<Date.now()/1000+365*86400)body.append(deadline(event.endsAt,'Event ends in'));
     const done=event.players.filter(p=>p.event.complete===true).length,rewards=event.players.filter(p=>p.event.rewardsComplete===true).length;
     const totals=el('div',undefined,'ce-event-progress');
     for(const [text,image] of [[`${done}/${saved.length} alts complete`,cantinaEventSprite('star')],[`${rewards}/${saved.length} rewards complete`,icon('icon_dailybox')]]){const line=el('span',text);if(image){image.classList.add('ce-progress-icon');line.prepend(image);}totals.append(line);}body.append(totals);
     const portraits=el('div',undefined,'ce-avatar-stack');for(const p of event.players.slice(0,8))portraits.append(portrait(p.account));body.append(portraits,el('span','View players, tiers and rewards','ce-event-enter'));card.append(body);grid.append(card);
    }panel.append(grid);
   }else{
    const event=groups.find(g=>g.id===view.eventId);if(event){panel.append(el('h3',event.title,'ce-event-title'));renderEventTable(event);}
   }
   if(tableId==='10'){updateCantinaCountdowns(dialog);return;}
  }else panel.append(el('p','Refresh overview to read current native events and tier progress for all saved alts.','ce-notice'));
 }
 renderPlayerTable();
 panel.append(el('p','Scores and completion come from native reads. Unavailable guild-member progress is left unreported.','ce-footnote'));
 updateCantinaCountdowns(dialog);

 function eventEmblem(event){
  const derived=event.image?.replace(/^tex\.events_/,'events_icon_').replace(/^tex\./,'');
  const hero=/ackbar/i.test(event.title)?'ADMIRALACKBAR':/tarkin/i.test(event.title)?'GRANDMOFFTARKIN':/mace windu/i.test(event.title)?'MACEWINDU':/hope at any cost|draven/i.test(event.title)?'GENERALDRAVEN':/merrick/i.test(event.title)?'GENERALMERRICK':null;
  return gameIcon(event.icon?.replace(/^tex\./,''))||gameIcon(derived)||gameIcon(event.marqueePortrait?.replace(/^tex\./,''))||(hero&&unitIcon(hero))||gameIcon(event.location===1?'challenge_skill':'events_icon_tournament_generic');
 }
 function eventMedia(event){
  const media=el('div',undefined,'ce-event-media'),artwork=cantinaEventArt(event.image),caption=el('div',undefined,'ce-event-media-caption'),emblem=eventEmblem(event);
  if(emblem){emblem.className='ce-event-emblem';emblem.alt='';caption.append(emblem);}
  caption.append(el('span',event.location===1?'Challenge':event.type===13?'Journey guide':event.type===3?'Fleet event':/marquee/i.test(event.id)?'Marquee':'Solo event'));
  function fallback(){
   artwork?.remove();media.dataset.artKind='fallback';
   const nativeIcon=eventEmblem(event);if(nativeIcon){nativeIcon.className='ce-event-art-fallback';nativeIcon.alt='';media.prepend(nativeIcon);}
  }
  if(artwork){media.dataset.artKind=artwork.dataset.artKind;artwork.className='ce-event-art';artwork.onerror=fallback;media.append(artwork);}else fallback();
  media.append(caption);return media;
 }
 function metricIcon(label){return /star|tier/i.test(label)?cantinaEventSprite('star'):/reward/i.test(label)?icon('icon_dailybox'):/score|rank|banner/i.test(label)?icon(icons[tableId]||'icon_championshippoints'):null;}
 function renderMetrics(metrics,parent){const dl=el('dl',undefined,'ce-metrics');for(const m of metrics){const title=el('dt',m.label),image=metricIcon(m.label);if(image){image.classList.add('ce-progress-icon');title.prepend(image);}dl.append(title,el('dd',amount(m.value)));}parent.append(dl);}
 function eventResult(event){const p=eventPlayerProgress(event),n=el('section',undefined,'ce-event-detail');n.append(el('h4',nativeEventTitle(event.title)),badge(p.state.label,p.state.tone),el('span',` · ${p.cleared??'—'}/${p.total??'—'} tiers at 3 stars · Rewards: `),badge(p.rewards.label,p.rewards.tone));
  if(event.reason)n.append(el('p',event.reason));for(const rule of event.requirements||[])n.append(el('p',typeof rule==='string'?rule:`${rule.tier||''}: ${Array.isArray(rule.requirements)?rule.requirements.join('; '):rule.requirement||rule.reason||''}`));
  const tiers=el('div',undefined,'ce-tier-list');for(const tier of event.tiers||[]){const t=el('span',tier.title,'ce-tier');if(tier.known){const stars=el('span',undefined,'ce-tier-stars'),count=Math.max(0,Math.min(3,Number(tier.stars)||0));stars.setAttribute('aria-label',`${count} of 3 stars`);for(let i=0;i<3;i++)stars.append(cantinaEventSprite(i<count?'star':'emptyStar'));t.append(stars);}else t.append(doc.createTextNode(' · Not checked'));t.title=tier.maximum?`${tier.used??'—'}/${tier.maximum} attempts used`:tier.complete?'Three-star completion':'Incomplete';tiers.append(t);}n.append(tiers);return n;
 }
 function renderEventTable(event){
  const wrap=el('div',undefined,'ce-table-scroll'),table=el('table',undefined,'ce-score-table');table.setAttribute('aria-label',event.title+' player rewards');
  const head=el('thead'),tr=el('tr');for(const label of ['Player','Score / progress','Event','Rewards','Details'])tr.append(el('th',label));head.append(tr);table.append(head);const body=el('tbody');
  for(const player of allPlayers){const known=event.players.find(p=>p.account.allyCode===player.allyCode&&player.saved)?.event,p=eventPlayerProgress(known);
   const row=el('tr'),who=el('td'),progress=el('td',p.total===null?'Not shared':`${p.stars} stars · ${p.cleared}/${p.total} tiers`);who.append(identity(player));if(p.total!==null){const star=cantinaEventSprite('star');star.classList.add('ce-progress-icon');progress.prepend(star);}row.append(who,progress);
   for(const value of [p.state,p.rewards]){const td=el('td');td.append(badge(value.label,value.tone));row.append(td);}
   const td=el('td');if(player.saved)td.append(button('Details',()=>onChange({code:player.key}),'ce-small-button'));else td.append(el('small','Individual event progress is not shared'));row.append(td);body.append(row);
  }table.append(body);wrap.append(table);panel.append(wrap);
 }
 function renderPlayerTable(){
  const summaries=allPlayers.map(player=>({player,summary:cantinaPlayerSummary(player,tableId,{arenaMode:view.arenaMode})}));
  for(const entry of summaries)if(!entry.summary.metrics.length&&entry.player.saved){const historical=records?.accounts.find(a=>a.code===entry.player.allyCode),latest=historical?.activities.findLast(a=>a.metrics.length);if(latest){entry.summary.metrics=latest.metrics.slice(-4).map(m=>({label:m.name,value:m.value,key:m.key}));entry.summary.state={label:historical.status,tone:historical.confirmed?'complete':'incomplete'};}}
  const scored=summaries.filter(e=>typeof e.summary.score==='number'),max=Math.max(1,...scored.map(e=>e.summary.score));
  const rows=summaries.filter(e=>!view.playedOnly||(e.summary.score??0)>0||records?.playedAccounts.some(a=>a.code===e.player.allyCode));
  rows.sort((a,b)=>(b.summary.score??-1)-(a.summary.score??-1)||Number(b.player.saved)-Number(a.player.saved)||a.player.name.localeCompare(b.player.name));
  const labels=[...new Set(summaries.flatMap(e=>e.summary.metrics.map(m=>m.label)))].slice(0,5),wrap=el('div',undefined,'ce-table-scroll'),table=el('table',undefined,'ce-score-table');table.setAttribute('aria-label',(station.title||'Activity')+' combined accounts and guild');
  const head=el('thead'),tr=el('tr');for(const label of ['Player',...labels,view.arenaMode==='grand'?'Round / phase':'Status','Details'])tr.append(el('th',label));head.append(tr);table.append(head);const body=el('tbody');
  for(const {player,summary} of rows){const tr=el('tr');tr.dataset.playerKey=player.key;const who=el('td');who.append(identity(player));tr.append(who);
   for(const label of labels){const td=el('td',undefined,'ce-number'),m=summary.metrics.find(m=>m.label===label);td.append(el('strong',amount(m?.value)));if(m&&['Score','Daily score','Personal score'].includes(label)&&m.value!==null){const bar=el('span',undefined,'ce-score-bar');bar.style.setProperty('--score-width',`${Math.min(100,m.value/max*100)}%`);td.append(bar);}tr.append(td);}
   const state=el('td',undefined,'ce-state');state.append(badge(summary.state.label,summary.state.tone));if(summary.detail)state.append(el('small',summary.detail));if(summary.phase?.endsAt)state.append(deadline(summary.phase.endsAt,'Ends in'));tr.append(state);
   const details=el('td');details.append(button('Details',()=>onChange({code:player.key}),'ce-small-button'));tr.append(details);body.append(tr);
  }table.append(body);wrap.append(table);panel.append(wrap);if(!rows.length)panel.append(el('p','No players match the selected participation filter.','ce-notice'));
 }
}
