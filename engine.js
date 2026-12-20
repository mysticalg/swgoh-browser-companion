export const MISSIONS = [
  { name: 'First contact', place: 'Geonosis · Droid patrol', waves: [['b1','b1'],['b1','b1','b1']] },
  { name: 'Rolling thunder', place: 'Geonosis · Separatist perimeter', waves: [['b1','b1','b1'],['b1','droideka','b1']] },
  { name: 'The dark apprentice', place: 'Geonosis · Command post', waves: [['droideka','b1'],['b1','ventress','b1']] },
  { name: 'Supply line', place: 'Geonosis · Supply depot', waves: [['b1','droideka'],['droideka','b1','b1']], enemyScale:1.16 },
  { name: 'Droid foundry', place: 'Geonosis · Assembly line', waves: [['b1','b1','b1'],['droideka','b1'],['b1','droideka','b1']], enemyScale:1.16 },
  { name: 'Shield wall', place: 'Geonosis · Factory perimeter', waves: [['droideka','b1'],['droideka','droideka']], enemyScale:1.16 },
  { name: 'Ambush', place: 'Geonosis · Canyon approach', waves: [['b1','b1','b1'],['ventress','b1']], enemyScale:1.2 },
  { name: 'Counterattack', place: 'Geonosis · Forward line', waves: [['b1','droideka'],['b1','b1','b1'],['droideka','b1']], enemyScale:1.24 },
  { name: 'Command relay', place: 'Geonosis · Relay station', waves: [['droideka','b1','b1'],['b1','ventress']], enemyScale:1.24 },
  { name: 'Last defence', place: 'Geonosis · Fortress gate', waves: [['droideka','droideka'],['b1','droideka','b1']], enemyScale:1.28 },
  { name: 'The apprentice returns', place: 'Geonosis · Inner fortress', waves: [['ventress','b1'],['droideka','b1'],['b1','ventress']], enemyScale:1.28 },
  { name: 'Break the blockade', place: 'Geonosis · Final assault', waves: [['b1','droideka','b1'],['droideka','droideka'],['b1','ventress','b1']], enemyScale:1.24 },
];
const SPECS = {
  anakin: {name:'Jedi Knight Anakin',hp:1050,power:220,speed:150},
  ahsoka: {name:'Ahsoka Tano',hp:880,power:185,speed:165},
  b1: {name:'B1 Battle Droid',hp:370,power:80,speed:100},
  droideka: {name:'Droideka',hp:750,power:150,speed:85},
  ventress: {name:'Asajj Ventress',hp:1250,power:170,speed:130},
};
export class Battle {
  constructor(mission=0) {
    if(!MISSIONS[mission]) throw Error('Unknown mission');
    this.mission=mission; this.wave=0; this.serial=0; this.turn=0; this.result=null;
    this.allies=['anakin','ahsoka'].map(k=>this.unit(k,'ally')); this.spawn();
  }
  unit(kind,side) {const s=SPECS[kind];return {...s,kind,side,id:++this.serial,maxHp:s.hp,meter:0,cooldown:0,shield:0};}
  spawn() {this.enemies=MISSIONS[this.mission].waves[this.wave].map(k=>{const u=this.unit(k,'enemy');u.hp=u.maxHp=Math.round(u.hp*(MISSIONS[this.mission].enemyScale??(1+this.mission*.08)));return u;});this.actor=null;}
  alive(side) {return (side==='ally'?this.allies:this.enemies).filter(u=>u.hp>0);}
  next() {
    if(this.result) return null;
    if(!this.alive('ally').length){this.result='defeat';return null;}
    if(!this.alive('enemy').length){
      if(++this.wave>=MISSIONS[this.mission].waves.length){this.result='victory';return null;}
      this.allies.filter(u=>u.hp>0).forEach(u=>{u.hp=Math.min(u.maxHp,u.hp+Math.round(u.maxHp*.15));});this.spawn();
    }
    const alive=[...this.alive('ally'),...this.alive('enemy')];
    const dt=Math.min(...alive.map(u=>(1000-u.meter)/u.speed));
    alive.forEach(u=>u.meter=Math.min(1000,u.meter+u.speed*dt));
    this.actor=alive.reduce((a,b)=>a.meter>=b.meter?a:b);this.actor.meter=0;this.actor.cooldown=Math.max(0,this.actor.cooldown-1);this.turn++;return this.actor;
  }
  act(targetId,special=false) {
    const a=this.actor;if(!a||this.result)throw Error('No active turn');
    if(special&&a.cooldown>0)throw Error('Ability on cooldown');
    const opponents=this.alive(a.side==='ally'?'enemy':'ally');const t=opponents.find(u=>u.id===targetId);
    if(!t)throw Error('Choose a living opponent');
    const targets=special&&(a.kind==='anakin'||a.kind==='ventress')?opponents:[t];
    const hits=targets.map(u=>{const damage=Math.round(a.power*(special?1.55:1));const absorbed=Math.min(u.shield,damage);u.shield-=absorbed;u.hp=Math.max(0,u.hp-damage+absorbed);return {id:u.id,damage:damage-absorbed,dead:u.hp===0};});
    if(special){a.cooldown=3;if(a.kind==='ahsoka')this.alive(a.side).forEach(u=>u.hp=Math.min(u.maxHp,u.hp+Math.round(u.maxHp*.24)));}
    this.actor=null;return {actor:a.id,target:t.id,special,hits};
  }
  stars(){return this.result==='victory'?1+this.alive('ally').length:0;}
}
