"""Source-backed character ability candidate/typed-target phase ordering.

Native qualification/ownership pools remain explicit caller inputs. Ships,
reinforcements, qualification predicates and callbacks are not inferred here.
"""
from dataclasses import dataclass
from journey_evasion import TargetingResult


@dataclass
class AbilityTargets:
 ally:TargetingResult
 enemy:TargetingResult
 @property
 def evasion_result(self):
  # Unit.SelectUnits1C49101 passes enemy first, ally second to CombineResults.
  return TargetingResult.combine(self.enemy,self.ally)
 @property
 def affected_candidates(self):
  # Unit field268 receives AddRange(ally)1C48DDA then AddRange(enemy)1C48F61.
  return list(self.ally.affected)+list(self.enemy.affected)
 def execution_candidates(self,apply_type,cache):
  if apply_type not in (1,2,3):raise ValueError('Unknown native module application type')
  failed=set(cache.evading[apply_type])
  return [target for target in self.affected_candidates if target not in failed]


def character_targets(modules,ally_pool,enemy_pool,qualify,*,rule_ordered=None):
 """Character SelectUnits1C48B20, using actual module-side pools.

 modules is ordered (module-key,protocol-apply-type) pairs. The runtime uses
 ordinal instance keys so repeated effect IDs remain separate modules.
 qualify(module-key,candidate-pool) must perform CanBeApplied's immunity filter
 and current native target predicates, preserving candidate-pool order for
 single-rule predicates. Explicit rule_ordered(module-key) admits the native
 rule-major order of multiple-rule modules. Duplicate controller occurrences
 require a separate execution path and are still guarded. Contextual and
 CONDITIONAL_FILTER execution gates do not run during this prepass.
 """
 results=[]
 for pool in (list(ally_pool),list(enemy_pool)):
  result=TargetingResult()
  for id,kind in modules:
   targets=list(qualify(id,list(pool)))
   if any(target not in pool for target in targets):raise ValueError('Native qualification returned a unit outside the candidate pool')
   if len(targets)!=len(set(targets)):raise ValueError('Repeated-target module execution is not implemented')
   multiple=False if rule_ordered is None else rule_ordered(id)
   if type(multiple) is not bool:raise ValueError('Native target-rule ordering must be explicit')
   if not multiple and targets!=[target for target in pool if target in targets]:raise ValueError('Restricted native qualification must preserve candidate-pool order')
   result.add(targets,kind)
  results.append(result)
 return AbilityTargets(*results)
