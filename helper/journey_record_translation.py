"""Native record filter/translation for verified simple0.41.1 record types.

No records or flags are inferred from a desired battle outcome. Native server
logging flags are explicit current observations, separate from local logging.
"""
from dataclasses import dataclass
from copy import deepcopy
from journey_results import EncounterEndedRecord,UnsupportedResult,_integer,_text
from journey_round_end_stage import RoundIncrementRecord
from journey_final_state import encounter_index,invariant_single

VERSION='0.41.1:e3_sd4ruRxmH3SwIiNsItA'

_previous_combat_records={name:globals().get(name) for name in
 ('ConditionRecord','AbilityRecord','AutoToggleRecord','ManualSelectRecord','ManualAbilityRecord',
  'EncounterStartedRecord','DamageRecord','DestroyRecord','RecoveryRecord','OpeningMoveRecord','UntranslatedRecord')}

@dataclass(frozen=True)
class ConditionRecord:
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class AbilityRecord:
 source_unit_id:str
 ability_id:str
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class AutoToggleRecord:
 auto_battle_on:bool
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class ManualSelectRecord:
 source_unit_id:str|None
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class ManualAbilityRecord:
 source_unit_id:str
 ability_id:str
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class EncounterStartedRecord:
 encounter_id:str|None
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class DamageRecord:
 source_unit_id:str
 source_owner:int
 target_unit_id:str
 target_owner:int
 damage:float
 excess_damage:float
 is_crit:bool
 parent_record:object
 timestamp:int
 record_index:int
 target_death_required_for_encounter:bool
 from_cheat:bool=False

@dataclass(frozen=True)
class DestroyRecord:
 source_unit_id:str
 turn_owner:int
 target_unit_id:str
 damage:float
 parent_record:object
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class RecoveryRecord:
 source_unit_id:str
 source_owner:int
 target_unit_id:str
 target_owner:int
 recovery_type:int
 amount:float
 excess_amount:float
 parent_record:object
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class OpeningMoveRecord:
 current_unit_id:str
 turn_owner:int
 selected_enemy_id:str|None
 selected_ally_id:str|None
 ability_id:str
 timestamp:int
 record_index:int
 from_cheat:bool=False

@dataclass(frozen=True)
class UntranslatedRecord:
 """Known concrete CLR type with unimplemented enabled-field translation."""
 native_type:str

for _name,_previous in _previous_combat_records.items():
 if _previous is not None:globals()[_name]=_previous
del _name,_previous,_previous_combat_records

def _copy_native_record(record,memo):
 # Frozen callback records containing only scalar producer fields cannot
 # change after publication. A native disabled parent logger yields None.
 # Unknown/non-scalar parent objects retain normal deep-copy isolation.
 if all(type(value) in (str,bytes,int,float,bool,type(None)) for value in vars(record).values()):
  return record
 result=object.__new__(type(record));memo[id(record)]=result
 for key,value in vars(record).items():object.__setattr__(result,key,deepcopy(value,memo))
 return result

for _record_type in (DamageRecord,DestroyRecord,RecoveryRecord,OpeningMoveRecord):
 _record_type.__deepcopy__=_copy_native_record
del _record_type

TYPES={ConditionRecord:('BattleConditionRecordDO','LogConditionRecordsToServer',2),AbilityRecord:('BattleAbilityRecordDO','LogAbilityRecordsToServer',1),
 AutoToggleRecord:('BattlePlayerAutoToggleRecordDO','LogPlayerAutoToggleRecordsToServer',7),
 ManualSelectRecord:('BattlePlayerManualSelectRecordDO','LogPlayerManualSelectRecordsToServer',9),
 ManualAbilityRecord:('BattlePlayerManualAbilityRecordDO','LogPlayerManualAbilityRecordsToServer',8),
 EncounterStartedRecord:('BattleEncounterStartedRecordDO','LogEncounterStartedRecordsToServer',11),
 EncounterEndedRecord:('BattleEncounterEndedRecordDO','LogEncounterEndedRecordsToServer',12),
 RoundIncrementRecord:('BattleRoundIncrementedRecordDO','LogRoundIncrementedRecordsToServer',16),
 DamageRecord:('BattleDamageRecordDO','LogDamageRecordsToServer',3),
 DestroyRecord:('BattleDestroyRecordDO','LogDestroyRecordsToServer',15),
 RecoveryRecord:('BattleRecoveryRecordDO','LogRecoveryRecordsToServer',10),
 OpeningMoveRecord:('BattleOpeningMoveRecordDO','LogOpeningMoveRecordsToServer',13)}
FLAGS={row[0]:row[1] for row in TYPES.values()}
FLAGS.update({name:'Log'+stem+'RecordsToServer' for name,stem in (
 ('BattleConditionRecordDO','Condition'),('BattleDamageRecordDO','Damage'),('BattleDestroyRecordDO','Destroy'),
 ('BattleEffectAppliedRecordDO','EffectApplied'),('BattleEffectExpiredRecordDO','EffectExpired'),
 ('BattleEffectRecordDO','Effect'),
 ('BattleOpeningMoveRecordDO','OpeningMove'),
 ('BattleSelectReinforcementRecordDO','SelectReinforcement'),('BattleSummonRecordDO','Summon'),('BattleRecoveryRecordDO','Recovery'))})

_RECOVERY_NAMES={0:'HEALTH',1:'SPEED_FILL',2:'ABILITY_COOLDOWN',3:'SHIELD',
                 4:'ULTIMATE_CHARGE',5:'STAMINA',6:'COUNT',255:'UNDEFINED'}

def _amount(value):
 if type(value) not in (float,int):raise UnsupportedResult('Actual native finite record amount is required')
 return invariant_single(value)


def translate_records(records,*,logging_flags,version):
 """Preserve source list order; filter concrete type BEFORE reading fields.

 Enabled unsupported types fail explicitly. Unknown flags/types never default
 to disabled, and diagnostic fields/FromCheat are not invented protobuf fields.
 """
 if version!=VERSION or type(records) is not tuple or type(logging_flags) is not dict:
  raise UnsupportedResult('Explicit version-matched native records/logging flags are required')
 if set(logging_flags)-(set(FLAGS.values())|{'LogEffectNotFiredRecordsToServer','LogEfficiencyRecordsToServer'}) or any(type(value) is not bool for value in logging_flags.values()):
  raise UnsupportedResult('Actual native server record-logging booleans are required')
 result=[]
 for record in records:
  descriptor=TYPES.get(type(record))
  name=record.native_type if type(record) is UntranslatedRecord else descriptor[0] if descriptor else None
  if name not in FLAGS:raise UnsupportedResult('Native concrete record type is not mapped')
  flag=FLAGS[name]
  if flag not in logging_flags:raise UnsupportedResult('Native server logging flag was not captured: '+flag)
  if not logging_flags[flag]:continue
  if descriptor is None:raise UnsupportedResult('Enabled native record translation is not implemented: '+name)
  timestamp=record.elapsed_time if type(record) is RoundIncrementRecord else record.timestamp
  _integer(timestamp,64);_integer(record.record_index)
  row=dict(recordType=descriptor[2],timestamp=timestamp,recordIndex=record.record_index)
  if type(record) in (AbilityRecord,ManualAbilityRecord):
   _text(record.source_unit_id);_text(record.ability_id)
   row.update(sourceUnitId=record.source_unit_id,abilityId=record.ability_id)
  elif type(record) is AutoToggleRecord:
   if type(record.auto_battle_on) is not bool:raise UnsupportedResult('Actual native AutoBattleOn flag is required')
   row['autoBattleOn']=record.auto_battle_on
  elif type(record) is ManualSelectRecord:
   if record.source_unit_id is not None:_text(record.source_unit_id);row['sourceUnitId']=record.source_unit_id
  elif type(record) in (EncounterStartedRecord,EncounterEndedRecord):
   row['encounterIndex']=encounter_index(record.encounter_id)
  elif type(record) in (DamageRecord,DestroyRecord,RecoveryRecord):
   # Native F98A38/F98BB7/F98CAE requires both UnitDOs; owner, parent,
   # FromCheat and TargetDeathRequiredForEncounter remain local diagnostics.
   _text(record.source_unit_id);_text(record.target_unit_id)
   row.update(sourceUnitId=record.source_unit_id,targetUnitIds=(record.target_unit_id,))
   if type(record) is RecoveryRecord:
    if type(record.recovery_type) is not int or not 0<=record.recovery_type<=255:
     raise UnsupportedResult('Actual native recovery enum byte is required')
    row.update(recoveryType=_RECOVERY_NAMES.get(record.recovery_type,str(record.recovery_type)),
               recoveryAmount=_amount(record.amount),excessRecoveryAmount=_amount(record.excess_amount))
   else:
    row['damageAmount']=_amount(record.damage)
    if type(record) is DamageRecord:
     if type(record.is_crit) is not bool:raise UnsupportedResult('Actual native critical record flag is required')
     row.update(excessDamageAmount=_amount(record.excess_damage),isCrit=record.is_crit)
  elif type(record) is OpeningMoveRecord:
   # F99080 reads required current UnitDO and AbilityDO; selected targets
   # are independently nullable. Only enemy enters repeated target IDs.
   _text(record.current_unit_id);_text(record.ability_id)
   row.update(sourceUnitId=record.current_unit_id,abilityId=record.ability_id)
   if record.selected_enemy_id is not None:
    _text(record.selected_enemy_id);row['targetUnitIds']=(record.selected_enemy_id,)
   if record.selected_ally_id is not None:
    _text(record.selected_ally_id);row['allyUnitId']=record.selected_ally_id
  result.append(row)
 return tuple(result)
