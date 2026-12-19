"""Read-only Grand Arena quest prerequisites; never execute or confirm a battle."""
import re

def offense_win_requirement(description,owned,resolve_unit):
 match=re.fullmatch(r'Win ([\d,]+) battles? on offense in (?:the )?Grand Arena with (.+?) in your squad\.?',description,re.I)
 if not match:return None
 name=match[2].strip();base=resolve_unit(name)
 return dict(mode='grand-arena',outcome='win',side='offense',wins=int(match[1].replace(',','')),unitName=name,unitDefinition=base,owned=bool(base and base in owned),supported=bool(base))

def native_effect_requirement(description):
 # BattleCriteriaStats already has an admitted native scalar for turn-meter
 # removal. Route this GAC variant through the locked-roster attack planner.
 match=re.fullmatch(r'Remove Turn Meter ([\d,]+) times? in (?:the )?Grand Arena\.?',description,re.I)
 if match:
  return dict(mode='grand-arena',outcome='win',nativeEffect='turn_meter_removal',
              count=int(match[1].replace(',','')),supported=True)
 return None

def blocked_reason(requirement):
 # Participation transport exists, but recording a retreat cannot satisfy wins.
 limitation='Grand Arena battle execution for this criterion needs an eligible tournament attack. Retreats and campaign battles cannot advance this quest.'
 if not requirement:return 'Grand Arena battle execution for this criterion is not mapped to the automatic quest route; complete it in the official game, then refresh.'
 if not requirement['unitDefinition']:return f"Required Grand Arena squad member could not be resolved: {requirement['unitName']}. "+limitation
 if not requirement['owned']:return f"Requires an unlocked {requirement['unitName']} in the attacking squad. "+limitation
 return f"Requires {requirement['wins']} offense wins with {requirement['unitName']} in the attacking squad. "+limitation
