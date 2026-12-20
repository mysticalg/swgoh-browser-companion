// Display variants share a spoken name. Never fall back to an account or unit ID.
const aliases=new Map(Object.entries({
 'General Skywalker':'Anakin','General Kenobi':'Obi-Wan','Jedi Master Kenobi':'Obi-Wan',
 'Obi-Wan Kenobi (Old Ben)':'Ben','The Mandalorian':'Mando','The Mandalorian and Grogu':'Mando',
 'The Armorer':'Armorer','The Stranger':'Stranger','The Ronin':'Ronin',
 'General Syndulla':'Hera','Sith Eternal Emperor':'Palpatine','Grand Moff Tarkin':'Tarkin',
 'Grand Admiral Thrawn':'Thrawn','Grand Master Yoda':'Yoda','Hermit Yoda':'Yoda',
 'Boushh':'Leia','Queen Amidala':'Padmé','Skiff Guard':'Lando','Old Daka':'Daka',
 'C-3PO':'Threepio','R2-D2':'Artoo','0-0-0':'Triple-Zero','K-2SO':'Kay',
 'ARC Trooper':'Arc','Geonosian Brood Alpha':'Alpha','B1 Battle Droid':'B1',
 'B2 Super Battle Droid':'B2','Mercenary Guard Droid':'B1','IG-86 Sentinel Droid':'IG-86',
 'IG-100 MagnaGuard':'Magnaguard','KX Security Droid':'KX','Kylo Ren':'Kylo',
 'Imperial Probe Droid':'Probe','Clone Sergeant - Phase I':'Sergeant',
 'Coruscant Underworld Police':'Officer','First Order Officer':'Officer','First Order Executioner':'Executioner',
 'Rebel Officer Leia Organa':'Leia','Gamorrean Guard':'Guard','Jawa Engineer':'Jawa','Jawa Scavenger':'Jawa',
 'Ewok Elder':'Elder','Jabba the Hutt':'Jabba','Rotta the Hutt':'Rotta','Poggle the Lesser':'Poggle',
 'Plo Koon':'Plo','Sun Fac':'Sun Fac','Shaak Ti':'Shaak Ti','Cad Bane':'Bane',
 'Mon Mothma':'Mon','Ki-Adi-Mundi':'Ki-Adi','Jar Jar Binks':'Jar Jar','Darth Jar Jar':'Jar Jar',
 'The Third Sister':'Reva','Third Sister':'Reva','Second Sister':'Trilla',
 'Threepio & Chewie':'Threepio','Embo & Keibu':'Embo','Yoda & Chewie':'Yoda','Grogu & Anzellans':'Grogu',
 'IG-12 & Grogu':'Grogu','Mother Talzin':'Talzin','Chief Chirpa':'Chirpa','Chief Nebit':'Nebit',
 'Pirate King Hondo Ohnaka':'Hondo','Dark Trooper Moff Gideon':'Gideon','Edrio Two Tubes':'Two Tubes',
 'Gungan Boomadier':'Boomadier','Gungan Phalanx':'Phalanx','Geonosian Spy':'Spy','Geonosian Soldier':'Soldier',
 'Nightsister Acolyte':'Acolyte','Nightsister Initiate':'Initiate','Nightsister Spirit':'Spirit',
 'Nightsister Zombie':'Zombie','Tusken Chieftain':'Chief','Tusken Warrior':'Warrior','Tusken Raider':'Raider',
 'Tusken Shaman':'Shaman','Imperial Super Commando':'Commando','Sith Empire Trooper':'Trooper',
 'Hoth Rebel Scout':'Scout','Scarif Rebel Pathfinder':'Pathfinder','Hoth Rebel Soldier':'Soldier',
 'Jedi Knight Guardian':'Guardian','Jedi Consular':'Consular','Mob Enforcer':'Enforcer',
 'Sith Marauder':'Marauder','Sith Assassin':'Assassin'
}));
export function nickname(displayName){
 if(!displayName||displayName.includes('_')||/^[A-Z]{5,}$/.test(displayName))return '';
 const name=displayName.trim().split(' (')[0].split(',')[0],quoted=name.match(/"([^"]+)"/);
 if(quoted)return quoted[1];
 const alias=aliases.get(displayName)||aliases.get(name);
 if(alias)return alias;
 if(/\bChewbacca\b/.test(name))return 'Chewie';
 if(/\bVader\b/.test(name))return 'Vader';
 if(/\bPilot$/.test(name))return 'Pilot';
 if(/\bTrooper$/.test(name))return 'Trooper';
 if(/\bGuard$/.test(name))return 'Guard';
 if(/^(?:Grand Inquisitor|Great Mothers|Boss Nass|\w+ (?:Brother|Sister))$/.test(name))return name;
 const bare=name.replace(/^(?:Jedi Knight |Jedi Master |Supreme Leader |Resistance Hero |Veteran Smuggler |Stormtrooper |Young |Padawan |Master |Admiral |Captain |Colonel |Commander |Count |Darth |Director |Doctor |Emperor |General |Inquisitor |Lord |Major |Moff |Princess |Sergeant )/,'');
 return bare.split(' ')[0];
}

export function addressedLine(turn,listenerName){
 const {text,kind,voiceMode}=turn;
 const nick=nickname(listenerName);
 if(!nick||kind!=='original'||voiceMode!=='speech'||text.startsWith('['))return text;
 const normalized=s=>s.toLowerCase().replace(/[^\p{L}\p{N}'-]+/gu,' ').trim();
 if((' '+normalized(text)+' ').includes(' '+normalized(nick)+' '))return text;
 // Keep "I", proper names, and acronyms capitalized after the vocative.
 const first=text.match(/^[A-Za-z']+/)?.[0]||'';
 const lower=/^(A|All|An|And|Are|As|Ask|Another|Be|Because|Before|Bring|But|Can|Choose|Come|Could|Did|Do|Don't|Does|Every|Fear|Find|For|Get|Give|Go|Have|How|If|In|Is|It|Keep|Let|Listen|Look|Make|My|No|Now|One|Our|People|Put|Say|Show|Skip|So|Some|Start|Take|Tell|That|The|Then|There|They|This|To|Try|We|What|When|Where|Which|Who|Why|Will|With|Would|Yes|You|Your)$/;
 if(lower.test(first)||/^I\b/.test(text))return nick+', '+(lower.test(first)?text[0].toLowerCase()+text.slice(1):text);
 return text.replace(/^([^.!?]+)([.!?])/,(_,clause,end)=>clause+', '+nick+end);
}

