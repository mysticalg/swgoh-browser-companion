import catalogue from './assets/icons/catalogue.json';
import roster from './assets/roster/catalogue.json';
import playerPortraitCatalogue from './assets/player-portraits/catalogue.json';
const files=import.meta.glob('./assets/icons/*.webp',{eager:true,query:'?url',import:'default'});
const portraits=import.meta.glob('./assets/roster/*.webp',{eager:true,query:'?url',import:'default'});
const playerPortraits=import.meta.glob('./assets/player-portraits/*.webp',{eager:true,query:'?url',import:'default'});
const aliases={'credits':'goldcreditbar','crystals':'crystals','regular energy':'icon_energy_pve','fleet energy':'icon_energy_ship_pve','cantina energy':'icon_energy_cantina','mod energy':'icon_energy_mod','conquest energy':'icon_energy_pathofconquest','sim tickets':'grind_ticket','ally points':'icon_dailybox','ship building materials':'icon_ship_currency_lg','squad arena tokens':'icon_pvp_credit','fleet arena tokens':'icon_pvp_credit_ship','cantina tokens':'icon_force_pts','galactic war tokens':'icon_galactic_currency','shard shop currency':'icon_fragments','guild tokens':'icon_guild_raid_points','episode currency':'icon_currency_episode','conquest credits':'icon_currency_pathofconquest','championship currency':'icon_championshippoints','datacron currency':'icon_currency_datacron','raid currency mk i':'icon_guild_raid_points','raid currency mk ii':'icon_guild_raid_points','raid currency mk iii':'icon_guild_raid_points'};
Object.assign(aliases,{'episode xp':'icon_episode_xp','overcharge points':'icon_overcharge_point','ship challenge energy':'icon_energy_ship_pve','galactic conquest keycards':'events_icon_tournament_generic','episode keycards':'icon_episode_xp','guild bank currency':'icon_guild_raid_points','territory battle currency':'icon_territory_credit','territory battle currency ii':'icon_territory_geonosis_credit','territory battle currency iii':'icon_territory_iii_credit','season currency':'icon_seasons_currency','galactic bundle currency':'icon_galactic_bundle_currency','light side currency':'icon_light_currency','dark side currency':'icon_dark_currency','galactic challenge currency':'icon_currency_galacticchallenge','mod reroll currency':'icon_currency_modreroll','galactic legend event currency':'icon_currency_galacticlegends','era currency':'icon_currency_eralevels','era upgrade currency':'icon_currency_eralevels','arena currency':'icon_currency_arena'});
aliases['episode points']='icon_episode_xp';
const names=new Map(Object.entries(catalogue.names));for(const u of Object.values(roster.units))if(u.portrait)names.set(u.name.toLowerCase(),`portrait:${u.portrait}`);
export function gameIcon(texture){let src;if(texture?.startsWith('playerportrait:')){const definition=playerPortraitCatalogue.definitions[texture.slice(15)];if(definition?.available)src=playerPortraits[`./assets/player-portraits/${definition.texture}.webp`];}else if(texture?.startsWith('portrait:'))src=portraits[`./assets/roster/${texture.slice(9)}.webp`];else src=files[`./assets/icons/${catalogue.textures[texture]||texture+'.webp'}`];if(!src)return null;const image=document.createElement('img');image.src=src;image.alt='';image.className='gameicon';image.loading='eager';image.width=32;image.height=32;return image;}
export function iconForText(text,fallback){const clean=text.trim().toLowerCase().split(' × ')[0].replace(/ shards$/,'');return gameIcon(aliases[clean]||names.get(clean)||fallback);}
export function unitName(base){return roster.units[base]?.name||String(base||'Unknown unit');}
export function unitIcon(base){const unit=roster.units[base];return unit?.portrait?gameIcon(`portrait:${unit.portrait}`):null;}
export function rewardIcon(reward){
 const key=typeof reward.icon==='string'?reward.icon:typeof reward.iconId==='string'?reward.iconId:null,direct=key?gameIcon(key):null;if(direct)return direct;
 const base=String(reward.id||'').replace(/^unitshard_/,'').split(':')[0],unit=roster.units[base];
 if(unit?.portrait)return gameIcon(`portrait:${unit.portrait}`);
 return iconForText(String(reward.name||reward.id||'Unknown reward').replace(/\s*\([1-7][★*]\)\s*$/,''));
}
export function decorateGameIcons(){
 for(const selector of ['#wallet .accounttile>span','#accountenergy .energytile>span','#otherbalances .balancerow>span','#allygains li','#eventgains li','#inboxreader .inboxrewards li','#unlocklist li','#eventlist li','#freeclaimlist summary','#activities h3','#activities button','#freeclaims h3','#inboxsection summary'])for(const node of document.querySelectorAll(selector)){
  if(node.querySelector('.gameicon'))continue;const text=node.textContent;let fallback;
  if(selector.includes('eventlist'))fallback=/agi/i.test(text)?'challenge_agi':/ship building/i.test(text)?'challenge_shipupgrade':'icon_dailybox';
  if(node.matches('button,h3,summary'))fallback=/conquest/i.test(text)?'icon_energy_pathofconquest':/energy|farm/i.test(text)?'icon_energy_pve':/guild|raid/i.test(text)?'icon_guild_raid_points':/galactic war/i.test(text)?'icon_galactic_currency':'icon_dailybox';
  const image=iconForText(text.split(' · ')[0],fallback);if(image)node.prepend(image);
 }
}
