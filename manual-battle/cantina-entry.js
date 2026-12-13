import { mountManualBattle } from './ui.js';
import { loadCampaignCatalogue, readConfirmedOwnedSquad, validateCatalogue } from './catalogue.js';
import { ManualRosterState, normalizeRosterProjection } from './roster.js';
import { loadNativeRosterData, validateNativeRosterData } from './roster-data.js';
import { mountRosterManualBattle } from './roster-ui.js';

// Additive owner-facing entry. No automatic-mode state, application imports,
// account writes, persistence, game/helper transport or result callback.
export function createCantinaManualBattleEntry({ buttonHost, battleHost, ownedSquad = null,
  rosterProjection = undefined, rosterDataLoader = loadNativeRosterData,
  onEnter = () => {}, onReturn = () => {}, catalogueLoader = loadCampaignCatalogue } = {}) {
  if (!buttonHost?.append || !battleHost?.append || buttonHost === battleHost) throw Error('Separate entry and battle containers required');
  const ownedProjection = structuredClone(ownedSquad);
  let initialRoster=rosterProjection===undefined?undefined:structuredClone(rosterProjection),rosterEnabled=rosterProjection!==undefined;
  let roster=null,nativeData=null,rosterLoad=null,rosterAbort=null,rosterUpdateSerial=0;
  let accountPinned=false,accountPin=null;
  let openingView=false;
  let currentCatalogue=null,currentCatalogueError='';
  const button = document.createElement('button'); button.type = 'button';
  button.textContent = 'Manual single-player battles';
  const status = document.createElement('span'); status.setAttribute('role', 'status');
  buttonHost.append(button, status);
  let disposed = false, generation = 0, active = null, mount = null, pending = null, entered = false;
  async function ensureRoster(){
    if(roster)return roster;
    if(rosterLoad && !rosterAbort?.signal.aborted)return rosterLoad;
    const abort=new AbortController();rosterAbort=abort;
    const load=(async()=>{
      const data=validateNativeRosterData(await rosterDataLoader({signal:abort.signal}));
      if(disposed || abort.signal.aborted)throw Error('Roster metadata load cancelled');
      const next=new ManualRosterState({nativeData:data});
      if(initialRoster!==undefined)next.update(initialRoster);
      nativeData=data;roster=next;initialRoster=undefined;return roster;
    })();
    rosterLoad=load;
    try{return await load;}finally{if(rosterLoad===load){rosterLoad=null;rosterAbort=null;}}
  }
  function mountCurrent(){
    active?.unmount();mount?.remove();mount=document.createElement('div');battleHost.append(mount);
    if(rosterEnabled && roster && !openingView)active=mountRosterManualBattle(mount,{roster,nativeData,catalogue:currentCatalogue,catalogueError:currentCatalogueError,onReturn:close,onOpeningPractice(){openingView=true;mountCurrent();}});
    else active=mountManualBattle(mount,{catalogue:currentCatalogue,catalogueError:currentCatalogueError,ownedSquad:readConfirmedOwnedSquad(rosterEnabled?null:ownedProjection,currentCatalogue),onReturn:close,
      onRosterReturn:rosterEnabled&&roster?()=>{openingView=false;mountCurrent();}:null});
  }
  function mountWaiting(){
    active?.unmount();mount?.remove();mount=document.createElement('div');battleHost.append(mount);
    const root=mount.attachShadow({mode:'open'}),heading=document.createElement('h2'),notice=document.createElement('p'),back=document.createElement('button');
    heading.textContent='Confirmed roster pending';notice.textContent='No confirmed roster is available for the owner-selected account. You can return while the owner feed is pending.';
    back.type='button';back.textContent='Return to owner';back.addEventListener('click',close);
    root.append(heading,notice,back);mount.style.cssText='display:block;padding:20px;background:#111b2c;color:#e8eef8;border-radius:12px';
    active={isRoster:false,unmount(){back.removeEventListener('click',close);root.replaceChildren();},
      snapshot:()=>({phase:'selection',mode:'waiting-roster',nativePlayable:false,accountId:accountPin,allies:[],enemies:[]}),diagnostics:()=>null,setVisible(value){mount.hidden=!value;}};
  }
  function close() {
    generation++; pending?.abort(); pending = null;
    rosterUpdateSerial++;rosterAbort?.abort();
    openingView=false;
    active?.unmount(); active = null; mount?.remove(); mount = null;
    button.disabled = false; status.textContent = '';
    if (entered) { entered = false; onReturn(); if (!disposed) button.focus(); }
  }
  async function open() {
    if (disposed) throw Error('Manual entry disposed');
    if (entered) return active;
    entered = true; button.disabled = true;
    const serial = ++generation; const controller = new AbortController(); pending = controller;
    try {
      onEnter(); status.textContent = 'Loading local campaign metadata…';
      if(initialRoster!==undefined)normalizeRosterProjection(initialRoster,{});
      let catalogue = null, catalogueError = '';
      try { catalogue = validateCatalogue(await catalogueLoader({ signal: controller.signal })); }
      catch (error) { catalogueError = `Campaign data unavailable: ${error.message}`; }
      if (disposed || serial !== generation) return null;
      let rosterError='';
      if(rosterEnabled){try{await ensureRoster();}catch(error){if(disposed||serial!==generation)return null;rosterError=`Confirmed roster unavailable: ${error.message}. Opening presets remain separate local practice.`;}}
      if(disposed||serial!==generation)return null;
      currentCatalogue=catalogue;currentCatalogueError=catalogueError;mountCurrent();
      pending = null; status.textContent = rosterError;
      return active;
    } catch (error) {
      close(); status.textContent = error.message; throw error;
    }
  }
  const click = () => { open().catch(()=>{}); }; button.addEventListener('click', click);
  async function updateRoster(projection,options={}){
    if(disposed)throw Error('Manual entry disposed');
    // Validate the owner projection before any static metadata request; no
    // account discovery or profile/roster fetch is performed here.
    const input=structuredClone(projection);normalizeRosterProjection(input,nativeData??{});
    if(accountPinned && input!=null && input.accountId!==accountPin)throw Error('Roster update is not for the owner-selected account');
    if(options.expectedAccountId!=null && input!=null && options.expectedAccountId!==input.accountId)throw Error('Roster update does not match the expected account');
    const serial=++rosterUpdateSerial;
    let controller;
    try{controller=await ensureRoster();}catch(error){if(disposed||serial!==rosterUpdateSerial)return {status:'superseded'};throw error;}
    if(disposed||serial!==rosterUpdateSerial)return {status:'superseded'};
    const previous=controller.snapshot().accountId;const snapshot=controller.update(input,options);rosterEnabled=true;
    if(active?.isRoster)active.rosterUpdated(previous);
    else if(entered && !pending && (!openingView||previous!==snapshot.accountId)){openingView=false;mountCurrent();}
    return {status:'updated',roster:snapshot};
  }
  function setAccount(accountId){
    if(disposed)throw Error('Manual entry disposed');
    if(accountId!==null && (typeof accountId!=='string'||!accountId.trim()||accountId.length>128))throw Error('Explicit opaque account identity or null required');
    accountPinned=true;accountPin=accountId;rosterEnabled=true;rosterUpdateSerial++;
    const previous=roster?.snapshot().accountId??null;
    if(initialRoster?.accountId!==accountId)initialRoster=undefined;
    if(roster && previous!==accountId){openingView=false;roster.clear();active?.rosterUpdated?.(previous);}
    if(active && !active.isRoster && (previous!==accountId||!roster)){openingView=false;mountWaiting();status.textContent='Waiting for the owner-selected account roster. No account fetch is performed.';}
    return {status:'account-selected',accountId};
  }
  return Object.freeze({ open, close, snapshot: () => active?.snapshot() ?? null,
    updateRoster,setAccount, rosterSnapshot:()=>roster?.snapshot()??null,
    diagnostics: () => active?.diagnostics() ?? null,
    setVisible: value => active?.setVisible(value),
    dispose() { if (disposed) return; disposed = true; close();roster?.clear();roster=null;nativeData=null;initialRoster=undefined;button.removeEventListener('click', click); button.remove(); status.remove(); },
  });
}
