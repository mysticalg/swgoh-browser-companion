import {selectCohort} from './cohort.js';
import {createInteractionScheduler} from './scheduler.js';
import {mountConversationView} from './view.js';
/** Parent owns population, confirmed projection, clock, audio and native leases.
 * frame receives monotonic SECONDS. No timers or account fetches are installed. */
export function createParentAdapter({database,characters,seed,isOwned,isCurrent,safePairs,requestConversation,host,projectHead,reservedRects,viewFactory=mountConversationView,dialogueAudio=null,voicebox=null,arbiter=null}={}){
 let dead=false,cohort=[],actors=[],policy={visible:true,privacy:false,modal:false},scopeRevision='',scheduler,clickSound=null;
 const view=viewFactory({host,projectHead,reservedRects,onEnabled:v=>scheduler.setEnabled(v),onPacing:v=>scheduler.setPacing(v)});
 const audio={play(turn){if(arbiter?.claim?.('cantina-dialogue')===false)return null;voicebox?.stop();return dialogueAudio?.play(turn);},stop(){dialogueAudio?.stop();arbiter?.release?.('cantina-dialogue');}};
 scheduler=createInteractionScheduler({database,seed,isOwned,isCurrent,safePairs,requestConversation,audio,onTurn:intent=>view.show(intent),onClear:()=>{view.hide();arbiter?.release?.('cantina-dialogue');}});
 function stop(reason){scheduler.cancel(reason);audio.stop();voicebox?.stop();clickSound=null;arbiter?.release?.('character-click');view.hide();}
 return {
  recommendCohort(confirmedProjection){if(dead)return [];cohort=selectCohort(confirmedProjection,characters,{seed,previous:cohort});return cohort.map(a=>({...a}));},
  setActors(handles,revision=scopeRevision){if(dead)return;stop('actors-replaced');actors=handles.map(h=>({...h,id:h.accountKey+':'+h.instanceId}));scopeRevision=revision;},
  setPolicy(next){if(dead)return;policy={...policy,...next};if(!policy.visible||policy.privacy||policy.modal)stop('parent-policy');},
  frame(now){if(dead)return null;if(clickSound?.ended?.()){clickSound=null;arbiter?.release?.('character-click');}const state=scheduler.update({now,actors,scopeRevision,...policy});view.update(policy);return state;},
  clickCharacter(handle,scope){if(dead||!policy.visible||policy.privacy||policy.modal||!['roster','cantina'].includes(scope)||isOwned(handle)!==true||isCurrent(handle,scope)!==true)return Promise.resolve(null);stop('character-click');if(arbiter?.claim?.('character-click')===false)return Promise.resolve(null);return Promise.resolve(voicebox?.playCharacter(handle,{scope})).then(sound=>{clickSound=sound;if(!sound)arbiter?.release?.('character-click');return sound;},error=>{arbiter?.release?.('character-click');throw error;});},
  preload(turns){return dialogueAudio?.preload(turns);},
  cancel:stop,
  inspect:()=>({dead,cohort:cohort.map(a=>({...a})),scheduler:scheduler.inspect()}),
  dispose(){if(dead)return;dead=true;try{stop('dispose');}finally{scheduler.dispose();view.dispose();actors=[];cohort=[];}}
 };
}
