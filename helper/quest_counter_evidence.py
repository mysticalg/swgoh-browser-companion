"""Source-bound co-reported tags and categories; no account requests or counter edits."""
from protocol import decode,first,text


def enemy_death_categories(encounter,wanted,matches):
 """Count actual returned victims, retaining native tags instead of label aliases."""
 counts={};victims=0
 for unit in (encounter or {}).get('units',[]):
  tags=unit.get('categories')
  if not isinstance(tags,list) or not matches(tags,wanted):continue
  victims+=1
  for tag in set(tags):
   if isinstance(tag,str) and tag:counts[tag]=counts.get(tag,0)+1
 return victims,counts


def defense_up_tags(condition,squad,initial):
 """Resolve only exact held owner/skill/rank and direct friendly Defense Up grants.

 These tags accompany the existing client-reported counter. The source proof
 does not assert an ability executed or a saved quest counter advanced.
 """
 if condition.get('kind')!='buff-gain' or condition.get('tag')!='featcounter_armor_buff':return None
 import gac_buff_criteria as native,questskills
 inventory=initial.get(5,[])
 if len(inventory)!=1:return None
 data=native.data();owned={text(decode(raw),1):decode(raw) for raw in decode(inventory[0]).get(1,[])}
 for raw in decode(squad).get(1,[]):
  cell=decode(raw);definition=text(cell,2);base=definition.split(':')[0];unit=owned.get(text(cell,1))
  if base!=condition.get('base') or unit is None or text(unit,2)!=definition:continue
  skills=questskills.skill_tiers(unit)
  if skills is None:return None
  gates=questskills.DATA['units'].get(definition,{})
  def available(reference):
   return (reference.get('requiredTier',1)<=first(unit,19,1)
    and (reference.get('requiredRarity',8) in (0,8) or reference['requiredRarity']<=first(unit,8))
    and reference.get('requiredRelicTier',1)<=first(decode(first(unit,22,b'')),1,1))
  refs=data['unit'].get(definition,{}).get('skillReferences',[])
  for reference in refs:
   skill=reference['id'];ability=data['skill'].get(skill,{}).get('abilityReference')
   if not ability:continue
   skill_gates=[r for r in gates.get('skills',[]) if r['skillId']==skill]
   ability_gates=[r for r in gates.get('abilities',[]) if r['abilityId']==ability]
   if len(skill_gates)!=1 or len(ability_gates)!=1:continue
   reference=ability_gates[0]
   if (not available(skill_gates[0]) or not available(reference) or reference.get('requiredSkillTier')!=-1
       or reference.get('unlockRecipeId') or reference.get('inheritMappingId')):continue
   # Native legacy ranks omit an unupgraded skill. Absent=-1 is the base
   # ability; protocol 0 selects ability.tier[0] (display rank 2). The GAC
   # proof helper instead numbers the base 0, so translate only at its boundary.
   tier=skills.get(skill,-1)
   if type(tier) is not int or not -1<=tier<len(data['skill'][skill].get('tier',[])):continue
   provider=dict(unit=base,ability=ability,skill=skill)
   proof=native.proof(provider,dict(skills={skill:tier+1}),condition['tag'],data['unit'][definition].get('categories',[]))
   if not proof:continue
   tags=set.intersection(*[{r['tag'] for r in data['effect'][identity].get('descriptiveTag',[]) if not r.get('exclude')} for identity in proof['effects']])
   if condition['tag'] not in tags:continue
   return dict(proof,tags=sorted(tags),protocolTier=tier,displayRank=tier+2)
 return None
