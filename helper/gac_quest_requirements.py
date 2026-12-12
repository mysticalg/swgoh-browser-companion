"""Read-only Grand Arena quest prerequisites; never execute or confirm a battle."""
import re

def offense_win_requirement(description,owned,resolve_unit):
 match=re.fullmatch(r'Win ([\d,]+) battles? on offense in (?:the )?Grand Arena with (.+?) in your squad\.?',description,re.I)
 if not match:return None
 name=match[2].strip();base=resolve_unit(name)
 return dict(mode='grand-arena',outcome='win',side='offense',wins=int(match[1].replace(',','')),unitName=name,unitDefinition=base,owned=bool(base and base in owned),supported=bool(base))

def blocked_reason(requirement):
 # Participation transport exists, but recording a retreat cannot satisfy wins.
 limitation='Grand Arena battle execution for this criterion needs an eligible tournament attack. Retreats and campaign battles cannot advance this quest.'
 if not requirement:return 'Grand Arena battle execution for this criterion is not mapped to the automatic quest route; complete it in the official game, then refresh.'
 if not requirement['unitDefinition']:return f"Required Grand Arena squad member could not be resolved: {requirement['unitName']}. "+limitation
 if not requirement['owned']:return f"Requires an unlocked {requirement['unitName']} in the attacking squad. "+limitation
 return f"Requires {requirement['wins']} offense wins with {requirement['unitName']} in the attacking squad. "+limitation
