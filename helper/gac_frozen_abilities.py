"""Native ability level from the exact frozen definition and recorded skill.

UnitDO.GetAbilityLevel 1074f80..1075035 returns level1 for a missing skill
when IsAbilityUnlocked 1075730 accepts its base reference. A recorded skill
returns skillTier-requiredSkillTier+1. Catalogue index is level minus one.
No mutable inventory rank or upgrade is substituted into the frozen roster.
"""
import gac_buff_criteria as catalogue

def admitted(provider,unit):
 data=catalogue.data();definition=data['unit'].get(unit.get('definition'),{})
 reference=next((r for r in definition.get('abilityReferences',[]) if r['id']==provider['ability']),None)
 skill=data['skill'].get(provider.get('skill'),{})
 if not reference or skill.get('abilityReference')!=provider['ability']:return None
 if reference.get('unlockRecipeId') or reference.get('inheritMappingId') not in ('','1','2','3','4'):return None
 if reference.get('requiredTier',1)>unit.get('gear',0) or reference.get('requiredRarity',1)>definition.get('rarity',0) or reference.get('requiredRelicTier',1)>1:return None
 required=reference.get('requiredSkillTier',-1);skills=unit.get('skills')
 if type(required) is not int or not isinstance(skills,dict):return None
 recorded=skills.get(provider['skill'])
 if provider['skill'] in skills:
  if type(recorded) is not int or recorded<required:return None
  index=recorded-required
 else:
  if required!=-1:return None
  index=0
 if index<0 or index>len(data['ability'].get(provider['ability'],{}).get('tier',[])):return None
 return dict(unit,skills=dict(skills,**{provider['skill']:index}),nativeRecordedSkillTier=recorded,abilityCatalogueTier=index,abilityTierSource='locked-skill' if recorded is not None else 'native-unlocked-base')
