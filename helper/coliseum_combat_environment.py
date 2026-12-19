"""Bind current settings and qualified public data before a Coliseum entry.

The only remote read is shared ContentRpc metadata. No battle, inventory
mutation, account snapshot or result submission is performed by this module.
"""
from dataclasses import dataclass,replace

import coliseum_combat_plan as plans
import coliseum_combat_runtime as runner
import coliseum_configuration as configuration
import coliseum_data_qualification as qualification
import coliseum_era_inputs as era_inputs
import coliseum_settings as native_settings
import journey_combat as combat
import journey_source_damage as damage


class UnsupportedEnvironment(ValueError):
    pass


@dataclass(frozen=True)
class Environment:
    targeting: object
    runtime: object
    combat: object
    finish: object
    window: object
    qualification: dict
    data: object

    def run_options(self):
        return dict(targeting_constants=self.targeting, settings=self.runtime,
                    event_window=self.window, finish_settings=self.finish, data=self.data)

    def at_time(self, timestamp):
        """Recheck the same qualified window at the accepted entry's time."""
        _require(type(timestamp) is int and timestamp >= self.window.server_time,
                 'The accepted entry clock predates the verified account state')
        window = replace(self.window, server_time=timestamp)
        runner._validate_settings(self.runtime, window, timestamp)
        return replace(self, window=window)


def _require(condition, reason):
    if not condition:
        raise UnsupportedEnvironment(reason)


def bind(plan, *, targeting, source, combat_settings, finish, data):
    """Pure assembly from actual typed metadata records, not fixture defaults."""
    _require(isinstance(targeting, configuration.NativeConstants)
             and isinstance(source, damage.SourceDamageSettings)
             and isinstance(combat_settings, native_settings.CombatSettings)
             and isinstance(finish, native_settings.FinishSettings),
             'Actual resolved native Coliseum settings are required')
    _require(all(value.version == data.get('version') for value in
                 (targeting, source, combat_settings, finish)),
             'Native settings and combat decoder versions disagree')
    _require(source.metadata_version == combat_settings.metadata_version == finish.metadata_version
             and source.segmented_content_version == combat_settings.segmented_content_version
             == finish.segmented_content_version,
             'Coliseum settings came from different metadata or segmented content')
    for name, exponent in (('DecimalScale', 4), ('StatDecimalScale', 8)):
        _require(combat_settings.values[name] == exponent,
                 'Actual native decimal exponent differs from the qualified decoder: ' + name)
    _require(combat_settings.values['UseUniqueAbilityStackingLine'] is False,
             'Native unique ability stacking-line setting requires an unsupported true branch')
    for name, expected in (('OpponentPveAbilityAINodeChance', 70), ('OpponentColiseumAbilityAINodeChance', 100),
                           ('ConditionPriorityDefaultExpirationValue', 100000), ('ConditionPriorityDefaultTriggerValue', 100000)):
        _require(type(combat_settings.values[name]) is int and combat_settings.values[name] == expected,
                 'Actual native AI/condition scalar differs from the supported primitive: ' + name)
    data = qualification.current_data(data, plan['mission'], metadata_version=source.metadata_version,
        segmented_content_version=source.segmented_content_version)
    config = configuration.configuration(data['version'], 11, plan['mission'], '1', constants=targeting)
    receipt = plans.preflight_data(plan, data, metadata_version=source.metadata_version,
        segmented_content_version=source.segmented_content_version, configuration=config)
    _require(receipt.get('qualified') is True and receipt.get('isEraBattle') is True,
             'Current Coliseum data and Era transition have not been qualified')
    # Units.Initialize1D7D9B0 caches C0 = RelicEnabled && !IsEraBattle and
    # D0 = EraTableEnabled. A true metadata relic flag does not enable the
    # ordinary relic table in this actual Era battle.
    era_enabled = source.era_level_delta_table_enabled
    relic_enabled = source.relic_level_delta_enabled and not receipt['isEraBattle']

    def table(identity, enabled):
        if not enabled:
            return None
        values = qualification.delta_table(identity, metadata_version=source.metadata_version,
            segmented_content_version=source.segmented_content_version, node=plan['mission']['node'])
        return damage.DeltaTable(identity, source.metadata_version, values, source.segmented_content_version)

    deltas = damage.ControllerDeltas(relic_enabled, table(source.relic_level_delta_table_id, relic_enabled),
                                    era_enabled, table(source.era_level_delta_table_id, era_enabled))
    runtime = runner.RuntimeSettings(source.metadata_version, combat_settings.values, source,
                                     deltas, receipt['isEraBattle'])
    window = runner.EventWindow(**plan['eventWindow'])
    # Validate before BattleStart can consume an attempt. The remaining
    # constructor/turn/result checks still need actual returned BattleData.
    runner._validate_settings(runtime, window, plan['server_time'])
    return Environment(targeting, runtime, combat_settings, finish, window, receipt, data)


def read(session, plan, *, data=None):
    """Use the same metadata cache and held account overrides for all fields."""
    if data is None:
        data = combat.catalogue()
    # One projection also prevents an hourly cache expiry between separate
    # readers from mixing old targeting with new combat/result settings.
    # Retain the held account after the lookup's native push updates, then
    # resolve every setting and actor against that same account object.
    metadata = native_settings._read_metadata(session)
    initial = session._initial
    targeting = native_settings.resolve(metadata, initial)
    source = native_settings.resolve_source_damage_settings(metadata, initial)
    constants = native_settings.resolve_combat_settings(metadata, initial)
    finish = native_settings.resolve_finish_settings(metadata, initial)
    result = bind(plan, targeting=targeting, source=source, combat_settings=constants,
                  finish=finish, data=data)
    players = era_inputs.resolve(initial, plan['squad'], plan['server_time'], data=result.data,
        era_overcharge_enabled=constants.values['EraOverchargeEnabled'])
    _require(players['nativeKnown'], '; '.join(players['blockers']) or 'Current native Era squad inputs are unavailable')
    return result
