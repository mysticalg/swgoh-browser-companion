import { Battle } from '../engine.js';
import { PRACTICE_MISSIONS } from './missions.js';

// No persistence, account data, transport, timers or background execution.
export class ManualBattleSession {
  #battle = null;
  #phase = 'selection';
  #target = null;
  #log = [];
  #factory;
  #action = null;
  #serial = 0;
  constructor({ battleFactory = index => new Battle(index) } = {}) {
    this.#factory = battleFactory;
  }
  #require(...phases) {
    if (!phases.includes(this.#phase)) throw Error(`Action unavailable during ${this.#phase}`);
  }
  start(id) {
    this.#require('selection');
    const mission = PRACTICE_MISSIONS.find(row => row.id === id);
    if (!mission) throw Error('Unknown practice mission');
    this.#battle = this.#factory(mission.index);
    this.#action = null;
    this.#log = ['Practice started.'];
    this.#advance();
    return this.snapshot();
  }
  #advance() {
    const actor = this.#battle.next();
    this.#target = null;
    if (!actor) {
      this.#phase = 'result';
      this.#log.push(`Practice ${this.#battle.result}.`);
    } else {
      this.#phase = actor.side === 'ally' ? 'player' : 'enemy';
      if (actor.side === 'ally') this.#target = this.#battle.alive('enemy')[0].id;
    }
  }
  selectTarget(id) {
    this.#require('player');
    if (!this.#battle.alive('enemy').some(unit => unit.id === id)) throw Error('Choose a living opponent');
    this.#target = id;
    return this.snapshot();
  }
  act(ability) {
    this.#require('player');
    if (!['basic', 'special'].includes(ability)) throw Error('Unknown practice ability');
    this.#execute(this.#target, ability === 'special');
    return this.snapshot();
  }
  enemyStep() {
    this.#require('enemy');
    // Deliberately simple deterministic practice AI: lowest HP, then stable ID.
    const target = this.#battle.alive('ally').sort((a,b) => a.hp-b.hp || a.id-b.id)[0];
    this.#execute(target.id, this.#battle.actor.cooldown === 0);
    return this.snapshot();
  }
  #execute(target, special) {
    const actor = this.#battle.actor;
    const result = this.#battle.act(target, special);
    this.#log.push(`${actor.name}: ${special ? 'special' : 'basic'}; ${result.hits.map(hit => `#${hit.id} −${hit.damage} HP${hit.dead ? ' (defeated)' : ''}`).join(', ')}.`);
    this.#action = { ...result, serial: ++this.#serial };
    this.#advance();
  }
  retreat() {
    this.#require('player', 'enemy');
    this.#phase = 'result';
    this.#battle.result = 'retreat';
    this.#battle.actor = null;
    this.#target = null;
    this.#log.push('Practice retreated.');
    return this.snapshot();
  }
  returnToSelection() {
    this.#require('result');
    this.#phase = 'selection'; this.#battle = null; this.#target = null; this.#action = null; this.#log = [];
    return this.snapshot();
  }
  close() { this.#phase = 'closed'; this.#battle = null; this.#target = null; this.#action = null; this.#log = []; }
  snapshot() {
    const b = this.#battle;
    let order = [];
    if (b?.actor && !b.result) {
      // Forecast on a detached copy: meter order only, no future damage/deaths.
      const preview = Object.assign(Object.create(Battle.prototype), structuredClone(b));
      order.push({ id: b.actor.id, name: b.actor.name, side: b.actor.side });
      for (let i = 0; i < 5; i++) {
        preview.actor = null;
        const actor = preview.next();
        if (!actor) break;
        order.push({ id: actor.id, name: actor.name, side: actor.side });
      }
    }
    return structuredClone({ phase: this.#phase, mission: b?.mission ?? null,
      wave: b ? Math.min(b.wave + 1, PRACTICE_MISSIONS[b.mission].waves) : 0,
      turn: b?.turn ?? 0, result: b?.result ?? null, actor: b?.actor ?? null,
      allies: b?.allies ?? [], enemies: b?.enemies ?? [], target: this.#target,
      order, action: this.#action, log: this.#log.slice(-30) });
  }
}
