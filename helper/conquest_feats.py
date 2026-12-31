"""Conquest squad and owned-tier criteria plans; saved counters prove progress."""
import re
import conquest_combat
from rewards import CATALOGUE
from events import UNITS

NAMES={name.casefold():base for base,name in CATALOGUE['units'].items()}
NAMES['carson teva']='CARSONTEVA' # Native feat text omits the unit's Captain title.
NAMES['the mandalorian & grogu']='GLMANDOGROGU'
CATEGORIES={'light side':'alignment_light','dark side':'alignment_dark','empire':'affiliation_empire','hutt cartel':'affiliation_huttcartel','new republic':'affiliation_newrepublic','imperial remnants':'affiliation_imperialremnant','mercenary':'profession_mercenary'}
CATEGORIES.update({'sith':'profession_sith','geonosians':'species_geonosian','mandalorians':'affiliation_mandalorian','old republic':'affiliation_oldrepublic','bad batch':'affiliation_badbatch','nightsisters':'affiliation_nightsisters','galactic republic':'affiliation_republic','isb':'affiliation_imperialsecuritybureau'})
CATEGORIES.update({'imperial troopers':'affiliation_imperialtrooper','galactic republic jedi':'affiliation_galactic_republic_jedi'})

def named_units(description):
 value=description.casefold().strip()
 if value in NAMES:return [NAMES[value]]
 for name in sorted(NAMES,key=len,reverse=True):
  if not value.startswith(name):continue
  tail=value[len(name):]
  for separator in (', and ', ', ', ' and '):
   if tail.startswith(separator):
    rest=named_units(tail[len(separator):])
    if rest and 1+len(rest)<=5:return list(dict.fromkeys([NAMES[name]]+rest))
 return None

def condition(feat):
 combat=conquest_combat.condition(feat)
 if combat:return combat
 description=re.sub(r'\[[^\]]*\]','',feat['description']).strip()
 group=re.fullmatch(r'Win (?:\d+ battles? )?with a full squad of (.+?)(?: units)?(?: surviving)?\.?',description,re.I)
 unit=re.fullmatch(r'Win (?:\d+ battles? )?with (.+?) (in your squad|surviving)\.?',description,re.I)
 counted=re.fullmatch(r'Win (?:\d+ battles? )?with at least ([1-5]) (.+?)(?: in your squad| surviving)?\.?',description,re.I)
 if re.fullmatch(r'Defeat at least \d+ enemies on the golden Challenge Path\.?',description,re.I):return dict(kind='challenge-path',rules=[],reason=None)
 if counted:
  tag=CATEGORIES.get(counted[2].casefold())
  if tag:return dict(kind='category-count',rules=[dict(categoryId=[tag],matchType=2,minimumRequiredUnitQuantity=int(counted[1]),maximumAllowedUnitQuantity=5)],reason=None)
 if group:
  tag=CATEGORIES.get(group[1].casefold())
  if tag and any(tag in m.get('categories',[]) for m in UNITS.values()):return dict(kind='squad-win',rules=[dict(categoryId=[tag],matchType=2,minimumRequiredUnitQuantity=5,maximumAllowedUnitQuantity=5)],reason=None)
  return dict(kind='unsupported',rules=[],reason='Faction/category metadata is not mapped for this full-squad feat')
 if unit:
  bases=named_units(unit[1])
  if bases and all(base in UNITS for base in bases):return dict(kind='unit-survive' if unit[2].casefold()=='surviving' else 'unit-win',rules=[dict(mandatoryRosterUnit=[dict(id=base,slot=-1) for base in bases])],reason=None)
  return dict(kind='unsupported',rules=[],reason='Required character metadata is not mapped: '+unit[1])
 trio=re.fullmatch(r'Win \d+ battles with (.+?)\.?',description,re.I)
 if trio:
  bases=named_units(trio[1])
  if bases and all(b in UNITS for b in bases):return dict(kind='unit-win',rules=[dict(mandatoryRosterUnit=[dict(id=b,slot=-1) for b in bases])],reason=None)
 if re.fullmatch(r'Win the battle with no Tanks in your squad\.?',description,re.I):return dict(kind='no-tanks',rules=[dict(excludeCategoryId=['role_tank'])],reason=None)
 reason='Ability/buff/debuff/kill conditions require supported combat execution; an ordinary win does not establish this feat'
 if 'Challenge Path' in description:reason='Requires the golden Challenge Path; automatic Challenge Path requirements are not implemented'
 if 'data disk' in description:reason='Requires the specified data disk and its combat triggers; automatic execution is not implemented'
 if 'active' in description:reason='Requires the specified active consumable; automatic activation is not implemented'
 return dict(kind='unsupported',rules=[],reason=reason)

def applies(feat,node):
 root=node['id'].rsplit(':',2)[0]
 return feat['scope'] in (root,root+':'+node['sector'],node['id']) and ('golden Challenge Path' not in feat.get('description','') or node.get('style')==2)

def merge_rules(rules):
 required={};out=[]
 for rule in rules:
  copy=dict(rule);copy.pop('mandatoryRosterUnit',None);out.append(copy)
  for unit in rule.get('mandatoryRosterUnit',[]):
   base=unit['id'].split(':')[0];slot=unit.get('slot',-1);old=required.get(base)
   if old and old.get('slot',-1)>=0 and slot>=0 and old['slot']!=slot:return None
   if old is None or slot>=0:required[base]=dict(id=base,slot=slot)
 if required:out.append(dict(mandatoryRosterUnit=sorted(required.values(),key=lambda u:u.get('slot',-1)<0)))
 return out

def pause_key(quote,feat):return quote['event'],quote['difficulty'],feat['id']
def stamp(feat,now):
 version='owned-conquest-survivors-v4' if feat.get('description') and condition(feat)['kind']=='unit-survive' else 'owned-conquest-criteria-v3-current-path-tags'
 return feat['current'],feat['target'],int(now//900),version
def paused(session,quote,feat,now):return getattr(session,'_conquest_feat_paused',{}).get(pause_key(quote,feat))==stamp(feat,now)
def pause(session,quote,feat,now):
 values=getattr(session,'_conquest_feat_paused',{});session._conquest_feat_paused=values;values[pause_key(quote,feat)]=stamp(feat,now)

def advances(before,after):
 states={f['id']:f for f in after}
 return [dict(id=f['id'],description=f['description'],before=f['current'],current=states[f['id']]['current'],claimed=states[f['id']]['claimed']) for f in before if f['id'] in states and (states[f['id']]['current']>f['current'] or states[f['id']]['claimed'] and not f['claimed'])]
