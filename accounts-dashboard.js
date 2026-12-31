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
export const SUMMARY_LAYOUT_STORAGE_KEY='swgoh:accounts-summary-layout:v1';
export const DASHBOARD_LOG_HEIGHT_STORAGE_KEY='swgoh:accounts-summary-log-height:v1';
export function normalizeDashboardLogHeight(value){return typeof value==='number'&&Number.isFinite(value)&&value>0?Math.max(100,Math.min(1200,Math.round(value))):null;}
const SUMMARY_DEFAULTS=Object.freeze({layout:'grid',columns:'auto',density:'compact',resources:'essentials',log:'bottom'});
const SUMMARY_OPTIONS=Object.freeze({layout:['grid','list'],columns:['auto','2','3','4','5','6'],density:['compact','comfortable'],resources:['essentials','all'],log:['bottom','side']});
export function normalizeSummaryLayout(value){
  const source=value&&typeof value==='object'&&!Array.isArray(value)?value:{};
  return Object.fromEntries(Object.entries(SUMMARY_DEFAULTS).map(([key,fallback])=>[key,SUMMARY_OPTIONS[key].includes(source[key])?source[key]:fallback]));
}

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
  const logDivider=make('div','accounts-dashboard-log-resize');
  logDivider.tabIndex=0;logDivider.setAttribute('role','separator');logDivider.setAttribute('aria-orientation','horizontal');logDivider.setAttribute('aria-label','Resize live output log');
  logDivider.title='Drag to resize the log. Arrow keys change height; double-click restores Auto.';
  footer.append(logDivider);
  content.append(connection);toolbar.append(tabs,runMetrics,primary);dialog.append(header,toolbar,content,footer);
  let summaryLayout=normalizeSummaryLayout();
  try{summaryLayout=normalizeSummaryLayout(JSON.parse(win.localStorage.getItem(SUMMARY_LAYOUT_STORAGE_KEY)));}catch{}
  const summarySettings=make('details','accounts-summary-settings'),summaryToggle=make('summary','accounts-summary-toggle','Layout settings');
  const summaryCurrent=make('small','accounts-summary-current'),summaryFields=make('div','accounts-summary-fields');
  summaryToggle.append(summaryCurrent);summarySettings.append(summaryToggle,summaryFields);
  const summaryInputs=new Map();
  for(const [key,label,options] of [
    ['layout','Summary layout',[['grid','Grid'],['list','List']]],
    ['columns','Summary columns',[['auto','Auto'],...['2','3','4','5','6'].map(value=>[value,value])]],
    ['density','Summary density',[['compact','Compact'],['comfortable','Comfortable']]],
    ['resources','Summary balances',[['essentials','Key balances'],['all','All balances']]],
    ['log','Summary log position',[['bottom','Bottom'],['side','Side on wide screens']]],
  ]){
    const field=make('label','accounts-summary-field'),captionText=label.replace('Summary ',''),caption=make('span','',captionText[0].toUpperCase()+captionText.slice(1)),select=make('select','');
    select.setAttribute('aria-label',label);select.dataset.summarySetting=key;
    for(const [value,text] of options){const option=make('option','',text);option.value=value;select.append(option);}
    select.value=summaryLayout[key];field.append(caption,select);summaryFields.append(field);summaryInputs.set(key,select);
    on(select,'change',()=>{
      summaryLayout=normalizeSummaryLayout(Object.fromEntries([...summaryInputs].map(([name,input])=>[name,input.value])));
      try{win.localStorage.setItem(SUMMARY_LAYOUT_STORAGE_KEY,JSON.stringify(summaryLayout));}catch{}
      applySummaryLayout();
    });
  }
  const summaryHint=make('small','accounts-summary-hint','Columns fit the available width. Key balances keeps credits, crystals, ship materials and every energy balance. Inspect opens the full account.');
  summaryFields.append(summaryHint);
  let logHeight=null,logBounds={minimum:100,maximum:1200,actual:160},logDrag=null;
  try{logHeight=normalizeDashboardLogHeight(JSON.parse(win.localStorage.getItem(DASHBOARD_LOG_HEIGHT_STORAGE_KEY)));}catch{}
  const logHeightField=make('div','accounts-summary-logheight'),logHeightLabel=make('label','accounts-summary-field','Bottom log height'),logHeightRange=make('input','accounts-summary-logrange');
  logHeightRange.type='range';logHeightRange.step='1';logHeightRange.setAttribute('aria-label','Log height');logHeightLabel.append(logHeightRange);
  const logHeightNumber=make('input','accounts-summary-lognumber');logHeightNumber.type='number';logHeightNumber.step='1';logHeightNumber.setAttribute('aria-label','Log height pixels');
  const logHeightUnit=make('span','','px'),logHeightAuto=make('button','','Auto height'),logHeightNote=make('small','accounts-summary-logheight-note');logHeightAuto.type='button';
  logHeightField.append(logHeightLabel,logHeightNumber,logHeightUnit,logHeightAuto,logHeightNote);summaryFields.append(logHeightField);
  let summaryRows=null;
  const previousStyleAttribute=dialog.getAttribute('style'),previousColumnsStyle=dialog.style.getPropertyValue('--summary-columns'),previousColumnsPriority=dialog.style.getPropertyPriority('--summary-columns'),previousLogHeightStyle=dialog.style.getPropertyValue('--accounts-dashboard-log-height'),previousLogHeightPriority=dialog.style.getPropertyPriority('--accounts-dashboard-log-height');
  const summaryResize=typeof win.ResizeObserver==='function'?new win.ResizeObserver(()=>sizeSummaryColumns()):null;
  const logGeometry=typeof win.ResizeObserver==='function'?new win.ResizeObserver(()=>sizeLog()):null;
  for(const node of [dialog,header,toolbar])logGeometry?.observe(node);
  function saveLogHeight(){try{if(logHeight===null)win.localStorage.removeItem(DASHBOARD_LOG_HEIGHT_STORAGE_KEY);else win.localStorage.setItem(DASHBOARD_LOG_HEIGHT_STORAGE_KEY,JSON.stringify(logHeight));}catch{}}
  function logHeightMessage(text){if(logHeightNote.textContent!==text)logHeightNote.textContent=text;}
  function sizeLog(){
    if(dead||!dialog.clientHeight)return;
    const dock=footer.querySelector('#operationdock'),side=win.getComputedStyle(footer).gridColumnStart==='2';
    remember(dialog,'data-log-resizable',Boolean(dock&&!side));
    logHeightRange.disabled=logHeightNumber.disabled=!dock||side;
    const dividerHidden=!dock||side||dock.classList.contains('collapsed');if(logDivider.hidden!==dividerHidden)logDivider.hidden=dividerHidden;
    if(!dock||side){logHeightMessage(side?'Side log uses the full pane height.':'Log height applies when Live output is visible.');return;}
    const style=win.getComputedStyle(dialog),available=Math.max(0,dialog.clientHeight-(parseFloat(style.paddingTop)||0)-(parseFloat(style.paddingBottom)||0)-header.offsetHeight-toolbar.offsetHeight-3*(parseFloat(style.rowGap)||0));
    const minimum=Math.min(100,Math.max(24,Math.floor(available/2))),reserve=Math.min(win.innerWidth<=650?140:180,Math.max(24,available-minimum));
    const maximum=Math.max(minimum,Math.floor(available-reserve));
    const automatic=Math.max(110,Math.min(160,Math.round(win.innerHeight*.17))),actual=Math.max(minimum,Math.min(maximum,logHeight??automatic));
    logBounds={minimum,maximum,actual};remember(dialog,'data-dashboard-log-height',actual);
    remember(dialog,'data-dashboard-log-height-mode',logHeight===null?'auto':'manual');
    if(dialog.style.getPropertyValue('--accounts-dashboard-log-height')!==`${actual}px`)dialog.style.setProperty('--accounts-dashboard-log-height',`${actual}px`);
    for(const input of [logHeightRange,logHeightNumber]){
      input.min=String(minimum);input.max=String(maximum);
      // Account status and reset timers refresh this geometry while a user is
      // typing. Keep the focused numeric draft until its explicit commit.
      if((input!==logHeightNumber||doc.activeElement!==input)&&input.value!==String(actual))input.value=String(actual);
    }
    logDivider.setAttribute('aria-valuemin',String(minimum));logDivider.setAttribute('aria-valuemax',String(maximum));logDivider.setAttribute('aria-valuenow',String(actual));logDivider.setAttribute('aria-valuetext',`${actual} pixels high`);
    logHeightMessage(`${logHeight===null?'Auto · ':''}${actual}px · drag above Live output to resize. The account pane keeps space.`);
  }
  function setLogHeight(value,save=true){
    logHeight=value===null?null:normalizeDashboardLogHeight(Math.max(logBounds.minimum,Math.min(logBounds.maximum,value)));
    sizeLog();if(save)saveLogHeight();
  }
  on(logHeightRange,'input',()=>setLogHeight(Number(logHeightRange.value)));
  on(logHeightNumber,'change',()=>{setLogHeight(logHeightNumber.value===''?null:Number(logHeightNumber.value));logHeightNumber.value=String(logBounds.actual);});
  on(logHeightAuto,'click',()=>setLogHeight(null));
  on(logDivider,'dblclick',()=>setLogHeight(null));
  on(logDivider,'keydown',event=>{
    if(!['ArrowUp','ArrowDown','Home','End'].includes(event.key))return;
    event.preventDefault();setLogHeight(event.key==='Home'?logBounds.minimum:event.key==='End'?logBounds.maximum:logBounds.actual+(event.key==='ArrowUp'?24:-24));
  });
  on(logDivider,'pointerdown',event=>{
    if(event.button!==0)return;event.preventDefault();
    logDrag={id:event.pointerId,y:event.clientY,height:logBounds.actual};logDivider.setPointerCapture(event.pointerId);dialog.classList.add('resizing-log');
  });
  on(logDivider,'pointermove',event=>{if(logDrag?.id===event.pointerId)setLogHeight(logDrag.height+logDrag.y-event.clientY,false);});
  const finishLogDrag=event=>{if(logDrag?.id!==event.pointerId)return;logDrag=null;dialog.classList.remove('resizing-log');saveLogHeight();if(logDivider.hasPointerCapture(event.pointerId))logDivider.releasePointerCapture(event.pointerId);};
  on(logDivider,'pointerup',finishLogDrag);on(logDivider,'pointercancel',finishLogDrag);on(logDivider,'lostpointercapture',finishLogDrag);
  function sizeSummaryColumns(){
    if(dead||!summaryRows||!summaryRows.clientWidth)return;
    const gap=summaryLayout.density==='compact'?7:12,minimum=summaryLayout.density==='compact'?260:340;
    const capacity=Math.max(1,Math.min(6,Math.floor((summaryRows.clientWidth+gap)/(minimum+gap))));
    const requested=summaryLayout.columns==='auto'?capacity:Number(summaryLayout.columns);
    const columns=summaryLayout.layout==='list'?1:Math.min(requested,capacity);
    remember(dialog,'data-summary-effective-columns',columns);
    if(dialog.style.getPropertyValue('--summary-columns')!==String(columns))dialog.style.setProperty('--summary-columns',columns);
  }
  function applySummaryLayout(){
    for(const [key,value] of Object.entries(summaryLayout))remember(dialog,`data-summary-${key}`,value);
    summaryInputs.get('columns').disabled=summaryLayout.layout==='list';
    summaryCurrent.textContent=`${summaryLayout.layout==='grid'?'Grid':'List'} · ${summaryLayout.layout==='grid'?(summaryLayout.columns==='auto'?'Auto columns':summaryLayout.columns+' columns')+' · ':''}${summaryLayout.density==='compact'?'Compact':'Comfortable'}`;
    sizeSummaryColumns();sizeLog();
  }
  on(win,'resize',sizeSummaryColumns);
  on(win,'resize',sizeLog);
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
    const summaryHeading=dialog.querySelector('#altbalanceoverview .altbalanceheading');
    if(summaryHeading&&summarySettings.parentNode!==summaryHeading)summaryHeading.append(summarySettings);
    const rows=dialog.querySelector('#altbalancerows');
    if(rows!==summaryRows){summaryResize?.disconnect();summaryRows=rows;if(rows)summaryResize?.observe(rows);}
    sizeSummaryColumns();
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
    sizeLog();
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
  dialog.classList.add('accounts-dashboard');applySummaryLayout();setView('overview');
  const api={refresh,showView:setView,showTask(id){targetId=id;setView('tasks');},destroy(){
    if(dead)return;dead=true;logDrag=null;dialog.classList.remove('resizing-log');observer.disconnect();summaryResize?.disconnect();logGeometry?.disconnect();summarySettings.remove();if(frame!==null)win.cancelAnimationFrame(frame);for(const remove of listeners)remove();
    // Reverse order matters when a borrowed button's parent is also borrowed.
    for(const [node,marker] of [...moved].reverse()){if(marker.parentNode){marker.replaceWith(node);}else marker.remove();}
    // scopeControls can create its native views beside the borrowed heading
    // before the first status arrives. Its original marker then belongs to our
    // temporary header; retain the native views (and Link) when removing it.
    const nativeViews=dialog.querySelector('#accountviewcontrols');
    if(nativeViews&&header.contains(nativeViews))dialog.querySelector('.accounthead')?.after(nativeViews);
    for(const [node,map] of attributes)for(const [name,value] of map)value===null?node.removeAttribute(name):node.setAttribute(name,value);
    if(previousColumnsStyle)dialog.style.setProperty('--summary-columns',previousColumnsStyle,previousColumnsPriority);else dialog.style.removeProperty('--summary-columns');
    if(previousLogHeightStyle)dialog.style.setProperty('--accounts-dashboard-log-height',previousLogHeightStyle,previousLogHeightPriority);else dialog.style.removeProperty('--accounts-dashboard-log-height');
    if(previousStyleAttribute===null&&dialog.getAttribute('style')==='')dialog.removeAttribute('style');
    for(const node of dialog.querySelectorAll('.accounts-dashboard-resources'))node.remove();
    for(const node of [header,toolbar,content,footer])node.remove();dialog.classList.remove('accounts-dashboard');mounted.delete(dialog);
  }};
  mounted.set(dialog,api);return api;
}

