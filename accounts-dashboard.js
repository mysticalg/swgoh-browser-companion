// Layout adapter only: existing controls, request handlers and feed remain their owners.
const mounted = new WeakMap();
const TASK_TARGETS = Object.freeze({
  Quests:'questscontrols', Inventory:'inventorypanel', Characters:'collectiondrawer',
  Mods:'inventorypanel', 'Farm mods':'farmcontrols', Ships:'shipcontrols', 'Era Arena':'eraarena',
  'Smart complete':'smartcontrols', 'Galactic War':'warlist', 'Grand Arena':'grandarenacontrols', Conquest:'conquestcontrols', Events:'eventrun',
  Dailies:'rundailies', 'Free rewards':'freeclaims', Guild:'territorycontrols',
  Farming:'farmcontrols', Shop:'shopcontrols', Bronzium:'spendally', Inbox:'inboxsection',
  Statistics:'statisticspanel', Missions:'campaigncontrols',
});
const OVERVIEW = new Set(['altbalanceoverview','wallet','accountenergy','accountscopenote']);
export function dashboardTaskTarget(label) { return TASK_TARGETS[String(label).trim()] || null; }

/** Mount once. Does not fetch, copy account data, change hidden flags, or invoke actions. */
export function mountAccountsDashboard({dialog = globalThis.document?.querySelector('#accountdialog')} = {}) {
  if (!dialog) return null;
  if (mounted.has(dialog)) return mounted.get(dialog);
  const doc=dialog.ownerDocument, win=doc.defaultView;
  const make=(tag,cls,text)=>{const node=doc.createElement(tag);node.className=cls;if(text)node.textContent=text;return node;};
  const moved=new Map(), attributes=new Map(), listeners=[];
  const remember=(node,name,value)=>{
    if(!node)return;
    if(!attributes.has(node))attributes.set(node,new Map());
    if(!attributes.get(node).has(name))attributes.get(node).set(name,node.getAttribute(name));
    if(value===null)node.removeAttribute(name);else if(node.getAttribute(name)!==String(value))node.setAttribute(name,String(value));
  };
  const move=(node,parent)=>{
    if(!node||node.parentNode===parent)return;
    if(!moved.has(node)){const marker=doc.createComment('accounts-dashboard position');node.before(marker);moved.set(node,marker);}
    parent.append(node);
  };
  const on=(node,event,listener,options)=>{node.addEventListener(event,listener,options);listeners.push(()=>node.removeEventListener(event,listener,options));};
  const header=make('div','accounts-dashboard-header');
  const headerActions=make('div','accounts-dashboard-header-actions');header.append(headerActions);
  const toolbar=make('div','accounts-dashboard-toolbar');
  const tabs=make('nav','accounts-dashboard-tabs');tabs.setAttribute('aria-label','Accounts dashboard views');
  const runMetrics=make('div','accounts-dashboard-runmetrics');
  const primary=make('div','accounts-dashboard-primary');
  const content=make('div','accounts-dashboard-content');
  const connection=make('section','accounts-dashboard-connection');connection.setAttribute('aria-label','Connection and helper settings');
  const footer=make('div','accounts-dashboard-footer');
  content.append(connection);toolbar.append(tabs,runMetrics,primary);dialog.append(header,toolbar,content,footer);
  const buttons=new Map();let view='overview',targetId='smartcontrols',frame=null,dead=false;
  for(const [key,label] of [['overview','Overview'],['tasks','Tasks & details'],['connection','Connection']]){
    const button=make('button','accounts-dashboard-tab',label);button.type='button';button.dataset.dashboardView=key;
    on(button,'click',()=>setView(key));tabs.append(button);buttons.set(key,button);
  }
  for(const [label,id] of [['Smart complete','smartcontrols'],['Quests','questscontrols']]){
    const button=make('button','accounts-dashboard-shortcut',label);button.type='button';
    on(button,'click',()=>{
      // Native shortcut is navigation only; spending actions are never proxied.
      const native=[...dialog.querySelectorAll('.helpernav button')].find(b=>dashboardTaskTarget(b.textContent)===id);
      if(native)native.click();else{targetId=id;setView('tasks');}
    });primary.append(button);
  }
  function markCurrent(profile){
    const target=profile.querySelector(`#${targetId}`);
    const top=target&&[...profile.children].find(node=>node===target||node.contains(target));
    for(const child of profile.children){
      const overview=OVERVIEW.has(child.id)||child.matches('.profileheading,.accountmore');
      remember(child,'data-dashboard-area',overview?'overview':child.matches('.helpernav')?'navigation':child.id==='allaccountactions'?'actions':'task');
      remember(child,'data-dashboard-current',child===top?'true':null);
    }
    const activities=profile.querySelector('#activities');
    if(activities){const card=target&&[...activities.children].find(node=>node===target||node.contains(target));for(const child of activities.children)remember(child,'data-dashboard-current',child===card?'true':null);}
    for(const button of profile.querySelectorAll('.helpernav button'))remember(button,'data-dashboard-selected',dashboardTaskTarget(button.textContent)===targetId?'true':null);
  }
  function setView(next){
    view=buttons.has(next)?next:'overview';
    remember(dialog,'data-dashboard-view',view);
    for(const [key,button] of buttons)button.setAttribute('aria-pressed',String(key===view));
    connection.hidden=view!=='connection';
    refresh();
  }
  function refresh(){
    if(dead)return;
    move(dialog.querySelector('.accounthead'),header);
    // scopeControls can create/reinsert these later; adopt without rebuilding them.
    const views=dialog.querySelector('#accountviewcontrols');if(views)move(views,toolbar);
    move(dialog.querySelector('#accountprivacymode')?.closest('.privacytoggle'),headerActions);
    move(dialog.querySelector('#accountclose'),headerActions);
    move(dialog.querySelector('#livecontrolqueue'),header);
    move(dialog.querySelector('#accountinstructions'),connection);
    move(dialog.querySelector('.accountactions'),connection);
    move(dialog.querySelector('#multirunstatus'),connection);
    const profile=dialog.querySelector('#accountprofile');if(profile){move(profile,content);markCurrent(profile);}
    const dock=dialog.querySelector('#operationdock');
    move(dock,footer);
    const metrics=dock?.operationMetrics||dock?.querySelector('.operationmetrics');
    // Only borrow the owner's stable metrics node. Never rebuild values or clocks.
    for(const old of [...runMetrics.children])if(old!==metrics){moved.get(old)?.remove();moved.delete(old);old.remove();}
    move(metrics,runMetrics);
    runMetrics.hidden=!metrics;
    // simplifyCompanion must first finish wrapping connection controls itself.
    if(dialog.classList.contains('simplified')){
      move(dialog.querySelector('#accountlink'),views||headerActions);
      move(dialog.querySelector('#altbalancesrefresh'),views||headerActions);
      move(dialog.querySelector('#accountrefresh'),headerActions);
    }
    const noLog=!footer.querySelector('#operationdock');if(footer.hidden!==noLog)footer.hidden=noLog;
    remember(dialog,'data-dashboard-view',view);
  }
  function schedule(){if(frame===null&&!dead)frame=win.requestAnimationFrame(()=>{frame=null;refresh();});}
  on(dialog,'click',event=>{
    const shortcut=event.target.closest('.helpernav button');
    if(shortcut){const id=dashboardTaskTarget(shortcut.textContent);if(id){targetId=id;win.queueMicrotask(()=>setView('tasks'));}}
    if(event.target.closest('#accountinbox')){targetId='inboxsection';win.queueMicrotask(()=>setView('tasks'));}
    // Inspect/account selection remains the native handler; return to the account summary.
    if(event.target.closest('.altinspect,#viewallaccounts'))win.queueMicrotask(()=>setView('overview'));
  });
  on(dialog,'change',event=>{if(event.target.matches('#accountviewpicker'))setView('overview');});
  const observer=new win.MutationObserver(schedule);
  observer.observe(dialog,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','class']});
  dialog.classList.add('accounts-dashboard');setView('overview');
  const api={refresh,showView:setView,showTask(id){targetId=id;setView('tasks');},destroy(){
    if(dead)return;dead=true;observer.disconnect();if(frame!==null)win.cancelAnimationFrame(frame);for(const remove of listeners)remove();
    // Reverse order matters when a borrowed button's parent is also borrowed.
    for(const [node,marker] of [...moved].reverse()){if(marker.parentNode){marker.replaceWith(node);}else marker.remove();}
    for(const [node,map] of attributes)for(const [name,value] of map)value===null?node.removeAttribute(name):node.setAttribute(name,value);
    for(const node of dialog.querySelectorAll('.accounts-dashboard-resources'))node.remove();
    for(const node of [header,toolbar,content,footer])node.remove();dialog.classList.remove('accounts-dashboard');mounted.delete(dialog);
  }};
  mounted.set(dialog,api);return api;
}

