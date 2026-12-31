import {createAccountSocialClient} from './account-social-client.js';
import './guild-management.css';

export function createGuildManagement({doc=document,win=window,client=createAccountSocialClient(),confirm=message=>win.confirm(message)}={}){
 const cache=new Map(),pending=new Set(),queued=new Map(),messages=new Map(),drafts=new Map(),blocked=new Set(),twMessages=new Map();let current=null,host=null,latestStatus=null,latestScope=null;
 const node=(tag,text,cls)=>{const e=doc.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
 const button=(text,fn)=>{const b=node('button',text);b.type='button';b.onclick=fn;return b;};
 function twAvailability(profile){
  const code=String(profile?.allyCode||'');
  if(!/^\d{9}$/.test(code)||!latestScope||latestScope.all||latestScope.code!==code)return 'Select one saved account and load its current account details.';
  if(!latestStatus||typeof latestStatus.busy!=='boolean')return 'Wait for the companion account status.';
  if(pending.size||latestStatus.busy||latestStatus.maintenance?.requested)return 'Wait for the current account activity to finish.';
  if(!Number.isInteger(profile?.level))return 'Refresh this account to confirm its player level.';
  if(profile.level<65)return 'Territory Wars unlocks at player level 65.';
  const inGuild=Object.hasOwn(profile,'guildId')?Boolean(profile.guildId):Boolean(cache.get(code)?.inGuild);
  if(!inGuild)return 'Refresh this account to confirm its guild membership.';
  return '';
 }
 function syncTwControls(){
  const join=host?.querySelector('.guildtwjoin'),availability=host?.querySelector('.guildtwavailability');
  if(join)join.disabled=Boolean(twAvailability(current));
  if(availability)availability.textContent=twAvailability(current)||'Checks the current signup window, then joins if it is open.';
 }
 win.addEventListener('swgoh:resource-status',event=>{
  const detail=event.detail||{};latestStatus=detail.status||null;
  latestScope={all:Boolean(detail.all),code:String(Object.hasOwn(detail,'accountCode')?detail.accountCode:detail.selectedProfile?.allyCode||'')};syncTwControls();
 });
 async function joinTerritoryWar(code){
  if(String(current?.allyCode)!==code||twAvailability(current))return;
  pending.add(code);twMessages.set(code,'Checking this account’s current Territory War signup…');render(current,host);
  try{
   const result=await client.run(code,'territory.tw-enroll',{}),rows=result.results||[];
   twMessages.set(code,rows.map(row=>row.status==='joined'?'Joined the Territory War.':row.status==='already joined'?'Already joined the Territory War.':row.reason||'Territory War signup was not confirmed.').join(' ')||'No open Territory War signup was returned for this account.');
  }catch(error){twMessages.set(code,error.message||'Territory War signup could not be confirmed. Check the account before trying again.');}
  finally{pending.delete(code);render(current,host);}
 }
 async function run(code,action,payload){
  if(pending.has(code))return;pending.add(code);messages.set(code,'Checking the current account and guild…');render(current,host);
  const onQueued=row=>{
   const previous=queued.get(code);queued.set(code,row);
   if(previous?.id===row.id&&previous.status===row.status)return;
   if(row.status==='queued')messages.set(code,action==='guild.view'?'Queued: fresh guild details will load at the next safe account planning point.':'Queued: this guild change applies after the current run finishes.');
   if(row.status==='running')messages.set(code,action==='guild.view'?'Loading fresh guild details for this account…':'Applying the queued guild change and checking its result…');
   render(current,host);
  };
  const onSnapshot=result=>{if(result.management?.readOnlyCached!==true)return;cache.set(code,result.management);render(current,host);};
  try{const result=await client.run(code,action,payload,{onQueued,onSnapshot});if(!result.management)throw Error('Guild management was not returned. Refresh before making another change.');cache.set(code,result.management);if(!result.management.readOnlyCached&&!result.management.commandReconciliationRequired)blocked.delete(code);if(action==='guild.manage'&&payload.action==='settings')drafts.delete(code);messages.set(code,result.management.commandReconciliationRequired?'Guild details loaded. An earlier guild change is still unconfirmed; further changes remain blocked.':action==='guild.view'?'Guild management loaded.':'Guild change confirmed.');if(action==='guild.manage')win.dispatchEvent(new CustomEvent('swgoh:social-updated'));}
  catch(error){if(action==='guild.manage'&&!error.cancelled)blocked.add(code);messages.set(code,(error.message||'Guild management could not be confirmed.')+(action==='guild.manage'?' Your settings draft is preserved.'+(error.cancelled?'':' Refresh guild management before another change.'):''));}
  finally{pending.delete(code);queued.delete(code);render(current,host);}
 }
 async function cancelQueued(code,id){
  const row=queued.get(code);if(!client.cancelGuild||row?.id!==id||row.status!=='queued')return;
  try{const cancelled=await client.cancelGuild(code,id);queued.set(code,cancelled);messages.set(code,'Queued guild command cancelled. The active account run continues.');}
  catch(error){messages.set(code,error.message||'This command could not be cancelled. Wait for its result.');}
  render(current,host);
 }
 function render(profile,container){
  current=profile;host=container;if(!host)return;host.querySelector('.guildmanagement')?.remove();
  const code=String(profile?.allyCode||'');if(!code||code==='0')return;
  const panel=node('section',undefined,'guildmanagement'),heading=node('h3','Guild management');panel.append(heading);host.append(panel);
  const busy=pending.has(code),refresh=button(cache.has(code)?'Refresh guild management':'Load guild management',()=>run(code,'guild.view',{}));refresh.disabled=busy;panel.append(refresh);
  const message=node('p',messages.get(code)||'Manage this account’s guild, members, invitations and raids.');message.setAttribute('role','status');panel.append(message);
  const command=queued.get(code);let cancelButton=null;if(command?.status==='queued'&&client.cancelGuild){cancelButton=button('Cancel queued guild command',()=>cancelQueued(code,command.id));panel.append(cancelButton);}
  const tw=node('section',undefined,'guildterritorywar');tw.append(node('h4','Territory War'),node('p',`For ${profile.name||code} only.`, 'guildtwscope'));
  const join=button('Join open Territory War',()=>joinTerritoryWar(code));join.className='guildtwjoin';join.title=`Join the open Territory War as ${profile.name||code}`;join.disabled=Boolean(twAvailability(profile));
  const availability=node('small',twAvailability(profile)||'Checks the current signup window, then joins if it is open.','guildtwavailability'),twMessage=node('p',twMessages.get(code)||'Signup uses this account only.');twMessage.className='guildtwresult';twMessage.setAttribute('role','status');tw.append(join,availability,twMessage);panel.append(tw);
  const value=cache.get(code);if(!value)return;if(!value.inGuild){panel.append(node('p','This account is not in a guild. Use a Cantina character’s Guild shortcut to join.'));return;}
  if(value.readOnlyCached)panel.append(node('p',`Cached guild details${value.checkedAt?' · last checked '+new Date(value.checkedAt*1000).toLocaleString():''}. Read only while the fresh account check is queued.`, 'guildcachednotice'));
  panel.append(node('p',`${value.name} · ${value.memberRole} · ${value.memberCount??'—'} / ${value.memberMax??'—'} members`));
  const canEdit=value.canEdit&&!value.readOnlyCached&&!value.commandReconciliationRequired;
  const change=(action,options={},warning='')=>{if(busy||blocked.has(code)||!canEdit)return;if(warning&&!confirm(warning))return;return run(code,'guild.manage',{action,guildId:value.id,actorCode:code,...options});};
  if(!canEdit&&!value.readOnlyCached)panel.append(node('p',value.commandReconciliationRequired?'Guild changes remain blocked until the earlier result is confirmed.':'Guild leader controls are available to the current leader account.'));
  if(canEdit){
   if(!drafts.has(code)||drafts.get(code).guildId!==value.id)drafts.set(code,{guildId:value.id,name:value.name||'',description:value.description||'',levelRequirement:value.levelRequirement??'',enrollmentStatus:value.enrollmentStatus});const draft=drafts.get(code);
   const form=node('form');form.className='guildmanagementsettings';
   const titleLabel=node('label','Guild title'),name=node('input');name.name='name';name.required=true;name.maxLength=40;name.value=draft.name;titleLabel.append(name);
   const descriptionLabel=node('label','Description'),description=node('textarea');description.name='description';description.rows=3;description.maxLength=500;description.value=draft.description;descriptionLabel.append(description);
   const levelLabel=node('label','Entry level requirement'),level=node('input');level.name='levelRequirement';level.setAttribute('aria-label','Entry level requirement');level.type='number';level.min='1';level.max='95';level.step='1';level.required=true;level.value=String(draft.levelRequirement);levelLabel.append(level);
   const label=node('label','Recruitment '),select=node('select');select.name='enrollmentStatus';select.setAttribute('aria-label','Guild recruitment');
   for(const [key,title] of [[1,'Open'],[2,'By request / invitation'],[3,'Closed']]){const option=node('option',title);option.value=key;select.append(option);}select.value=draft.enrollmentStatus;label.append(select);form.append(titleLabel,descriptionLabel,levelLabel,label);
   const remember=()=>drafts.set(code,{guildId:value.id,name:name.value,description:description.value,levelRequirement:level.value,enrollmentStatus:Number(select.value)});form.addEventListener('input',remember);form.addEventListener('change',remember);
   const save=node('button','Save guild settings');save.type='submit';form.append(save);form.onsubmit=e=>{e.preventDefault();remember();change('settings',{settings:{name:name.value,description:description.value,levelRequirement:Number(level.value),enrollmentStatus:Number(select.value)}});};panel.append(form);
  }
  const roster=node('details');roster.open=true;roster.append(node('summary',`Members (${value.members.length})`));const list=node('div',undefined,'guildmemberlist');roster.append(list);panel.append(roster);
  if(value.memberDetailsUnavailable)roster.insertBefore(node('p',`${value.memberDetailsUnavailable} member profiles could not be loaded. Refresh guild management to check again.`),list);
  for(const member of value.members){const row=node('div',undefined,'guildmember'),identity=node('span',`${member.name||'Name unavailable'}${member.isSelf?' (this account)':''} · ${member.role} · Level ${Number.isInteger(member.level)&&member.level>0?member.level:'—'}`);row.append(identity);
   if(canEdit&&!member.isSelf&&[2,3].includes(member.memberLevel)){
    if(member.memberLevel===2)row.append(button('Promote to officer',()=>change('promote',{playerId:member.playerId})));
    if(member.memberLevel===3){row.append(button('Demote',()=>change('demote',{playerId:member.playerId})));row.append(button('Transfer leadership',()=>change('transfer',{playerId:member.playerId},`Transfer leadership of ${value.name} to ${member.name}? You will lose leader controls.`)));}
    row.append(button('Remove',()=>change('remove',{playerId:member.playerId},`Remove ${member.name} from ${value.name}?`)));
   }list.append(row);
  }
  if(canEdit){
   const requests=node('details');requests.append(node('summary',`Join requests (${value.applications.length}) · invitations (${value.invitations.length})`));
   for(const [rows,actions] of [[value.applications,[['accept','Accept'],['reject','Reject']]],[value.invitations,[['revoke','Revoke invitation']]]])for(const entry of rows){const row=node('div',undefined,'guildmember');row.append(node('span',`${entry.name} · Level ${entry.level??'—'}`));for(const [action,title] of actions)row.append(button(title,()=>change(action,{playerId:entry.playerId})));requests.append(row);}
   const invite=node('form'),input=node('input');input.placeholder='123-456-789';input.setAttribute('aria-label','Invite ally code');input.required=true;input.pattern='[0-9]{3}-?[0-9]{3}-?[0-9]{3}';const submit=node('button','Invite player');submit.type='submit';invite.append(input,submit);invite.onsubmit=e=>{e.preventDefault();change('invite',{allyCode:input.value});};requests.append(invite);panel.append(requests);
   const raids=node('details');raids.append(node('summary','Raid launch and schedule'));
   if(!value.raidConfigs.length)raids.append(node('p','No launch configuration was returned for this guild. Configure a raid tier in the game, then refresh.'));
   else{
    const select=node('select');select.setAttribute('aria-label','Configured raid tier');for(const config of value.raidConfigs){const option=node('option',`${config.raidId}${config.tier?' · '+config.tier:''}`);option.value=config.key;select.append(option);}raids.append(select);
    const form=node('form'),auto=node('input'),immediate=node('input'),time=node('select');auto.type=immediate.type='checkbox';time.setAttribute('aria-label','Raid launch time UTC');
    for(let hour=0;hour<24;hour++){const option=node('option',`${String(hour).padStart(2,'0')}:00 UTC`);option.value=hour*3600;time.append(option);}
    for(const [input,text] of [[auto,'Automatically launch when ready'],[immediate,'Launch immediately when ready']]){const label=node('label',text);label.prepend(input);form.append(label);}form.append(time);
    const populate=()=>{const config=value.raidConfigs.find(row=>row.key===select.value);auto.checked=config.autoLaunch;immediate.checked=config.immediate;time.value=String(config.scheduledUtcOffsetSeconds||0);time.disabled=immediate.checked;};select.onchange=populate;immediate.onchange=()=>time.disabled=immediate.checked;populate();
    const save=node('button','Save raid schedule');save.type='submit';form.append(save);form.onsubmit=e=>{e.preventDefault();change('raid.schedule',{configKey:select.value,enabled:auto.checked,immediate:immediate.checked,scheduledUtcOffsetSeconds:Number(time.value)});};raids.append(form,button('Launch raid now',()=>change('raid.launch',{configKey:select.value},'Launch this configured raid now? This uses the guild’s raid tickets.')));
   }
   for(const raid of value.raids){const row=node('div',undefined,'guildmember');row.append(node('span',`${raid.raidId} · ${({1:'In progress',2:'Tallying',3:'Complete',4:'Expired',5:'Completing'})[raid.state]||'Unknown'}`));if(raid.state===1)row.append(button('Cancel raid',()=>change('raid.cancel',{raidId:raid.raidId,instanceId:raid.instanceId},'Cancel this active raid? Spent tickets may not be returned.')));raids.append(row);}panel.append(raids);
  }
  if(busy||blocked.has(code))for(const control of panel.querySelectorAll('button,input,select,textarea'))if(control!==cancelButton&&(control!==refresh&&control!==join||busy))control.disabled=true;
 }
 return {render};
}
