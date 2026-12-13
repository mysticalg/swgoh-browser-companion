/** Ports the serialized data without replacing native keys with CSS easing guesses. */
export const clamp=(value,min=0,max=1)=>Math.max(min,Math.min(max,value));
export function sampleNativeChannel(channel,time){
 if(channel.storage==='constant')return channel.value;
 const keys=(channel.keys||[]).filter(k=>Number.isFinite(k.time)&&k.time>-1e30).sort((a,b)=>a.time-b.time);
 if(!keys.length)return null;
 let key=keys[0];for(const candidate of keys){if(candidate.time>time)break;key=candidate;}
 if(time<=keys[0].time)return keys[0].value;
 const dt=Math.max(0,time-key.time),[a,b,c,d]=key.coefficients;
 return ((a*dt+b)*dt+c)*dt+d;
}
export function sampleNativeMix(curve,time){
 const keys=curve?.m_Curve||[];if(!keys.length)return clamp(time);
 if(time<=keys[0].time)return keys[0].value;if(time>=keys.at(-1).time)return keys.at(-1).value;
 const right=keys.findIndex(k=>k.time>=time),a=keys[right-1],b=keys[right],duration=b.time-a.time,t=(time-a.time)/duration;
 // These supplied mix keys have weightedMode=0; native in/out weights are then inactive.
 return (2*t**3-3*t*t+1)*a.value+(t**3-2*t*t+t)*duration*a.outSlope+(-2*t**3+3*t*t)*b.value+(t**3-t*t)*duration*b.inSlope;
}
export function spriteContentRect(sprite,width,height){
 const [w,h]=sprite.size,[l,r,t,b]=sprite.paddingLTRB;
 return {x:width*l/(w+l+r),y:height*t/(h+t+b),width:width*w/(w+l+r),height:height*h/(h+t+b)};
}
export function nativeSlice(sprite,width,height){
 const [l,r,t,b]=sprite.bordersLTRB;
 if(width<l+r||height<t+b)throw new RangeError('Native fixed borders exceed widget dimensions');
 return {slice:`${t} ${r} ${b} ${l} fill`,width:`${t}px ${r}px ${b}px ${l}px`};
}
export function compileNativeToastPresentation({prefab,animation,soundCues,manifest}){
 const objects=new Map(prefab.objects.map(x=>[x.pathId,x])),clips=new Map(animation.clips.map(x=>[x.pathId,x]));
 const owner=new Map();for(const object of prefab.objects)if(object.type==='GameObject')for(const c of object.data.m_Component)owner.set(c.component.m_PathID,object.data.m_Name);
 const timelines=new Map(animation.timelines.map(t=>[t.name,t]));
 const programs=new Map();
 for(const timeline of animation.timelines){
  const director=prefab.objects.find(x=>x.type==='PlayableDirector'&&x.data.m_PlayableAsset.m_PathID===timeline.pathId)?.data;
  const bindings=new Map((director?.m_SceneBindings||[]).map(b=>[b.key.m_PathID,b.value.m_PathID]));
  const channels=[];
  for(const track of timeline.tracks){
   const data=track.data,clip=clips.get(data.m_InfiniteClip?.m_PathID);
   if(clip&&!data.m_Muted)channels.push({target:owner.get(bindings.get(track.pathId)),clip,trackPathId:track.pathId});
  }
  const cues=[];for(const event of soundCues.events)for(const use of event.uses)if(use.timelinePathId===timeline.pathId&&!use.trackMuted)cues.push({name:event.name,id:event.id,offset:use.start,timeline:timeline.name,timelinePathId:timeline.pathId});
  programs.set(timeline.name,{timeline,channels,cues:cues.sort((a,b)=>a.offset-b.offset)});
 }
 const intro=programs.get('Toast_Intro'),positions=intro.timeline.tracks.find(t=>t.data.m_Name==='Position Static Track')?.data.m_Clips||[];
 const controller=prefab.objects.find(x=>x.data._checkmarkClaimUnmetSpriteName&&owner.get(x.pathId)==='Toast 3 Container')?.data;
 const labels=Object.fromEntries([['title','_questNameLabel'],['description','_questObjectiveLabel'],['count','_questProgressLabel']].map(([name,key])=>[name,objects.get(controller?.[key]?.m_PathID)?.data]));
 const staggers=Object.fromEntries((timelines.get('Toasts_Intro')?.tracks||[]).filter(t=>/^Toast \d$/.test(t.data.m_Name)).map(t=>[Number(t.data.m_Name.at(-1))-1,t.data.m_Clips[0]?.m_Start||0]));
 return {manifest,programs,labels,controller,positions,staggers,
  duration:name=>programs.get(name)?.timeline.configuredClipEnd||0,
  sample(name,time){const values={};for(const {target,clip} of programs.get(name)?.channels||[]){values[target]??={};for(const channel of clip.channels){const value=sampleNativeChannel(channel,clamp(time,clip.start,clip.stop));if(value!==null)values[target][channel.property]=value;}}return values;},
  introOffset(time){
   if(!positions.length)return 0;
   const first=positions[0],second=positions[1];if(!second)return 0;
   if(time<=second.m_Start)return 410;if(time>=first.m_Start+first.m_Duration)return 0;
   const out=sampleNativeMix(first.m_MixOutCurve,(time-(first.m_Start+first.m_Duration-first.m_BlendOutDuration))/first.m_BlendOutDuration);
   const into=sampleNativeMix(second.m_MixInCurve,(time-second.m_Start)/second.m_BlendInDuration);
   // Standard normalized track blend. The native custom mixer implementation is not in this package.
   return 410*(1-clamp(into/Math.max(.000001,out+into)));
  },
 };
}
const colors={r:255,g:255,b:255,a:1};
export function nativeColor(values,prefix='mColor',defaults=colors){return `rgba(${['r','g','b'].map(k=>Math.round(clamp(values[`${prefix}.${k}`]??(defaults[k]/255))*255)).join(',')},${clamp(values[`${prefix}.a`]??defaults.a)})`;}

const urls={
 toast_bg_standard:new URL('./assets/quest-toast-native/sprites/toast_bg_standard.png',import.meta.url).href,
 toast_bg_completed:new URL('./assets/quest-toast-native/sprites/toast_bg_completed.png',import.meta.url).href,
 toast_bg_burst:new URL('./assets/quest-toast-native/sprites/toast_bg_burst.png',import.meta.url).href,
 checkmark_complete:new URL('./assets/quest-toast-native/sprites/checkmark_complete.png',import.meta.url).href,
 checkmark_complete_blue:new URL('./assets/quest-toast-native/sprites/checkmark_complete_blue.png',import.meta.url).href,
 progress_bar_frame:new URL('./assets/quest-toast-native/sprites/progress_bar_frame.png',import.meta.url).href,
 progress_bar_fill:new URL('./assets/quest-toast-native/sprites/progress_bar_fill.png',import.meta.url).href,
 progress_bar_full:new URL('./assets/quest-toast-native/sprites/progress_bar_full.png',import.meta.url).href,
};
export function createNativeToastNode(event,presentation,{document=globalThis.document,accountLabel=event.accountName}={}){
 const make=(tag,cls,text)=>{const el=document.createElement(tag);el.className=cls;if(text!==undefined)el.textContent=text;return el;};
 const node=make('section','questtoast');node.dataset.state=event.kind;node.dataset.account=event.allyCode;node.dataset.nativeSource=presentation.manifest.sources[0].sha256;
 const visual=make('div','questtoastvisual');node.append(visual);
 function sprite(id,cls,w,h,x,y,simple=false){
  const s=presentation.manifest.sprites.find(s=>s.id===id),el=make('span',`questtoastnative ${cls}`);el.dataset.sprite=id;el.setAttribute('aria-hidden','true');
  const rect=spriteContentRect(s,w,h);Object.assign(el.style,{left:`${x+rect.x}px`,top:`${y+rect.y}px`,width:`${rect.width}px`,height:`${rect.height}px`});
  if(simple){el.style.backgroundImage=`url("${urls[id]}")`;el.style.backgroundSize='100% 100%';}
  else{const border=nativeSlice(s,rect.width,rect.height);el.style.borderImageSource=`url("${urls[id]}")`;el.style.borderImageSlice=border.slice;el.style.borderWidth=border.width;}
  visual.append(el);return el;
 }
 const standard=sprite('toast_bg_standard','questtoaststandard',410,142,0,0);
 const completed=sprite('toast_bg_completed','questtoastcompleted',406,144,2,-1);
 const frame=sprite('progress_bar_frame','questtoastframe',346,6,32,68);
 const fillHost=make('span','questtoastfillclip');Object.assign(fillHost.style,{left:'32px',top:'67px',width:'346px',height:'8px'});visual.append(fillHost);
 const fill=sprite('progress_bar_fill','questtoastfill',346,8,0,0);fillHost.append(fill);
 const full=sprite('progress_bar_full','questtoastfull',386,46,12,48);
 const check=sprite(event.kind==='claim-unmet'?'checkmark_complete_blue':'checkmark_complete','questtoastcheck',64,60,322,67,true);
 const heading=make('strong','questtoasttitle',event.quest.name);heading.title=event.quest.name;visual.append(heading);
 const description=make('p','questtoastdescription',event.quest.description);description.title=event.quest.description;visual.append(description);
 const count=make('span','questtoastcount',`${Math.min(event.quest.current,event.quest.target).toLocaleString('en-GB')}/${event.quest.target.toLocaleString('en-GB')}`);visual.append(count);
 const burst=sprite('toast_bg_burst','questtoastburst',434,167,-12,-8.5);
 const corner=make('span','questtoastcorner',`${accountLabel||'Quest update'}${event.kind==='claimed'?' · Reward claimed':''}`);corner.dataset.presentation='local-account-context';corner.title=corner.textContent;node.append(corner);
 node.setAttribute('aria-label',`${accountLabel||'Account'}: ${event.quest.name}. ${event.quest.description}. ${count.textContent}. ${event.kind==='claim-unmet'?event.quest.blockReason:event.kind}`);
 frame.setAttribute('role','progressbar');frame.removeAttribute('aria-hidden');frame.setAttribute('aria-valuemin','0');frame.setAttribute('aria-valuemax',String(event.quest.target));frame.setAttribute('aria-valuenow',String(Math.min(event.quest.current,event.quest.target)));frame.setAttribute('aria-label',event.quest.description);
 if(event.kind==='claim-unmet')node.title=event.quest.blockReason;
 return {node,visual,standard,completed,frame,fillHost,full,check,heading,description,count,burst,corner};
}
export function renderNativeToast(parts,presentation,event,{phase,seconds=0,reducedMotion=false}={}){
 const complete=event.kind==='complete'||event.kind==='claimed',check=complete||event.kind==='claim-unmet';
 const introTime=phase==='intro'?seconds:presentation.duration('Toast_Intro');
 const intro=presentation.sample('Toast_Intro',introTime);
 let values=intro,actionTime=seconds;
 const actionName=event.kind==='claim-unmet'?'Toast_Complete_Claim_Unmet':event.kind==='complete'?'Toast_Complete':'Toast_Progress';
 if(phase!=='intro'){
  actionTime=phase==='action'?seconds:presentation.duration(actionName);
  if(event.kind!=='claimed'){
   const action=presentation.sample(actionName,actionTime);
   values=Object.fromEntries([...new Set([...Object.keys(intro),...Object.keys(action)])].map(key=>[key,{...intro[key],...action[key]}]));
  }
 }
 const alpha=phase==='outro'?presentation.sample('Toast_Outro',seconds).Visuals?.['mColor.a']??1:intro.Visuals?.['mColor.a']??1;
 parts.visual.style.opacity=String(reducedMotion?1:clamp(alpha));parts.corner.style.opacity=parts.visual.style.opacity;parts.node.style.setProperty('--quest-toast-x',`${reducedMotion||phase!=='intro'?0:presentation.introOffset(seconds)}px`);
 const revealed=phase!=='intro'&&(reducedMotion||actionTime>=1/60);
 parts.standard.hidden=complete&&revealed;parts.completed.hidden=!(complete&&revealed);parts.full.hidden=!(complete&&revealed);parts.frame.hidden=complete&&revealed;parts.fillHost.hidden=complete&&revealed;
 parts.check.hidden=!(check&&revealed);parts.count.hidden=check&&revealed;
 parts.burst.hidden=reducedMotion||phase!=='action'||!check||actionTime<1/60||actionTime>.683333333333;
 parts.burst.style.opacity=String(clamp(values['Background Burst']?.['mColor.a']??0));
 parts.heading.style.height=`${values['Quest Title']?.mHeight??32}px`;
 parts.heading.style.color=nativeColor(values['Quest Title']||{});
 parts.description.style.color=nativeColor(values['Objective Desc']||{},'mColor',{r:155,g:255,b:255,a:1});
 if(event.kind==='claimed'){parts.description.style.color='rgba(255,204,51,0.8588235378265381)';}
 const ratio=clamp(event.quest.current/event.quest.target);
 // A confirmed endpoint is always used. The missing native custom ProgressMixer is not guessed.
 parts.fillHost.style.clipPath=`inset(0 ${(1-ratio)*100}% 0 0)`;
 parts.node.dataset.phase=phase;
}
