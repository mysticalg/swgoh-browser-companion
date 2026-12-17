"""Local descriptive-tag counters from executed combat, never quest submissions.

BattleStatController.BattleAbilityExecuted1C2FAE0, BattleEffectExecuted1C2F770.
Ability ApplyEffects18D20E3; base effect ApplyToValidTargets13DF028/13DF08E.
Effect counters are attempts, not confirmed buff gains. Per-unit kills are
recorded only at the native OnUnitKilled checkpoint, never from a victory.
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
 unit_kills:dict=field(default_factory=dict)

 def ability(self,owner,definition):
  if owner.side=='player':add(self.abilities,descriptive(definition.get('descriptiveTag',[])),1)

 def effect(self,owner,definition,attempts,*,creator_source_verified=False):
  # Common13DF028 counts the original module owner, before the concrete
  # damage module independently selects its creator source. Direct callers
  # must still establish that source path rather than guessing attribution.
  if 'SOURCE_OVERRIDE_CREATOR' in definition.get('param',[]) and not creator_source_verified:raise UnsupportedCriteria('Native creator attribution is not implemented')
  if owner.side=='player':add(self.effects,descriptive(definition.get('descriptiveTag',[])),attempts)

 def kill(self,owner):
  # BattleStatController.UnitKilled1C30AC0 increments this killer's UnitStats.
  # Victim category totals belong to a later native aggregation path.
  if owner.side=='player':add(self.unit_kills,[owner.id],1)

 def snapshot(self):
  return dict(abilityExecutions=dict(self.abilities),effectExecutions=dict(self.effects),unitKills=dict(self.unit_kills),complete=False,killCreditsReady=False,source='Committed offline combat replay; effect executions include attempts before chance/resistance outcomes',scope='Basic/special ability counts, effect attempts and damage-path per-unit kill callbacks only; opening counts, other kill paths/category aggregation, full death lifecycle and battle-stat serialization remain unverified')
