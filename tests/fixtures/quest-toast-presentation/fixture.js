import '../../../quest-toast.css';
import {mountQuestToasts} from '../../../quest-toast.js';
import {setPrivacyMode} from '../../../privacy-mode.js';
let clock=100000;let api;const cues=[];
window.addEventListener('swgoh:quest-toast-cue',event=>cues.push(event.detail));
const quests=(current=0)=>[
 {id:'droids',name:'Droid Victory',description:'Win 10 battles with a full squad of Droids',target:10,current,ready:false},
 {id:'arena',name:'A Greater Challenge',description:'Complete the confirmed arena objective',target:10,current,ready:false},
 {id:'locked',name:'The Next Step',description:'Finish the objective; claim requirements remain unmet',target:10,current,ready:false},
 {id:'bonus',name:'Daily Progress',description:'Complete the daily objective',target:10,current,ready:false},
];
function status(revision,rows=quests(),account='111222333'){
 return {accountBalances:{accounts:[{allyCode:account,name:account==='111222333'?'First account':'Second account',questToasts:{source:'confirmed-objectives',complete:true,allyCode:account,revision:`fixture:${revision}`,timestamp:revision,quests:rows}}]}};
}
function send(status){window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status}}));}
function mount(){api?.destroy();clock=100000;api=mountQuestToasts({now:()=>clock});cues.length=0;return api;}
window.toastFixture={
 mount,send,status,quests,cues,
 at(elapsed){clock=100000+elapsed;api.refresh();},
 tick(ms){clock+=ms;api.refresh();},
 burst(){send(status(1));send(status(1,quests(),'444555666'));const q=quests();q[0].current=3;q[1]={...q[1],current:10,ready:true};q[2]={...q[2],current:10,claimBlocked:'Verified claim prerequisite is unmet'};q[3].current=2;send(status(2,q));send(status(2,[{...quests()[0],current:4}],'444555666'));},
 modal(open){open?document.querySelector('dialog').showModal():document.querySelector('dialog').close();api.refresh();},
 privacy:setPrivacyMode,
 destroy(){api.destroy();},
 inspect(){return {queued:api.element.dataset.queued,hidden:api.element.hidden,active:[...api.element.querySelectorAll('.questtoast')].map(n=>({state:n.dataset.state,account:n.dataset.account,phase:n.dataset.phase,title:n.querySelector('strong').textContent}))};},
};
mount();window.toastFixture.ready=true;

