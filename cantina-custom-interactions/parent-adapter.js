import {selectCohort} from './cohort.js';
import {createInteractionScheduler} from './scheduler.js';
import {mountConversationView} from './view.js';
/** Parent owns population, confirmed projection, clock, audio and native leases.
 * frame receives monotonic SECONDS. No timers or account fetches are installed. */
export function createParentAdapter({database,characters,seed,isOwned,isCurrent,safePairs,requestConversation,host,projectHead,reservedRects,viewFactory=mountConversationView,dialogueAudio=null,voicebox=null,arbiter=null,characterClicksWhilePrivate=false,preferredDefinitions=[],uniqueDefinitions=false}={}){
 let dead=false,cohort=[],actors=[],policy={visible:true,privacy:false,modal:false,muted:false,sceneScope:'cantina'},scopeRevision='',scheduler,clickSound=null,clickSerial=0;
 const view=viewFactory({host,projectHead,reservedRects,onEnabled:v=>scheduler.setEnabled(v),onPacing:v=>scheduler.setPacing(v)});
 const audio={preload:turns=>policy.muted?null:dialogueAudio?.preload?.(turns),play(turn){if(policy.muted)return null;if(arbiter?.claim?.('cantina-dialogue')===false)return null;voicebox?.stop();return dialogueAudio?.play(turn);},stop(){dialogueAudio?.stop();arbiter?.release?.('cantina-dialogue');}};
 scheduler=createInteractionScheduler({database,seed,isOwned,isCurrent,safePairs,requestConversation,audio,onTurn:intent=>view.show(intent),onClear:()=>{view.hide();arbiter?.release?.('cantina-dialogue');}});
 const originalHostHidden=host?.hidden;
 function scenePolicy(){return {...policy,visible:policy.visible&&policy.sceneScope==='cantina'};}
 function updateView(){const scoped=scenePolicy();if(host)host.hidden=!scoped.visible||policy.privacy||policy.modal;view.update(scoped);}
 function stop(reason){clickSerial++;scheduler.cancel(reason);audio.stop();voicebox?.stop();clickSound=null;arbiter?.release?.('character-click');view.hide();}
 return {
  recommendCohort(confirmedProjection){if(dead)return [];cohort=selectCohort(confirmedProjection,characters,{seed,previous:cohort,preferredDefinitions,uniqueDefinitions});return cohort.map(a=>({...a}));},
  setActors(handles,revision=scopeRevision){if(dead)return;stop('actors-replaced');actors=handles.map(h=>({...h,id:h.accountKey+':'+h.instanceId}));scopeRevision=revision;},
  setPolicy(next){if(dead)return;if(next.sceneScope!==undefined&&!['cantina','roster','hidden'].includes(next.sceneScope))throw TypeError('Invalid scene scope');if(Object.keys(next).every(key=>policy[key]===next[key]))return;const previous=policy.sceneScope;policy={...policy,...next};if(previous!==policy.sceneScope||!policy.visible||policy.privacy||policy.modal)stop('parent-policy');else if(policy.muted){clickSerial++;audio.stop();voicebox?.stop();clickSound=null;arbiter?.release?.('character-click');}updateView();},
  frame(now){if(dead)return null;if(clickSound?.ended?.()){clickSound=null;arbiter?.release?.('character-click');}const state=scheduler.update({now,actors,scopeRevision,...scenePolicy()});updateView();return state;},
  clickCharacter(handle,scope){if(dead||!policy.visible||policy.privacy&&!(characterClicksWhilePrivate===true&&scope==='cantina')||policy.modal||policy.muted||scope!==policy.sceneScope||!['roster','cantina'].includes(scope)||isOwned(handle)!==true||isCurrent(handle,scope)!==true)return Promise.resolve(null);stop('character-click');const serial=clickSerial;if(arbiter?.claim?.('character-click')===false)return Promise.resolve(null);return Promise.resolve(voicebox?.playCharacter(handle,{scope})).then(sound=>{if(dead||serial!==clickSerial){sound?.stop?.();return null;}clickSound=sound;if(!sound)arbiter?.release?.('character-click');return sound;},error=>{if(serial===clickSerial)arbiter?.release?.('character-click');throw error;});},
  preload(turns){return dialogueAudio?.preload?.(turns);},
  cancel:stop,
  inspect:()=>({dead,cohort:cohort.map(a=>({...a})),scheduler:scheduler.inspect()}),
  dispose(){if(dead)return;dead=true;try{stop('dispose');}finally{scheduler.dispose();view.dispose();if(host)host.hidden=originalHostHidden;actors=[];cohort=[];}}
 };
}
