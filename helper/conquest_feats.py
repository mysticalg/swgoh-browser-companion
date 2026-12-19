"""Conquest squad conditions only; never invents combat statistics or counters."""
import re
from rewards import CATALOGUE
from events import UNITS

NAMES={name.casefold():base for base,name in CATALOGUE['units'].items()}
NAMES['carson teva']='CARSONTEVA' # Native feat text omits the unit's Captain title.
CATEGORIES={'light side':'alignment_light','dark side':'alignment_dark','empire':'affiliation_empire','hutt cartel':'affiliation_huttcartel','new republic':'affiliation_newrepublic','imperial remnants':'affiliation_imperialremnant','mercenary':'profession_mercenary'}

def condition(feat):
 description=re.sub(r'\[[^\]]*\]','',feat['description']).strip()
 group=re.fullmatch(r'Win (?:\d+ battles? )?with a full squad of (.+?)(?: units)?\.?',description,re.I)
 unit=re.fullmatch(r'Win (?:\d+ battles? )?with (.+?) (in your squad|surviving)\.?',description,re.I)
 if group:
  tag=CATEGORIES.get(group[1].casefold())
  if tag and any(tag in m.get('categories',[]) for m in UNITS.values()):return dict(kind='squad-win',rules=[dict(categoryId=[tag],matchType=2,minimumRequiredUnitQuantity=5,maximumAllowedUnitQuantity=5)],reason=None)
  return dict(kind='unsupported',rules=[],reason='Faction/category metadata is not mapped for this full-squad feat')
 if unit:
  base=NAMES.get(unit[1].casefold())
  if base in UNITS:return dict(kind='unit-survive' if unit[2].casefold()=='surviving' else 'unit-win',rules=[dict(mandatoryRosterUnit=[dict(id=base,slot=-1)])],reason=None)
  return dict(kind='unsupported',rules=[],reason='Required character metadata is not mapped: '+unit[1])
 if re.fullmatch(r'Win the battle with no Tanks in your squad\.?',description,re.I):return dict(kind='no-tanks',rules=[dict(excludeCategoryId=['role_tank'])],reason=None)
 reason='Ability/buff/debuff/kill conditions require supported combat execution; an ordinary win does not establish this feat'
 if 'Challenge Path' in description:reason='Requires the golden Challenge Path; automatic Challenge Path requirements are not implemented'
 if 'data disk' in description:reason='Requires the specified data disk and its combat triggers; automatic execution is not implemented'
 if 'active' in description:reason='Requires the specified active consumable; automatic activation is not implemented'
 return dict(kind='unsupported',rules=[],reason=reason)

def applies(feat,node):
 root=node['id'].rsplit(':',2)[0]
 return feat['scope'] in (root,root+':'+node['sector'],node['id'])

def merge_rules(rules):
 required={};out=[]
 for rule in rules:
  copy=dict(rule);copy.pop('mandatoryRosterUnit',None);out.append(copy)
  for unit in rule.get('mandatoryRosterUnit',[]):
   base=unit['id'].split(':')[0];slot=unit.get('slot',-1);old=required.get(base)
   if old and old.get('slot',-1)>=0 and slot>=0 and old['slot']!=slot:return None
   if old is None or slot>=0:required[base]=dict(id=base,slot=slot)
 if required:out.append(dict(mandatoryRosterUnit=list(required.values())))
 return out

def pause_key(quote,feat):return quote['event'],quote['difficulty'],feat['id']
def stamp(feat,now):return feat['current'],feat['target'],int(now//900)
def paused(session,quote,feat,now):return getattr(session,'_conquest_feat_paused',{}).get(pause_key(quote,feat))==stamp(feat,now)
def pause(session,quote,feat,now):
 values=getattr(session,'_conquest_feat_paused',{});session._conquest_feat_paused=values;values[pause_key(quote,feat)]=stamp(feat,now)

def advances(before,after):
 states={f['id']:f for f in after}
 return [dict(id=f['id'],description=f['description'],before=f['current'],current=states[f['id']]['current'],claimed=states[f['id']]['claimed']) for f in before if f['id'] in states and (states[f['id']]['current']>f['current'] or states[f['id']]['claimed'] and not f['claimed'])]
