import { nativeCooldown, nativeTargetValid } from './native-rules.js';

export const OWNED_PRACTICE_NOTICE = 'Local roster practice. Original identities and supplied stats are inputs; damage, healing, meter order, enemy composition and action timing are reconstructed training rules. Native ability graphs are not executed. No energy, rewards, stars, quests or account progress.';
export const TRAINING_ACTIONS = Object.freeze([
  Object.freeze({ id: 'basic', name: 'Training attack', targetSide: 'enemy', cooldown: 0, description: 'Selected opponent; 100% practice attack input.' }),
  Object.freeze({ id: 'power', name: 'Training power strike', targetSide: 'enemy', cooldown: 3, description: 'Selected opponent; 155% practice attack input. Three acting-turn counter.' }),
  Object.freeze({ id: 'recover', name: 'Training recovery', targetSide: 'ally', cooldown: 3, description: 'Selected living teammate; recover 24% maximum HP. Three acting-turn counter.' }),
]);
const ENEMIES = {
  b1: { name:'B1 opening-practice droid', hp:370, power:80, speed:100, kind:'b1' },
  droideka: { name:'Droideka opening-practice opponent', hp:750, power:150, speed:85, kind:'droideka' },
  anakin: { name:'Anakin practice opponent', hp:1050, power:220, speed:150, kind:'anakin' },
  ahsoka: { name:'Ahsoka practice opponent', hp:880, power:185, speed:165, kind:'ahsoka' },
};
const WAVES = { light:[['b1','b1'],['b1','droideka']], dark:[['ahsoka'],['anakin','ahsoka']] };
const EXACT_MODELS = Object.freeze({ANAKINKNIGHT:'anakin',AHSOKATANO:'ahsoka',ASAJVENTRESS:'ventress',DROIDEKA:'droideka'});
export class OwnedPracticeSession {
  #state = this.#empty();
  #serial = 0;
  #empty() { return { phase:'selection', mode:'owned-practice', nativePlayable:false, accountId:null, rosterRevision:null,
    alignment:null, mission:'roster-training', wave:0, turn:0, result:null, actor:null, action:null,
    allies:[], enemies:[], target:null, selectedAction:'basic', targetSide:'enemy', log:[], notice:OWNED_PRACTICE_NOTICE }; }
  #require(...phases) { if (!phases.includes(this.#state.phase)) throw Error(`Action unavailable during ${this.#state.phase}`); }
  #alive(side) { return this.#state[side === 'ally' ? 'allies' : 'enemies'].filter(u=>nativeTargetValid({health:u.hp,fled:u.fled})); }
  start({ accountId, rosterRevision, alignment, units, ...other }) {
    this.#require('selection');
    if (Object.keys(other).length || !WAVES[alignment] || typeof accountId !== 'string' || !accountId
        || !Number.isInteger(rosterRevision) || !Array.isArray(units) || units.length < 1 || units.length > 5)
      throw Error('A confirmed account-scoped training squad is required; native mission starts are not supported');
    if (new Set(units.map(u=>u.instanceId)).size !== units.length || new Set(units.map(u=>u.baseId)).size !== units.length
        || units.some(u=>u.owned !== true || u.alignment !== alignment || !u.instanceId || !u.baseId || !u.nativeKnown || u.combatType !== 1))
      throw Error('Choose distinct confirmed-owned native characters of the selected side');
    const s = this.#empty();
    s.accountId=accountId; s.rosterRevision=rosterRevision; s.alignment=alignment;
    s.allies=units.map(u=>{
      const stats=u.stats ?? {}, source=stats.source ?? 'No original stat snapshot supplied';
      const missing=[];
      const value=(key,fallback)=>{if(stats[key] == null){missing.push(key);return fallback;}if(typeof stats[key]!=='number')throw Error('Original practice stat inputs must be numeric');return stats[key];};
      const maxHp=Math.round(value('maxHealth',1000)), shield=value('protection',0), speed=value('speed',150), power=value('physicalDamage',200);
      if(![maxHp,shield,speed,power].every(Number.isFinite) || maxHp<1 || shield<0 || speed<=0 || power<0)throw Error('Invalid practice stat inputs');
      return { id:`owned:${u.instanceId}`, instanceId:u.instanceId, baseId:u.baseId, name:u.name,
        kind:typeof EXACT_MODELS[u.baseId]==='string'&&EXACT_MODELS[u.baseId]===u.modelKind?u.modelKind:null, portrait:u.portrait ?? null, side:'ally', hp:maxHp,maxHp,shield,maxShield:shield,power,speed,
        meter:0,fled:false,cooldowns:{basic:0,power:0,recover:0},
        original:structuredClone(u), statSource:source,
        practiceFallbacks:missing, statsNotice:missing.length ? `Training baselines used for missing ${missing.join(', ')}.` : 'Supplied original stats used as local practice inputs.' };
    });
    this.#state=s; this.#spawn(); this.#advance(); return this.snapshot();
  }
  #spawn() {
    const s=this.#state;
    s.enemies=WAVES[s.alignment][s.wave].map((kind,i)=>{
      const spec=ENEMIES[kind]; return {...spec,id:`training:${s.wave}:${i}`,baseId:null,side:'enemy',maxHp:spec.hp,
        shield:0,maxShield:0,meter:0,fled:false,cooldowns:{basic:0,power:0,recover:0},
        statsNotice:'Fixed local opening-practice values; not a native campaign enemy.'};
    });
  }
  #advance() {
    const s=this.#state; s.actor=null; s.target=null; s.selectedAction='basic';s.targetSide='enemy';
    if (!this.#alive('ally').length) { s.result='defeat';s.phase='result';return; }
    if (!this.#alive('enemy').length) {
      if (++s.wave >= WAVES[s.alignment].length) { s.result='victory';s.phase='result';return; }
      this.#spawn(); // No invented native between-wave recovery.
    }
    if(s.turn>=500){s.result='stalemate';s.phase='result';return;}
    const alive=[...this.#alive('ally'),...this.#alive('enemy')];
    const delta=Math.min(...alive.map(u=>(1000-u.meter)/u.speed));
    alive.forEach(u=>{u.meter=Math.min(1000,u.meter+u.speed*delta);});
    const actor=alive.reduce((a,b)=>a.meter>=b.meter?a:b);
    actor.meter=0;
    for(const action of TRAINING_ACTIONS)actor.cooldowns[action.id]=nativeCooldown(actor.cooldowns[action.id],action.cooldown,true);
    s.actor=actor; s.turn++;s.phase=actor.side==='ally'?'player':'enemy';
    if(s.phase==='player')s.target=this.#alive('enemy')[0].id;
  }
  selectAction(id) {
    this.#require('player');const action=TRAINING_ACTIONS.find(a=>a.id===id);
    if(!action)throw Error('Unknown training action');
    const s=this.#state;
    if(s.actor.cooldowns[id]>0)throw Error('Training action is on cooldown');
    s.selectedAction=id;s.targetSide=action.targetSide;
    s.target=this.#alive(action.targetSide)[0]?.id ?? null;
    return this.snapshot();
  }
  selectTarget(id) {
    this.#require('player');
    if(!this.#alive(this.#state.targetSide).some(u=>u.id===id))throw Error('Choose a living target on the selected training action side');
    this.#state.target=id;return this.snapshot();
  }
  act(id=this.#state.selectedAction) {
    this.#require('player');
    if(id!==this.#state.selectedAction)throw Error('Select the training action and its target first');
    this.#execute(id,this.#state.target);return this.snapshot();
  }
  enemyStep() {
    this.#require('enemy');
    const target=this.#alive('ally').sort((a,b)=>a.hp-b.hp || a.id.localeCompare(b.id))[0];
    this.#execute(this.#state.actor.cooldowns.power===0?'power':'basic',target.id);return this.snapshot();
  }
  #execute(id,targetId) {
    const s=this.#state,actor=s.actor,ability=TRAINING_ACTIONS.find(a=>a.id===id);
    if(!ability || actor.cooldowns[id]>0)throw Error('Unavailable training action');
    const targetSide=ability.targetSide==='ally'?actor.side:actor.side==='ally'?'enemy':'ally';
    const target=this.#alive(targetSide).find(u=>u.id===targetId);
    if(!target)throw Error('Choose a living training target');
    const hit={id:target.id,damage:0,dead:false};
    if(id==='recover') { hit.healed=Math.min(target.maxHp-target.hp,Math.round(target.maxHp*.24));target.hp+=hit.healed; }
    else {
      const amount=Math.round(actor.power*(id==='power'?1.55:1)); const absorbed=Math.min(target.shield,amount);
      target.shield-=absorbed;hit.damage=Math.min(target.hp,amount-absorbed);target.hp-=hit.damage;hit.absorbed=absorbed;hit.dead=target.hp===0;
    }
    actor.cooldowns[id]=nativeCooldown(ability.cooldown,ability.cooldown);
    s.action={actor:actor.id,target:target.id,special:id!=='basic',ability:id,hits:[hit],serial:++this.#serial};
    s.log.push(`${actor.name}: ${ability.name} → ${target.name}; ${id==='recover'?`+${hit.healed} HP`:`−${hit.damage} HP`}.`);
    s.log=s.log.slice(-30);this.#advance();
  }
  retreat() { this.#require('player','enemy');const s=this.#state;s.phase='result';s.result='retreat';s.actor=null;s.target=null;return this.snapshot(); }
  returnToSelection() { this.#require('result');this.#state=this.#empty();return this.snapshot(); }
  reset() { this.#state=this.#empty();return this.snapshot(); }
  close() { this.#state=this.#empty();this.#state.phase='closed'; }
  snapshot() { const s=structuredClone(this.#state);s.wave=Math.min(s.wave+1,2);if(s.phase==='selection'||s.phase==='closed')s.wave=0;return s; }
}
