import { ManualBattleSession } from './state.js';
import { PRACTICE_MISSIONS, PRACTICE_NOTICE } from './missions.js';
import { browseMissions } from './catalogue.js';

export function mountManualBattle(host, { onReturn = () => {}, session = new ManualBattleSession(), catalogue = null,
  catalogueError = '', ownedSquad = null, onRosterReturn = null } = {}) {
  if (!host?.attachShadow || host.shadowRoot) throw Error('Use a fresh dedicated mount element');
  const root = host.attachShadow({ mode: 'open' });
  let disposed = false, scene = null, sceneGeneration = 0, sceneEnabled = true, ownerVisible = true;
  const viewport = document.createElement('div');
  const sceneStatus = document.createElement('p'); sceneStatus.className = 'notice';
  let lastDiagnostics = null;
  function stopScene() {
    sceneGeneration++; if (scene) { scene.dispose(); lastDiagnostics=scene.diagnostics(); scene=null; }
    viewport.replaceChildren(); viewport.hidden=true; sceneStatus.textContent='';
  }
  async function syncScene(snapshot) {
    if (snapshot.phase === 'selection' || !sceneEnabled) { stopScene(); return; }
    viewport.hidden=!ownerVisible;
    if (scene) { scene.update(snapshot); return; }
    const generation=++sceneGeneration; sceneStatus.textContent='Loading local 3D assets. Battle controls remain available.';
    try {
      const { createManualBattleScene } = await import('./scene.js');
      if(disposed || generation!==sceneGeneration)return;
      if(!host.isConnected){stopScene();return;}
      scene=createManualBattleScene(viewport, {
        onTarget(id) { try { session.selectTarget(id); render(); } catch(error) { message.textContent=error.message; } },
        onStatus(text) { sceneStatus.textContent=text; }
      });
      scene.setVisible(ownerVisible);
      scene.update(session.snapshot());
    } catch(error) { if(!disposed && generation===sceneGeneration) {viewport.replaceChildren();sceneStatus.textContent=`3D unavailable: ${error.message}. Use the controls below.`;} }
  }
  const style = document.createElement('style');
  style.textContent = `:host{display:block;color:#e8eef8;background:#111b2c;font:16px var(--game-ui-font, sans-serif);border-radius:16px;padding:24px;max-width:1000px;margin:auto}:host([hidden]){display:none}*{box-sizing:border-box}h1,h2{font-family:var(--game-ui-heading-font, sans-serif);color:#ffe29a}button,select{font:inherit;padding:10px;margin:5px;border-radius:8px;border:1px solid #7999ba;background:#203650;color:inherit}button:not(:disabled){cursor:pointer}button:focus-visible,select:focus-visible{outline:3px solid #ffe29a}button:disabled{opacity:.5}.teams{display:grid;grid-template-columns:1fr 1fr;gap:20px}.unit{display:block;padding:12px;border:1px solid #7999ba;margin:8px 0;border-radius:8px;width:100%;text-align:left}.selected{outline:3px solid #ffe29a}progress{display:block;width:100%;accent-color:#6fdfb5}.notice{color:#c4d5e9;line-height:1.5}.active{color:#ffe29a}li{margin:6px 0}@media(max-width:600px){.teams{grid-template-columns:1fr}:host{padding:12px}}`;
  const panel = document.createElement('section');
  style.textContent += 'p,li{overflow-wrap:anywhere}input{font:inherit;padding:10px;margin:5px;border-radius:8px;border:1px solid #7999ba;background:#203650;color:inherit;max-width:100%}select{max-width:100%}input:focus-visible{outline:3px solid #ffe29a}';
  panel.setAttribute('aria-label', 'Manual battle practice');
  const heading=document.createElement('h1'); heading.textContent='Manual battle \u00b7 local practice';
  const notice=document.createElement('p');notice.className='notice';notice.textContent=PRACTICE_NOTICE;
  root.append(style, heading, notice, viewport, sceneStatus, panel);
  function element(tag, text, parent = panel) {
    const node = document.createElement(tag); if (text) node.textContent = text;
    parent.append(node); return node;
  }
  function button(text, action, parent = panel, disabled = false) {
    const node = element('button', text, parent); node.type = 'button'; node.disabled = disabled;
    node.addEventListener('click', () => {
      try { action(); } catch (error) { message.textContent = error.message; }
    });
    return node;
  }
  let message;
  const filters = { campaign: '', difficulty: '', query: '' };
  let selectedMission = '';
  function campaignBrowser() {
    element('h2', 'Real campaign missions · static metadata');
    if (!catalogue) { element('p', catalogueError || 'Campaign data unavailable in this practice-only mount. Use the exported Cantina entry to load the local catalogue.'); return; }
    element('p', catalogue.notice);
    element('p', `Supported: ${catalogue.scope}. Installed data: ${catalogue.version}. Difficulty values are native enums; eligibility is unknown.`);
    const controls = element('div');
    for (const [key, title, values] of [
      ['campaign', 'Campaign filter', [['','All campaigns'],['C01L','Light Side'],['C01D','Dark Side'],['C01H','Cantina']]],
      ['difficulty', 'Difficulty filter', [['','All difficulties'],['4','Normal (4)'],['5','Hard (5)']]],
    ]) {
      const label = element('label', title, controls); const select = element('select', null, label); select.setAttribute('aria-label', title);
      for (const [value,text] of values) { const option=element('option',text,select);option.value=value; }
      select.value=filters[key];select.addEventListener('change',()=>{filters[key]=select.value;render();});
    }
    const label=element('label','Search missions',controls);const search=element('input',null,label);search.type='search';search.value=filters.query;search.setAttribute('aria-label','Search missions');
    search.addEventListener('input',()=>{ const position=search.selectionStart; filters.query=search.value; render(); const next=panel.querySelector('input');next.focus();next.setSelectionRange(position,position); });
    const matches=browseMissions(catalogue,filters);
    element('p',`${matches.length} supported metadata missions match.`);
    if (!matches.length) { element('p','No matching missions. Clear filters to browse supported data.'); return; }
    if (!matches.some(m=>m.id===selectedMission)) selectedMission=matches[0].id;
    const missionLabel=element('label','Real mission ');const select=element('select',null,missionLabel);select.setAttribute('aria-label','Real mission');select.style.maxWidth='100%';
    for(const m of matches){const option=element('option',`${m.mode} · ${m.label} · ${m.id}`,select);option.value=m.id;}
    select.value=selectedMission;select.addEventListener('change',()=>{selectedMission=select.value;render();});
    const mission=matches.find(m=>m.id===selectedMission);
    element('h3',`${mission.mode} · ${mission.label}`);element('p',mission.id);element('p',mission.description);
    element('p',`Native encounter IDs: ${mission.waves.map(w=>w.id).join(', ')}. Enemy wave/unit assignments unavailable; previews below are NOT wave squads.`);
    const previews=element('ul');
    for(const unit of mission.enemyPreviews) element('li',`${unit.definitionId} · ${unit.prefab} · preview identity only; exact campaign model unavailable`,previews);
    if(!mission.enemyPreviews.length) element('p','No enemy preview identities in this node.');
    const blockers=element('ul');for(const text of mission.blockers)element('li',text,blockers);
    button('Native campaign combat unavailable',()=>{},panel,true);
    const provenance=element('details');element('summary','Mission provenance',provenance);
    element('p',JSON.stringify(mission.provenance),provenance).style.overflowWrap='anywhere';
    element('p','Labels resolve exact installed keys through the separately pinned helper localization. Its version is not established; missing labels show their keys.',provenance);
  }
  function render(focusLabel) {
    if (disposed) return;
    const s = session.snapshot(); panel.replaceChildren();
    syncScene(s);
    message = element('p'); message.setAttribute('role', 'alert');
    if (s.phase === 'selection') {
      campaignBrowser();
      if(ownedSquad){
        element('h2','Read-only confirmed owned squad');element('p',ownedSquad.notice);
        if(ownedSquad.source)element('p',`${ownedSquad.source} · observed ${ownedSquad.observedAt}`);
        for(const u of ownedSquad.units)element('p',`${u.name} [${u.baseId}] · ${u.presentation}`);
      }
      element('h2',`${PRACTICE_MISSIONS.length} playable practice missions`);
      const label = element('label', 'Practice mission ');
      const select = element('select', null, label);
      for (const mission of PRACTICE_MISSIONS) {
        const option = element('option', `${mission.name} · ${mission.waves} waves`, select); option.value = mission.id;
      }
      element('p', 'Reconstructed Geonosis presets from engine.js. Fixed Anakin / Ahsoka squad; no account roster.');
      button('Start practice', () => { session.start(select.value); render('Basic attack'); });
      if(onRosterReturn)button('Return to owned roster',()=>{unmount();onRosterReturn();});
      button('Return to owner', leave);
      element('p', 'Practice uses reconstructed target, damage, healing and cooldown assumptions. It does not execute the selected native mission or use the confirmed owned squad.');
    } else {
      const cameraHelp=element('details'); element('summary', 'Camera and display controls', cameraHelp);
      element('p', '3D camera: drag / scroll, or focus canvas and use arrows, + / - and Home. Choose a target below or click its mesh. Tab + Enter selects targets and abilities. Reduced motion freezes poses.', cameraHelp);
      button(sceneEnabled ? 'Use DOM only' : 'Enable 3D', () => { sceneEnabled=!sceneEnabled; render(); }, cameraHelp);
      if(sceneEnabled) button('Reset camera', () => scene?.reset(), cameraHelp);
      const status = element('h2', s.result ? `Practice ${s.result}` : `Wave ${s.wave} · Turn ${s.turn} · ${s.actor.name}`);
      status.setAttribute('role', 'status');
      if (s.order.length) element('p', `Turn order (projected meters only; damage may change it): ${s.order.map((u,i) => `${i === 0 ? 'NOW ' : ''}${u.name} [${u.side}]`).join(' → ')}`, cameraHelp);
      if (s.phase === 'player') {
        element('p', s.actor.kind === 'anakin' ? 'Special: 155% power to all opponents. Cooldown 3 acting turns.' : 'Special: 155% power to selected opponent; heal living allies by 24% max HP. Cooldown 3 acting turns.');
        button('Basic attack', () => { session.act('basic'); render('Basic attack'); });
        button(`Special attack (cooldown ${s.actor.cooldown})`, () => { session.act('special'); render('Basic attack'); }, panel, s.actor.cooldown > 0);
      }
      if (s.phase === 'enemy') button('Resolve enemy turn', () => { session.enemyStep(); render('Basic attack'); });
      if (['player','enemy'].includes(s.phase)) button('Retreat practice', () => { session.retreat(); render('Return to missions'); });
      const teams = element('div'); teams.className = 'teams';
      for (const [title, units] of [['Your squad', s.allies], ['Opponents — choose a target', s.enemies]]) {
        const group = element('div', null, teams); element('h3', title, group);
        for (const unit of units) {
          const text = `#${unit.id} ${unit.name} · ${unit.hp}/${unit.maxHp} HP${unit.hp === 0 ? ' · defeated' : ''}${s.actor?.id === unit.id ? ' · acting' : ''}`;
          const node = unit.side === 'enemy' ? button(text, () => { session.selectTarget(unit.id); render(text); }, group, s.phase !== 'player' || unit.hp === 0) : element('div', text, group);
          node.className = `unit${s.target === unit.id ? ' selected' : ''}`;
          if (unit.side === 'enemy') node.setAttribute('aria-pressed', String(s.target === unit.id));
          const hp = element('progress', null, group); hp.max = unit.maxHp; hp.value = unit.hp; hp.setAttribute('aria-label', `${unit.name} health`);
        }
      }
      if (s.phase === 'result') {
        element('p', 'Local outcome only. Nothing is submitted or saved to an account.');
        if(s.result==='victory' && PRACTICE_MISSIONS[s.mission+1]) button('Next practice mission', () => {const id=PRACTICE_MISSIONS[s.mission+1].id;session.returnToSelection();session.start(id);render('Basic attack');});
        button('Retry practice mission', () => {const id=PRACTICE_MISSIONS[s.mission].id;session.returnToSelection();session.start(id);render('Basic attack');});
        button('Return to missions', () => { session.returnToSelection(); render('Start practice'); });
        if(onRosterReturn)button('Return to owned roster',()=>{unmount();onRosterReturn();});
        button('Return to owner', leave);
      }
      const details = element('details'); element('summary', 'Recent practice actions', details);
      const log = element('ol', null, details); for (const row of s.log) element('li', row, log);
    }
    if (focusLabel) {
      const candidate = [...panel.querySelectorAll('button')].find(b => b.textContent === focusLabel && !b.disabled)
        ?? panel.querySelector('button:not(:disabled)'); candidate?.focus();
    }
  }
  function unmount() { if (disposed) return; disposed = true; stopScene(); session.close(); root.replaceChildren(); }
  function leave() { unmount(); onReturn(); }
  render();
  return Object.freeze({ unmount,
    diagnostics: () => scene?.diagnostics() ?? lastDiagnostics,
    snapshot: () => session.snapshot(),
    setVisible(value) { ownerVisible=Boolean(value); viewport.hidden=!ownerVisible; scene?.setVisible(value); }
  });
}
