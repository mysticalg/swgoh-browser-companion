import {createAccountSocialClient} from './account-social-client.js';
import './cantina-social.css';
import {isCantinaGuildLeader} from './cantina-guild-identity.js';

export function guildCaption(account){return account.guild||((account.guildKnown===true)?'No guild':'Guild not loaded');}
export function updateCantinaIdentity(label,account){
 const identity=label.querySelector('.cantinaidentity');if(!identity)return;
 const name=identity.querySelector('strong'),detail=identity.querySelector('small');
 if(name&&name.textContent!==account.name)name.textContent=account.name;
 let nameRow=identity.querySelector('.cantinanamerow');if(!nameRow&&name){nameRow=label.ownerDocument.createElement('span');nameRow.className='cantinanamerow';name.before(nameRow);nameRow.append(name);}
 const leader=isCantinaGuildLeader(account);let badge=identity.querySelector('.cantinaguildleader');
 if(leader&&!badge){badge=label.ownerDocument.createElement('span');badge.className='cantinaguildleader';badge.title='Guild leader';badge.setAttribute('role','img');badge.setAttribute('aria-label','Guild leader');const icon=label.ownerDocument.createElement('img');icon.src=new URL('./assets/icons/icon_guild_raid_points.webp',import.meta.url).href;icon.alt='';icon.width=14;icon.height=14;badge.append(icon);nameRow?.append(badge);}else if(!leader&&badge)badge.remove();
 const inspect=label.querySelector('.cantinainspect');if(inspect){const caption=`Inspect ${account.name}${leader?' · Guild leader':''}`;inspect.setAttribute('aria-label',caption);inspect.title=caption;}
 let guild=identity.querySelector('.cantinaguild');if(!guild){guild=label.ownerDocument.createElement('span');guild.className='cantinaguild';}if(nameRow&&nameRow.nextSibling!==guild)nameRow.after(guild);
 const guildName=guildCaption(account);if(guild.textContent!==guildName)guild.textContent=guildName;guild.title=guildName;
 if(detail)detail.textContent=`Level ${account.level||'—'} · GP ${Number(account.highestGalacticPower||0).toLocaleString('en-GB')}`;
}

export function mountCantinaSocial({doc=document,win=window,client=createAccountSocialClient()}={}){
 let accounts=[],latest={},pending=false,target='',kind='ally';
 const dialog=doc.createElement('dialog');dialog.id='cantina-social';dialog.setAttribute('aria-label','Cantina allies and guilds');doc.body.append(dialog);
 const node=(tag,text)=>{const result=doc.createElement(tag);if(text!==undefined)result.textContent=text;return result;};
 function render(){
  const peer=accounts.find(row=>String(row.allyCode)===target);if(!peer)return;
  dialog.replaceChildren();const heading=node('h3',kind==='ally'?'Make accounts allies':`Join ${peer.name}’s guild`),close=node('button','Close');close.type='button';close.className='socialclose';close.onclick=()=>dialog.close();
  const peerText=node('p',`${peer.name} · ${guildCaption(peer)}`),label=node('label','From account'),select=node('select');select.setAttribute('aria-label','Acting account');
  for(const account of accounts.filter(row=>String(row.allyCode)!==target)){const option=node('option',`${account.name} · ${guildCaption(account)}`);option.value=String(account.allyCode);select.append(option);}
  const active=String(latest.profile?.allyCode||'');if([...select.options].some(row=>row.value===active))select.value=active;label.append(select);
  const note=node('p',kind==='ally'?'Send an ally request and accept it on the other saved account.':'After checking entry requirements and space, this account leaves its current guild and joins the chosen guild. Approval-based guilds receive a join request. Guild leaders must transfer leadership first.'),notice=node('p',''),button=node('button',kind==='ally'?'Make allies':'Join / request membership');notice.role='status';notice.setAttribute('aria-live','polite');
  button.type='button';button.disabled=pending||!select.value||Boolean(latest.busy)||(kind==='guild'&&!peer.guild);select.disabled=pending;
  button.onclick=async()=>{
   if(pending)return;const source=select.value;pending=true;button.disabled=true;select.disabled=true;notice.textContent=kind==='ally'?'Connecting the two accounts…':'Checking guild requirements…';
   try{const result=kind==='ally'?await client.makeAllies(source,target):await client.run(source,'social.joinGuild',{targetAllyCode:target});notice.textContent=kind==='ally'?(result.status==='allied'?'Both accounts are now allies.':'Ally request sent; check the other account’s inbox to accept it.'):(result.status==='joined'?`Joined ${result.guild}.`:result.status==='already-member'?`Already a member of ${result.guild}.`:`Join request sent to ${result.guild}.`);win.dispatchEvent(new CustomEvent('swgoh:social-updated'));}
   catch(error){notice.textContent=error.message||'The account change could not be confirmed.';}
   finally{pending=false;select.disabled=false;button.disabled=!select.value||(kind==='guild'&&!peer.guild);}
  };
  if(latest.busy)notice.textContent='Wait for the current account activity to finish before making changes.';
  dialog.append(close,heading,peerText,label,note,button,notice);
 }
 const onAccounts=event=>{accounts=event.detail?.accounts||[];};
 const onStatus=event=>{latest=event.detail?.status||{};};
 const onOpen=event=>{if(pending)return;target=String(event.detail?.allyCode||'');kind=event.detail?.kind==='guild'?'guild':'ally';if(!accounts.some(row=>String(row.allyCode)===target))return;render();if(!dialog.open)dialog.showModal();};
 win.addEventListener('swgoh:alt-roster',onAccounts);win.addEventListener('swgoh:resource-status',onStatus);win.addEventListener('swgoh:cantina-social',onOpen);
 return {dialog,dispose(){win.removeEventListener('swgoh:alt-roster',onAccounts);win.removeEventListener('swgoh:resource-status',onStatus);win.removeEventListener('swgoh:cantina-social',onOpen);dialog.remove();}};
}
