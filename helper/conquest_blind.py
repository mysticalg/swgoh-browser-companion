"""Blind feat admission from owned ranks and the node's native enemy preview."""
import copy
from protocol import decode,first,text,field

TAG='featcounter_blind_debuff'
def applies(strategy):return strategy.get('kind')=='effect-criteria' and strategy.get('tag')==TAG

def has_work(initial):
 import conquest,conquest_feats
 quote=conquest.overview(initial)
 return quote['joined'] and any(not f['claimed'] and not f['ready'] and applies(conquest_feats.condition(f)) for f in quote.get('feats',[]))

def safe_grant(effect,path,data):
 # Cassian's copy requires an existing enemy Blind. A possible graph branch
 # is not proof of that context. These paths stay unavailable until supported.
 for identity in path[1:]:
  row=data['effect'][identity]
  if any(p.startswith('CONTEXTUAL_') for p in row.get('param',[])) or row.get('contextIndex'):return False
 for target in effect.get('target',[]):
  if (any(target.get(k) for k in ('unitClass','forceAlignment','statValue','requiredActiveEffectTagCriteria','requiredCategory'))
      or any(not r.get('exclude') for r in target.get('activeEffectTagCriteria',[]))
      or target.get('id') or target.get('excludeSelectedTarget') or target.get('healthState',2)!=2
      or target.get('battleDeploymentState',2)!=2 or target.get('unitSelect')==4):return False
 return True

def preview(session,node):
 status=decode(first(session._initial,71,b''))
 if getattr(session,'_conquest_feat_enemy_context',None)!=(text(status,6),first(status,7)):return None
 return getattr(session,'_conquest_feat_enemies',{}).get(node['id'])

def refresh(session,profile,quote):
 """Read previews once per current event/difficulty/node set; no battle writes."""
 import conquest,conquest_feats
 feats=[f for f in quote.get('feats',[]) if not f['claimed'] and not f['ready'] and applies(conquest_feats.condition(f))]
 if not feats:return
 context=(quote['event'],quote['difficulty'])
 if getattr(session,'_conquest_feat_enemy_context',None)!=context:
  session._conquest_feat_enemy_context=context;session._conquest_feat_enemies={};session._conquest_feat_preview_reads=set()
 states=conquest.progress_map(session._initial);frontier={n['id'] for n in quote.get('frontier',[])}
 difficulty=conquest.DATA['definitions'][quote['definition']]['difficulties'][str(quote['difficulty'])]
 for sector in difficulty['sectors']:
  nodes=[conquest.node_row(quote['definition'],quote['difficulty'],sector['id'],n,states.get((sector['id'],n['id']),1)) for n in sector['nodes'] if n['type'] in (1,5,6)]
  nodes=[n for n in nodes if (states.get((sector['id'],n['node']),1)>=4 or n['id'] in frontier) and any(conquest_feats.applies(f,n) for f in feats)]
  key=(sector['id'],tuple(n['id'] for n in nodes))
  retry_key=(key,int(profile['serverTime']//900))
  if not nodes or key in session._conquest_feat_preview_reads or retry_key in session._conquest_feat_preview_reads:continue
  previous={n['id']:getattr(session,'_conquest_previews',{}).get(n['id']) for n in nodes}
  session.rpc('ConquestRpc','GetConquestDynamicPreview',field(1,conquest.compiled(quote['definition'],quote['difficulty'],sector['id']))+b''.join(field(2,n['node']) for n in nodes))
  complete=True
  for n in nodes:
   session._conquest_feat_enemies.pop(n['id'],None)
   raw=getattr(session,'_conquest_previews',{}).get(n['id'])
   if not raw or raw is previous[n['id']] or raw.get(1)!=[n['id'].encode()]:complete=False;continue
   enemies=[]
   for encoded in raw.get(2,[]):
    row=decode(encoded);item=decode(first(row,1,b''));base=text(item,1).split(':')[0]
    meta=conquest.conquest_combat.UNITS.get(base,{})
    if len(item.get(1,[]))!=1 or first(item,2)!=2 or not meta.get('categories'):enemies=[];break
    enemies.append(dict(base=base,categories=list(meta['categories'])))
   if enemies:session._conquest_feat_enemies[n['id']]=enemies
   else:complete=False
  session._conquest_feat_preview_reads.add(key if complete else retry_key)

def matches(provider,victims):
 import conquest_combat as combat
 return bool(victims) and any(combat.target_matches(t,v,provider['owner']) for grant in provider['effects'] for t in grant['targets'] for v in victims)

def preparation_quote(session,profile,quote,feat,credit_limit,*,requirements_only=False):
 """Small native rank 2–4 chain, only for an owned actor and matching node."""
 import conquest,conquest_combat as combat,questskills
 from smart_snapshot import encode
 strategy=conquest.conquest_feats.condition(feat)
 if not applies(strategy) or credit_limit<=0 and not requirements_only:return None
 inv=decode(first(session._initial,5,b''));data=combat.catalogue.data();choices=[]
 states=conquest.progress_map(session._initial)
 difficulty=conquest.DATA['definitions'][quote['definition']]['difficulties'][str(quote['difficulty'])]
 nodes=[conquest.node_row(quote['definition'],quote['difficulty'],s['id'],n,states.get((s['id'],n['id']),1)) for s in difficulty['sectors'] for n in s['nodes'] if n['type'] in (1,5,6) and states.get((s['id'],n['id']),1)>=4]
 nodes=[n for n in nodes if not n['requirement'] and n['energy'] is not None and conquest.conquest_feats.applies(feat,n) and preview(session,n)]
 if not nodes:return None
 for raw in inv.get(1,[]):
  unit=decode(raw);definition=text(unit,2);base=definition.split(':')[0]
  for ref in data['unit'].get(definition,{}).get('abilityReferences',[]):
   ability=data['ability'].get(ref['id'],{})
   if not combat.grants(ref['id'],len(ability.get('tier',[])),TAG,3):continue
   for skill in combat.skill_index().get(ref['id'],[]):
    for rank in (2,3,4):
     item=questskills.quote(session._initial,profile,rank,credit_limit,base_filter=base,skill_filter=skill,requirements_only=requirements_only)
     if not item:continue
     future=copy.deepcopy(unit);future[16]=[r for r in unit.get(16,[]) if text(decode(r),1)!=skill]+[field(1,skill)+field(2,rank-2)]
     simulated=dict(session._initial);future_inv=dict(inv);future_inv[1]=[encode(future) if text(decode(r),1)==item['unitId'] else r for r in inv.get(1,[])]
     simulated[5]=[encode(future_inv)]
     providers=[p for p in combat.providers(simulated,strategy) if p['owner']==item['unitId'] and p['skill']==skill]
     eligible=next((n for n in nodes if any(matches(p,preview(session,n)) for p in providers) and conquest.squad(session,quote,n,extra_rules=[dict(mandatoryRosterUnit=[dict(id=base,slot=-1)])])),None)
     if eligible:choices.append(dict(item,featId=feat['id'],nodeId=eligible['id']));break
 return min(choices,key=lambda r:(r['credits'],len(r['steps']),r['base'],r['skillId']),default=None)

def prepare(session,profile,credit_limit,progress,*,quote=None,fund_credits=False):
 """Prepare a usable owned Blind rank before optional upgrades drain credits."""
 import conquest,questskills,credit_policy
 from operation_log import emit
 quote=quote if quote is not None else conquest.overview(session._initial)
 credit_policy.validate(credit_limit,1)
 from rewards import RewardTotals
 results=[];spent=0;crystals=0;error=None;flags={};funded=False;totals=RewardTotals()
 if quote['joined']:
  refresh(session,profile,quote)
  for feat in quote.get('feats',[]):
   if feat['claimed'] or feat['ready'] or not applies(conquest.conquest_feats.condition(feat)):continue
   plan=next((p for p in conquest.feat_plan(session,profile,quote) if p['id']==feat['id']),None)
   if plan and plan['available']:continue
   remaining=credit_policy.remaining(credit_limit,profile,1,spent)
   row=preparation_quote(session,profile,quote,feat,remaining)
   if not row and fund_credits and not funded:
    required=preparation_quote(session,profile,quote,feat,10**12,requirements_only=True)
    nominal=credit_policy.after_spending(credit_limit,spent)
    if required and not required['missingMaterials'] and required['creditsShortfall'] and (nominal==credit_policy.FULL or required['credits']<=nominal):
     import conquest_credits
     profile,recovered=conquest_credits.ensure(session,profile,required['credits'],progress);results.extend(recovered['results']);totals.restore(recovered);crystals+=recovered.get('crystalsSpent',0);funded=True
     if recovered.get('error'):error=recovered['error'];flags=dict(reconciliationNeeded=True,spendingUncertain=True);break
     row=preparation_quote(session,profile,quote,feat,credit_policy.remaining(credit_limit,profile,1,spent))
   if not row:continue
   emit(f"Conquest Blind preparation · {row['name']} · {row['ability']} rank {row['beforeRank']} → {row['rank']}")
   profile,result=questskills.craft_quote(session,profile,row);results.append(result);spent+=result.get('creditsSpent',0);crystals+=result.get('crystalsSpent',0)
   progress(dict(results=list(results),creditsSpent=spent,crystalsSpent=crystals,running=True))
   if result.get('error'):
    error=result['error'];flags={k:result[k] for k in ('reconciliationNeeded','spendingUncertain') if k in result};break
 return profile,dict(results=results,creditsSpent=spent,crystalsSpent=crystals,error=error,running=False,**flags,**totals.snapshot())
