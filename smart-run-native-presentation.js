/** Original prefab geometry and unweighted Unity Hermite curves. */
export function sampleRewardCurve(curve,time,fallback=1){
 const keys=curve?.m_Curve;if(!keys?.length)return fallback;
 if(keys.some(k=>k.weightedMode!==0))throw Error('Unsupported weighted native UI curve');
 if(time<=keys[0].time)return keys[0].value;if(time>=keys.at(-1).time)return keys.at(-1).value;
 const right=keys.findIndex(k=>k.time>=time),a=keys[right-1],b=keys[right],span=b.time-a.time,t=(time-a.time)/span;
 if(!Number.isFinite(a.outSlope)||!Number.isFinite(b.inSlope))return a.value;
 return (2*t**3-3*t*t+1)*a.value+(t**3-2*t*t+t)*span*a.outSlope+(-2*t**3+3*t*t)*b.value+(t**3-t*t)*span*b.inSlope;
}
const rows=value=>Array.isArray(value)?value:value.objects;
function components(prefab){const all=rows(prefab),byId=new Map(all.map(r=>[r.pathId,r]));return all.filter(r=>r.type==='MonoBehaviour').map(r=>({...r,class:byId.get(String(r.data.m_Script?.m_PathID))?.data.m_ClassName}));}
export function compileSmartRunNativePresentation({manifest,rewardsLayout,victoryLayout,currencyLayout,rewardsAnimation,victoryAnimation,rewardsPrefab}){
 if(manifest?.schema!=='smart-run-native-rewards/1')throw Error('Unsupported native rewards package');
 const roles=manifest.screens.rewards.roles,viewport=manifest.referenceViewport,controller=rewardsAnimation.viewControllers.find(r=>r.class==='BattlePveRewardView')?.data,
  victoryController=victoryAnimation.viewControllers.find(r=>r.class==='BattlePveVictoryView')?.data;
 if(!controller||!victoryController||!roles.window?.authoredRectTopLeft)throw Error('Native rewards controller unavailable');
 const main=String(victoryController._victoryMainCutscene.m_PathID),duration=victoryAnimation.cutscenes.find(c=>c.pathId===main)?.duration;
 if(!Number.isFinite(duration)||duration<=0)throw Error('Native victory duration unavailable');
 const sourceComponents=components(rewardsPrefab),button=sourceComponents.find(r=>r.pathId===String(controller._continueButton.m_PathID))?.data,
  buttonState=button?._stateConfigs.find(s=>s._type===button._defaultState);
 if(!buttonState)throw Error('Native Continue state unavailable');
 const showId=String(controller._showAnims._tweeners[0].m_PathID),hideId=String(controller._hideAnims._tweeners[0].m_PathID),
  show=rewardsAnimation.tweens.find(t=>t.pathId===showId)?.data,hide=rewardsAnimation.tweens.find(t=>t.pathId===hideId)?.data;
 const scroll=sourceComponents.find(c=>c.class==='UIPanel'&&c.data.mClipping===3)?.data.mClipRange;
 if(!scroll||!show||!hide)throw Error('Native rewards clipping/transition unavailable');
 const clip=[viewport.width/2+scroll.x-scroll.z/2,viewport.height/2-scroll.y-scroll.w/2,scroll.z,scroll.w];
 const titleId=String(controller._rewardsTitleCutscene.m_PathID),titleDuration=rewardsAnimation.cutscenes.find(c=>c.pathId===titleId)?.duration;
 const sampleAlpha=(tween,t)=>tween.from+(tween.to-tween.from)*sampleRewardCurve(tween.animationCurve,Math.max(0,Math.min(1,(t-(tween.delay||0))/tween.duration)),0);
 return {
  manifest,viewport,roles,controller,buttonState,clip,showDuration:show.duration,hideDuration:hide.duration,victoryDuration:duration,
  buttonLabel:rewardsLayout.widgets.find(w=>w.name==='Button Name'&&w.hierarchy.includes('Continue Button')),
  victoryWidgets:victoryLayout.widgets.filter(w=>['VictoryLabel','BackgroundTopSprite','BackgroundBottomSprite'].includes(w.name)),
  cellWidgets:currencyLayout.widgets.filter(w=>['Tile Background','Thumbnail Sprite','Information Label'].includes(w.name)),
  sprite(name,screen='rewards'){return manifest.sprites.find(s=>s.id===name&&s.uses.some(u=>u.screen===screen))||manifest.sprites.find(s=>s.id===name);},
  rewardEvents:rewardsAnimation.events.filter(e=>e.enabled===1),
  victoryEvents:victoryAnimation.events.filter(e=>e.enabled===1&&e.cutscenePathId===main),
  sampleVictory(t){let alpha=1,position=[0,0,0];for(const clip of victoryAnimation.cinemaCurves.filter(c=>c.cutscenePathId===main)){
   if(t<clip.start)continue;for(const c of clip.curves){if(clip.actorName==='UI Container'&&c.PropertyName==='alpha')alpha=sampleRewardCurve(c.Curve1,t,1);
    if(clip.actorName==='Victory Container'&&c.PropertyName==='localPosition')position=[1,2,3].map(n=>sampleRewardCurve(c['Curve'+n],t,0));}}
   // The clip writes original local position, not a delta from the authored pose.
   const base=victoryLayout.widgets.find(w=>w.name==='Victory Container').authoredPositionUI;
   return {alpha,x:position[0]-base[0],y:base[1]-position[1]};},
  sampleRewards(t){const result={alpha:sampleAlpha(show,t),titleAlpha:1,titleScale:[1,1,1],descriptionAlpha:1};
   for(const clip of rewardsAnimation.cinemaCurves.filter(c=>c.cutscenePathId===titleId))for(const c of clip.curves){const at=Math.min(t,titleDuration);
    if(clip.actorName==='Label'&&c.PropertyName==='alpha')result.titleAlpha=sampleRewardCurve(c.Curve1,at);
    if(clip.actorName==='Label'&&c.PropertyName==='localScale')result.titleScale=[1,2,3].map(n=>sampleRewardCurve(c['Curve'+n],at));
    if(clip.actorName==='Reward Description'&&c.PropertyName==='alpha')result.descriptionAlpha=sampleRewardCurve(c.Curve1,at);}
   return result;},
  sampleHide:t=>sampleAlpha(hide,t),
  sampleCell(t){const r=manifest.rewardCell.reveal,u=Math.max(0,Math.min(1,t/r._rewardItemAnimationTime)),mix=sampleRewardCurve(r._rewardItemScaleAnimCurve,u,1);
   return {scale:r._rewardItemStartScale.x+(r._rewardItemEndScale.x-r._rewardItemStartScale.x)*mix,alpha:r._rewardItemStartAlpha+(r._rewardItemEndAlpha-r._rewardItemStartAlpha)*u};}
 };
}
