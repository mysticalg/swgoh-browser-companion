import {layoutCantinaLabels} from '../cantina-label-layout.js';
/** A DOM overlay on the PARENT canvas. projectHead must project the current
 * anatomical/native head anchor; reservedRects supplies task/reward/UI bounds. */
export function mountConversationView({host,projectHead,reservedRects=()=>[],onEnabled=()=>{},onPacing=()=>{}}={}){
 if(!host||typeof projectHead!=='function')throw TypeError('Host and actual head projection required');
 const doc=host.ownerDocument,root=doc.createElement('div');root.className='cci-overlay';
 const controls=doc.createElement('div');controls.className='cci-controls';
 const label=doc.createElement('label'),toggle=doc.createElement('input');toggle.type='checkbox';toggle.checked=true;label.append(toggle,doc.createTextNode(' Conversations'));
 const pace=doc.createElement('select');pace.setAttribute('aria-label','Conversation reading pace');
 for(const [value,text] of [['1','Normal pace'],['0.7','Fast pace'],['1.4','Slower pace'],['1.8','Relaxed pace']]){const o=doc.createElement('option');o.value=value;o.textContent=text;pace.append(o);}
 controls.append(label,pace);
 const bubble=doc.createElement('div');bubble.className='cci-bubble';bubble.hidden=true;bubble.setAttribute('role','status');bubble.setAttribute('aria-live','polite');
 const name=doc.createElement('strong'),text=doc.createElement('span'),kind=doc.createElement('small');bubble.append(name,text,kind);
 const line=doc.createElementNS('http://www.w3.org/2000/svg','svg');line.classList.add('cci-leader');line.setAttribute('aria-hidden','true');
 const path=doc.createElementNS(line.namespaceURI,'path');line.append(path);line.hidden=true;root.append(line,bubble);host.append(root);
 const toolbar=doc.querySelector?.('.cantina-toolbar');
 if(toolbar)toolbar.prepend(controls);else root.append(controls);
 let current=null,previous={},dead=false,size=null;
 const change=()=>{onEnabled(toggle.checked);if(!toggle.checked)hide();};const pacing=()=>onPacing(Number(pace.value));toggle.addEventListener('change',change);pace.addEventListener('change',pacing);
 function hide(){current=null;bubble.hidden=true;line.hidden=true;previous={};size=null;text.textContent='';name.textContent='';kind.textContent='';}
 function update({privacy=false,visible=true}={}){
  controls.hidden=privacy||!visible;
  if(dead||!current||privacy||!visible){bubble.hidden=true;line.hidden=true;if(privacy)hide();return;}
  const head=projectHead(current.speaker),width=host.clientWidth,height=host.clientHeight;
  if(!head||head.visible!==true||![head.x,head.y].every(Number.isFinite)){bubble.hidden=true;line.hidden=true;return;}
  bubble.hidden=false;
  if(!size||size.hostWidth!==width||size.hostHeight!==height)size={width:bubble.offsetWidth,height:bubble.offsetHeight,hostWidth:width,hostHeight:height};
  const reserved=[...reservedRects(),controls.getBoundingClientRect()];
  const id=current.speaker.id,placements=layoutCantinaLabels([{id,accountId:id,x:head.x,y:head.y,width:size.width,height:size.height}],{width,height,reserved,previous});
  const p=placements[id];if(!p||p.hidden){bubble.hidden=true;line.hidden=true;return;}
  previous=placements;const left=Math.round(p.x)+'px',top=Math.round(p.y)+'px';if(bubble.style.left!==left)bubble.style.left=left;if(bubble.style.top!==top)bubble.style.top=top;line.hidden=true;
 }
 return {show(intent){if(dead)return;current=intent;size=null;previous={};name.textContent=intent.speaker.displayName||intent.speaker.definition;text.textContent=intent.caption??intent.turn.text;
   kind.textContent=intent.turn.kind==='quote'?'Film quotation':intent.turn.kind==='user-authored'?'Custom characterization':'';
   bubble.title=intent.source?.title||'Original Cantina dialogue';update();},hide,update,
  dispose(){if(dead)return;dead=true;hide();toggle.removeEventListener('change',change);pace.removeEventListener('change',pacing);controls.remove();root.remove();}};
}
