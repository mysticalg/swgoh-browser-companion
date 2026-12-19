import {mountQuestToastAudio} from '../../../quest-toast-audio.js';
import manifest from '../../../assets/quest-toast-native/audio/manifest.json';
import {mountQuestToasts} from '../../../quest-toast.js';
import '../../../quest-toast.css';
let api,visual,offline,wrapper,on=true,level=.45,available=true,clock=0,liveContexts=0,resumeCalls=0,sources=[],gains=[],fetches=[];
window.AudioContext=class{constructor(){liveContexts++;throw Error('No live audio context is permitted');}};window.webkitAudioContext=window.AudioContext;
function session(){
 api?.destroy();visual?.destroy();visual=null;on=true;level=.45;available=true;clock=0;sources=[];gains=[];fetches=[];window.__game={mode:'menu'};
 Object.defineProperty(document,'hidden',{configurable:true,value:false});
 offline=new OfflineAudioContext(2,48000*3,48000);
 wrapper={get state(){return offline.state==='closed'?'closed':'running';},get currentTime(){return clock;},destination:offline.destination,
  createGain(){const node=offline.createGain();gains.push(node);return node;},
  createBufferSource(){const source=offline.createBufferSource(),start=source.start.bind(source),stop=source.stop.bind(source),connect=source.connect.bind(source);const row={source,starts:[],stops:[],target:null};source.start=(...args)=>{row.starts.push(args);return start(...args);};source.stop=(...args)=>{row.stops.push(args);return stop(...args);};source.connect=target=>{row.target=target;return connect(target);};sources.push(row);return source;},
  decodeAudioData:bytes=>offline.decodeAudioData(bytes),addEventListener:(...args)=>offline.addEventListener(...args),removeEventListener:(...args)=>offline.removeEventListener(...args),resume(){resumeCalls++;throw Error('No resume is permitted');},
 };
 api=mountQuestToastAudio({getContext:()=>available?wrapper:null,enabled:()=>on,volume:()=>level,fetchBuffer:async(url,{signal}={})=>{fetches.push(url);const response=await fetch(url,{signal});if(!response.ok)throw Error('fixture media missing');return response.arrayBuffer();}});
}
function cue(id,key='one',account='111222333'){const e=manifest.events.find(e=>e.id===id);return {id,name:e.name,eventKey:key,accountCode:account,source:'native-serialized-timeline',scheduledAt:Date.now()};}
window.questAudioFixture={session,cue,async play(id,key,account){return api.handleCue(cue(id,key,account));},dispatch(id,key,account){window.dispatchEvent(new CustomEvent('swgoh:quest-toast-cue',{detail:cue(id,key,account)}));},enabled(value){on=value;window.dispatchEvent(new Event('swgoh:sound-settings'));},volume(value){level=value;api.sync();},context(value){available=value;api.sync();},mode(mode){window.__game.mode=mode;window.dispatchEvent(new Event('swgoh:cantina-mode'));},hidden(value){Object.defineProperty(document,'hidden',{configurable:true,value});document.dispatchEvent(new Event('visibilitychange'));},modal(value){value?document.querySelector('dialog').showModal():document.querySelector('dialog').close();},time(value){clock=value;},destroy(){api.destroy();},state(){return {snapshot:api.snapshot(),liveContexts,resumeCalls,fetches:[...fetches],master:gains[0]?.gain.value,sources:sources.map(r=>({mediaDuration:r.source.buffer?.duration,pitch:r.source.playbackRate.value,gain:r.target?.gain.value,loop:r.source.loop,loopEnd:r.source.loopEnd,starts:r.starts,stops:r.stops}))};},
 async render(){const buffer=await offline.startRendering();let squares=0,peak=0,tail=0;const samples=buffer.getChannelData(0);for(let i=0;i<samples.length;i++){peak=Math.max(peak,Math.abs(samples[i]));squares+=samples[i]**2;if(i>48000*1.7&&i<48000*2.12)tail+=Math.abs(samples[i]);}return {sampleRate:buffer.sampleRate,channels:buffer.numberOfChannels,length:buffer.length,rms:Math.sqrt(squares/samples.length),peak,tail,finite:samples.every(Number.isFinite)};},
 async displayedBurst(){await api.prepare();visual=mountQuestToasts();const rows=['progress','complete','unmet'].map(kind=>({id:'displayed-'+kind,name:'Displayed '+kind,description:'Confirmed-format native UI to sound graph test',current:0,target:10,claimed:false,ready:false}));const send=revision=>window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{profile:{allyCode:'111222333',name:'UI audio fixture',questToasts:{source:'confirmed-objectives',complete:true,allyCode:'111222333',revision:'audio-ui:'+revision,timestamp:Date.now()/1000,quests:structuredClone(rows)}}}}}));send(1);rows[0].current=3;rows[1].current=10;rows[1].ready=true;rows[2].current=10;rows[2].claimBlocked='Verified unmet prerequisite';send(2);},
};
session();window.questAudioFixture.ready=true;
