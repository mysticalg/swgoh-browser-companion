"""Native record filter/translation for verified simple0.41.1 record types.

No records or flags are inferred from a desired battle outcome. Native server
logging flags are explicit current observations, separate from local logging.
"""
from dataclasses import dataclass
from journey_results import EncounterEndedRecord,UnsupportedResult,_integer,_text
from journey_round_end_stage import RoundIncrementRecord
from journey_final_state import encounter_index

VERSION='0.41.1:e3_sd4ruRxmH3SwIiNsItA'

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
class UntranslatedRecord:
 """Known concrete CLR type with unimplemented enabled-field translation."""
 native_type:str

TYPES={ConditionRecord:('BattleConditionRecordDO','LogConditionRecordsToServer',2),AbilityRecord:('BattleAbilityRecordDO','LogAbilityRecordsToServer',1),
 AutoToggleRecord:('BattlePlayerAutoToggleRecordDO','LogPlayerAutoToggleRecordsToServer',7),
 ManualSelectRecord:('BattlePlayerManualSelectRecordDO','LogPlayerManualSelectRecordsToServer',9),
 ManualAbilityRecord:('BattlePlayerManualAbilityRecordDO','LogPlayerManualAbilityRecordsToServer',8),
 EncounterStartedRecord:('BattleEncounterStartedRecordDO','LogEncounterStartedRecordsToServer',11),
 EncounterEndedRecord:('BattleEncounterEndedRecordDO','LogEncounterEndedRecordsToServer',12),
 RoundIncrementRecord:('BattleRoundIncrementedRecordDO','LogRoundIncrementedRecordsToServer',16)}
FLAGS={row[0]:row[1] for row in TYPES.values()}
FLAGS.update({name:'Log'+stem+'RecordsToServer' for name,stem in (
 ('BattleConditionRecordDO','Condition'),('BattleDamageRecordDO','Damage'),('BattleDestroyRecordDO','Destroy'),
 ('BattleEffectAppliedRecordDO','EffectApplied'),('BattleEffectExpiredRecordDO','EffectExpired'),
 ('BattleEffectRecordDO','Effect'),
 ('BattleOpeningMoveRecordDO','OpeningMove'),
 ('BattleSelectReinforcementRecordDO','SelectReinforcement'),('BattleSummonRecordDO','Summon'),('BattleRecoveryRecordDO','Recovery'))})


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
  result.append(row)
 return tuple(result)
