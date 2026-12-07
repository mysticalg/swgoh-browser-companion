"""Local descriptive-tag counters from executed combat, never quest submissions.

BattleStatController.BattleAbilityExecuted1C2FAE0, BattleEffectExecuted1C2F770.
Ability ApplyEffects18D20E3; base effect ApplyToValidTargets13DF028/13DF08E.
These effect counters are attempted executions, not confirmed buff gains/kills.
"""
from dataclasses import dataclass,field

class UnsupportedCriteria(ValueError):pass

def signed32(value):return (value+2147483648)%4294967296-2147483648

def descriptive(rows):
 tags=[]
 for row in rows:
  if row.get('exclude') or not isinstance(row.get('tag'),str) or not row['tag']:raise UnsupportedCriteria('Unverified descriptive-tag mapping')
  tags.append(row['tag'])
 return tags

def add(counts,tags,amount):
 if type(amount)!=int or not 0<=amount<=2147483647:raise UnsupportedCriteria('Invalid native execution count')
 for tag in tags:counts[tag]=signed32(counts.get(tag,0)+amount)

@dataclass
class Criteria:
 abilities:dict=field(default_factory=dict)
 effects:dict=field(default_factory=dict)

 def ability(self,owner,definition):
  if owner.side=='player':add(self.abilities,descriptive(definition.get('descriptiveTag',[])),1)

 def effect(self,owner,definition,attempts):
  # Native SOURCE_OVERRIDE_CREATOR can change attribution; the combat graph
  # validator currently blocks that operation. Never guess its creator here.
  if 'SOURCE_OVERRIDE_CREATOR' in definition.get('param',[]):raise UnsupportedCriteria('Native creator attribution is not implemented')
  if owner.side=='player':add(self.effects,descriptive(definition.get('descriptiveTag',[])),attempts)

 def snapshot(self):
  return dict(abilityExecutions=dict(self.abilities),effectExecutions=dict(self.effects),complete=False,killCreditsReady=False,source='Committed offline combat replay; effect executions include attempts before chance/resistance outcomes',scope='Ability counts cover basic/special moves; opening ability-use counts, complete death/kill tracking and native battle-stat serialization remain unverified')
