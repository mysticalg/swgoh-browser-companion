const nf=new Intl.NumberFormat('en-GB');
function el(tag,text){const e=document.createElement(tag);e.textContent=text;return e;}
export function renderGuild(data,request){
 const box=document.querySelector('#guildlist');box.replaceChildren();const guild=data.profile.guildActivities;
 if(!guild){box.append(el('p','Refresh your account to load guild activities.'));return;}
 box.append(el('p',guild.inGuild?guild.name:'No guild membership was returned.'));
 if(guild.inGuild&&!guild.raids.length)box.append(el('p','No active raid was returned by the game.'));
 for(const raid of guild.raids){const card=el('div','');card.className='warcard';card.append(el('h4',raid.id),el('p',`${raid.state} · ${nf.format(raid.personalPoints)} personal points · ${nf.format(raid.guildPoints)} guild points`));if(raid.endsAt)card.append(el('p',`Ends ${new Date(raid.endsAt*1000).toLocaleString()}`));const list=el('ul','');for(const t of raid.tiers)list.append(el('li',`${nf.format(t.points)} points: ${t.claimed?'Claimed':t.earned?'Ready to claim':'Not yet earned'}`));card.append(list);box.append(card);}
 const button=el('button',`Claim ${guild.claimable} earned raid rewards`);button.id='raidclaim';button.disabled=data.busy||!guild.claimable;button.onclick=()=>request('/api/action/guild.claim-raid-rewards');box.append(button);
 const result=data.actionResults?.['guild.claim-raid-rewards'];if(result){if(result.running)box.append(el('p','Claiming raid rewards…'));if(result.error)box.append(el('p',result.error));for(const r of result.results||[])box.append(el('p',`${r.activity}: ${r.status}`));for(const r of result.rewards||[])box.append(el('p',`${r.name} × ${nf.format(r.quantity)}`));}
}
