"""Native main-squad ordering and tactic validity for offline combat replay.

Build0.41.1: SquadDO.AddSquadCell10688D0/SortByCellIndex1068BB0,
BattleUnitsController.AssignSquad1D7EB00; shared IsTargetValid19A8EB0.
This does not choose AI actions, emulate weighted targeting or own RNG draws.
"""
from dataclasses import dataclass

class UnsupportedTargeting(ValueError):pass

# Both native translators1066570/1D914A0 and BattleDataDO.Factory.Get's
# inline switch1D90282 map protocol OVERKILL(3) to RANDOM(0) in this build.
# Internal OVERKILL(2) is a distinct, still-guarded tactic; do not ordinal-map.
PROTO_TACTICS={1:0,2:1,3:0,4:4}
SHARED_VALIDITY={0,1,3,4}
DATA_VERSION='0.41.1:e3_sd4ruRxmH3SwIiNsItA'

def pve_configuration(version,battle_type,*,manual=False):
 # Context.Factory's case PVE(1)->provider1F8, PveModule18530F0 and
 # UnitsControllerModule1D87E10. GameConstants read-only snapshot0.41.1:
 # auto16D8=TARGET_RANDOM_WEIGHTED_SWITCH, manual1728=TARGET_FIXED_SLOT.
 # These defaults establish validity only, not weighted choice or RNG order.
 if version!=DATA_VERSION or type(battle_type)!=int or battle_type!=1:raise UnsupportedTargeting('Native player targeting configuration is not verified for this data version/battle type')
 return dict(tactic=3 if manual else 4,weightSet='default_pve',source='Native0.41.1 PvE GameConstants snapshot',manual=bool(manual))

def tactic(value,*,protocol=False):
 if type(value)!=int:raise UnsupportedTargeting('Native targeting tactic is absent')
 if protocol:
  if value not in PROTO_TACTICS:raise UnsupportedTargeting('Unknown protocol targeting tactic')
  value=PROTO_TACTICS[value]
 if value==2:raise UnsupportedTargeting('Overkill tactic needs native view/death-state validity')
 if value not in SHARED_VALIDITY:raise UnsupportedTargeting('Unknown native targeting tactic')
 return value

def valid(unit):
 # Native predicate tests the stored integer HP and HasFled only. Deployed,
 # selectable and squad-role flags are not additional tests in this leaf.
 return unit is not None and not unit.fled and unit.health>0

def creation_order(cells):
 slots=set();ids=set();rows=[]
 for cell in cells:
  id=cell.get('id');slot=cell.get('slot');role=cell.get('role')
  if not isinstance(id,str) or not id or id in ids:raise UnsupportedTargeting('Ambiguous native squad cell identity')
  if type(slot)!=int or not 0<=slot<=2147483647 or slot in slots:raise UnsupportedTargeting('Native squad slot order is ambiguous')
  if type(role)!=int or role not in (1,2,3,4,5):raise UnsupportedTargeting('Native squad cell role is unknown')
  ids.add(id);slots.add(slot)
  # SquadDO sorts cells before AssignSquad creates controllers, including
  # reserves. Duplicate indices are guarded: native List.Sort has no stable ties.
  rows.append((slot,id))
 return [id for _,id in sorted(rows)]

def main_order(cells):
 # AssignSquad adds only non-reinforcement controllers to the main side list.
 roles={c.get('id'):c.get('role') for c in cells}
 return [id for id in creation_order(cells) if roles[id]!=5]

@dataclass
class TargetingLayout:
 members:dict
 tactics:dict

 @classmethod
 def build(cls,units,cells_by_side,tactics):
  if set(cells_by_side)!={'player','opponent'} or set(tactics)!=set(cells_by_side):raise UnsupportedTargeting('Both native side configurations are required')
  ids=[c.get('id') for rows in cells_by_side.values() for c in rows]
  if len(ids)!=len(set(ids)) or set(ids)!=set(units):raise UnsupportedTargeting('Native squad cells do not match combat units')
  for side,cells in cells_by_side.items():
   if any(units[c['id']].side!=side or units[c['id']].squad_role!=c.get('role') for c in cells):raise UnsupportedTargeting('Native squad role/side changed')
  return cls({side:main_order(cells) for side,cells in cells_by_side.items()},{side:tactic(value) for side,value in tactics.items()})

 def enemy_order(self,units,owner):
  if owner not in units or owner not in self.members.get(units[owner].side,[]):raise UnsupportedTargeting('Owner is not in a native main-squad list')
  side=units[owner].side
  return list(self.members['opponent' if side=='player' else 'player'])

 def pool(self,units,owner):
  tactic(self.tactics[units[owner].side])
  return [id for id in self.enemy_order(units,owner) if valid(units[id])]
