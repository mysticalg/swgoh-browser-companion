"""Fixed activity registry. Browser input never selects a service, module or method."""
import importlib
import war
import guild
import energy_refills,receipt_state,farming,shop
import free_rewards,challenge_quests,quest_unlock_dependencies
import conquest,conquest_feats
import territory
import grand_arena
import smart
importlib.reload(war)
importlib.reload(conquest)
importlib.reload(smart)
import legends
import upgrades,campaigns,arena,objectives
import traincraft,questcombat,questcomplete,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,questpacks,questera,questtraining,questpromotions
import fleet,coliseum,era_arena
import objective_resources,scavenger
import modquests,modfarm,modmanage,questmodlevels,upgrade_inventory,datacrons,lightspeed,galactic_power
import journeys
import journey_rules
import journey_state
import journey_stats
import quest_battle_inputs
import journey_native_stats
import journey_damage
import journey_unit_values
import journey_timed_combat
import journey_recovery,journey_cooldown_recovery,journey_resistance,journey_effect_order,journey_evasion,journey_ability_targets,journey_death_turns,journey_death_callbacks,journey_encounter_recovery,journey_death_scheduler,journey_health_limits,journey_character_death_profile,journey_attack_registrations,journey_results,journey_final_state
import journey_turns
import journey_runtime_state,journey_statistics_capture,journey_quit_runtime,journey_finish_request
import journey_lifecycle
import journey_ability_unlocks,journey_ability_grants,journey_targeting_data,journey_npc_moves,journey_npc_adapter
import journey_turn_statistics,journey_move_finish,journey_opening_stage,journey_opening_runtime,journey_speed_stage,journey_round_end_stage
import journey_conditions,journey_persistent,journey_combat,journey_clock,journey_rng,journey_target_selection,journey_reactions,journey_targeting,journey_criteria
import shipment_watcher
import operation_progress,operation_log,protocol,multi_account
import account_inspection,account_updates
import live_controls
live_controls.install()
importlib.reload(account_inspection)
importlib.reload(account_updates)
# Feature reload replaces protocol methods on the already-linked Session
# class, so its installed markers may now describe wrappers that no longer
# exist. Reinstall the account cache, cancellation guard and BattleStart
# capture on that live class before any action can use it.
_linked_session_class=protocol.Session
for _marker in ('_account_inspection_installed','_account_updates_installed','_account_updates_base_account','_account_updates_version','_job_control_installed','_quest_battle_capture_installed'):
 if _marker in _linked_session_class.__dict__:delattr(_linked_session_class,_marker)
import job_control
job_control.install(_linked_session_class)
account_updates.refresh()
importlib.reload(__import__('maintenance_gate')).install()
# Derive each alt's actual daily boundary from its already-held matching native
# snapshot during the idle feature-load boundary. No account request is sent.
import sys as _runtime_sys
_reset_server=_runtime_sys.modules.get('__main__')
if getattr(_reset_server,'PORT',None)==__import__('runtime_config').port() and hasattr(_reset_server,'state') and hasattr(_reset_server,'lock'):
 importlib.reload(__import__('daily_reset'))
 with _reset_server.lock:__import__('daily_reset').reconcile_cached(_reset_server.state)
 __import__('private_held_inputs').preserve_at_handoff(_reset_server)

questcombat._install_battle_start_capture(_linked_session_class)
# The stable facade pins the old minute worker off, then upgrades the daily
# worker through the existing idle-only feature reload without a process kill.
shipment_watcher.enabled=False
importlib.reload(shipment_watcher)
shipment_watcher.refresh()
importlib.reload(operation_progress)
importlib.reload(operation_log)
importlib.reload(protocol)
# Reloading protocol creates a new Session class. Install observers and job
# checks on that class too, before an alt can create a connection from it.
account_updates.install(protocol.Session)
job_control.install(protocol.Session)
importlib.reload(multi_account)
import account_balances
importlib.reload(account_balances)
# Existing linked Session instances retain their class across feature reloads;
# their RPC function resolves this module global, so logging upgrades in place.
protocol.log_operation=operation_log.emit
importlib.reload(guild)
importlib.reload(energy_refills)
importlib.reload(receipt_state)
importlib.reload(farming)
importlib.reload(challenge_quests)
importlib.reload(quest_unlock_dependencies)
importlib.reload(shop)
importlib.reload(conquest_feats)
importlib.reload(conquest)
importlib.reload(territory)
importlib.reload(grand_arena)
importlib.reload(smart)
importlib.reload(legends)
for module in (upgrades,campaigns,arena,objectives):importlib.reload(module)
for module in (
 traincraft,questcombat,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,questpacks,questera,questtraining,questpromotions,questcomplete,fleet,coliseum,era_arena,multi_account,
 objective_resources,scavenger,modquests,modfarm,modmanage,questmodlevels,upgrade_inventory,datacrons,lightspeed,galactic_power,journey_rules,journey_state,quest_battle_inputs,
 journey_damage,journey_unit_values,journey_recovery,journey_cooldown_recovery,journey_resistance,journey_effect_order,
 journey_evasion,journey_ability_targets,journey_native_stats,journey_stats,
 journey_rng,journey_clock,journey_conditions,journey_persistent,
 journey_targeting,journey_target_selection,journey_targeting_data,
 journey_reactions,journey_criteria,journey_turns,journey_lifecycle,
 journey_death_turns,journey_death_callbacks,journey_encounter_recovery,
 journey_death_scheduler,journey_health_limits,journey_character_death_profile,
 journey_attack_registrations,journey_results,journey_final_state,
 journey_turn_statistics,journey_move_finish,journey_opening_stage,
 journey_opening_runtime,journey_speed_stage,journey_round_end_stage,
 journey_ability_unlocks,journey_ability_grants,journey_npc_moves,journey_npc_adapter,
 journey_combat,journey_timed_combat,journey_runtime_state,journey_statistics_capture,journey_quit_runtime,journey_finish_request,journeys,
):importlib.reload(module)

def war_handler(mode):
 return lambda session,payload,progress:war.execute(session,payload,progress,mode)

ACTIONS={
 'quests.donations':dict(label='Complete surplus-gear Guild donation quests',handler=questdonations.run),
 'quests.store-spend':dict(label='Complete native Guild Store spending lessons',handler=queststores.run),
 'quests.gear-inputs':dict(label='Inspect exact gear investment inputs and current offers',handler=questgear.inspect_investments),
 'quests.promotions':dict(label='Complete owned-shard promotion quests',handler=questpromotions.run),
 'quests.gear-investments':dict(label='Complete owned-material gear-tier investment quests',handler=questgear.run_investments),
 'quests.training':dict(label='Complete owned-material training lessons',handler=questtraining.run),
 'quests.era-levels':dict(label='Apply owned-material Era level quest upgrades',handler=questera.run),
 'upgrades.inspect-consumables':dict(label='Inspect owned Datacrons and Lightspeed tokens',handler=upgrade_inventory.scan),
 'upgrades.lightspeed':dict(label='Apply useful owned Lightspeed tokens',handler=lightspeed.run),
 'datacrons.run':dict(label='Upgrade active owned Datacrons with owned resources',handler=datacrons.run),
 'resources.convert-one':dict(label='Convert one needed objective material',handler=objective_resources.convert_one),
 'resources.plan':dict(label='Explain per-energy objective farming routes',handler=objective_resources.preview),
 'journeys.scan':dict(label='Audit Journey tier coverage and prerequisites',handler=journeys.scan),
 'journeys.prepare':dict(label='Upgrade owned units for current Journey prerequisites',handler=journeys.prepare),
 'journeys.probe':dict(label='Inspect free Journey entry and retreat without claiming a win',handler=journeys.probe_entry),
 'quests.captureBattleInputs':dict(label='Inspect live Journey combat inputs',handler=__import__('quest_battle_inputs').capture,internal=True),
 'quests.inspectBattleInputs':dict(label='Check captured Journey combat graphs',handler=__import__('quest_battle_inputs').inspect_cached,internal=True),
 'journeys.run':dict(label='Complete eligible Journey tiers and claim rewards',handler=journeys.run_tiers),
 'journeys.sim':dict(label='Sim eligible cleared Journey tiers',handler=journeys.sim_cleared),
 'resources.farm-available':dict(label='Farm objective materials with available energy only',handler=objective_resources.farm_available),
 'mods.quests':dict(label='Complete eligible mod slicing quests',handler=modquests.run),
 'mods.farm':dict(label='Farm verified five-dot mods with mod energy',handler=modfarm.run),
 'mods.manage':dict(label='Sort stored and mailbox mods',handler=modmanage.run),
 'mods.level-quests':dict(label='Enhance useful owned mods for quests',handler=questmodlevels.run),
 'quests.missions':dict(label='Complete exact campaign quest nodes',handler=questmissions.run,internal=True),
 'quests.shipments':dict(label='Advance native Featured Shipment purchase quests',handler=questshipments.run,internal=True),
 'quests.collection':dict(label='Unlock owned-shard units for collection quests',handler=questcollection.run,internal=True),
 'quests.gear':dict(label='Complete owned-resource gear action lessons',handler=questgear.run,internal=True),
 'quests.skills':dict(label='Apply owned materials to ability-rank quests',handler=questskills.run,internal=True),
 'quests.promote-one':dict(label='Apply one owned-resource quest promotion',handler=objectives.promote_one_for_quest,internal=True),
 'quests.player-level':dict(label='Reach the next player-level quest within the crystal limit',handler=questlevels.run),
 'era-arena.run':dict(label='Complete free Era Arena battles',handler=era_arena.run),
 'shipments.watch.settings':dict(label='Configure shipment watcher',handler=shipment_watcher.configure),
 'shipments.watch.check':dict(label='Check shipment bargains now',handler=shipment_watcher.check_now),
 'marquee.run':dict(label='Complete eligible Marquee tiers',handler=__import__('events').run_marquee),
 'fleet.run':dict(label='Ship blueprints, unlocks and upgrades',handler=fleet.run),
 'fleet.quests':dict(label='Apply owned resources to ship quest upgrades',handler=fleet.quest_upgrades),
 'coliseum.run':dict(label='Coliseum daily and quest attempts',handler=coliseum.run),
 'quests.complete':dict(label='Systematically complete supported quests',handler=questcomplete.run),
 'quests.combat':dict(label='Run objective-specific combat conditions',handler=questcombat.run),
 'campaigns.run':dict(label='Clear unlocked campaign nodes at three stars',handler=campaigns.run),
 'campaigns.scan':dict(label='Inspect native campaign unlocks and star ratings',handler=campaigns.scan),
 'arena.run':dict(label='Complete free Squad and Fleet Arena battles',handler=arena.run),
 'quests.run':dict(label='Claim completed quests and achievements',handler=objectives.run),
 'quests.challenges':dict(label='Complete exact-tier challenge quests',handler=challenge_quests.run),
 'upgrades.run':dict(label='Upgrade selected Legend prerequisites',handler=upgrades.run),
 'smart.run':dict(label='Smart complete supported account activities',handler=smart.run),
 'grandArena.run':dict(label='Complete eligible Grand Arena quest attacks',handler=grand_arena.run),
 'guild.auto-deploy-tb':dict(label='Automatically deploy eligible TB units following guild orders',handler=territory.auto_deploy_tb),
 **{f'guild.{id}':dict(label=label,handler=lambda session,payload,progress,mode=mode:territory.execute(session,payload,progress,mode)) for id,mode,label in (('scan-territories','scan','Scan guild deployments'),('preview-deployment','preview','Preview guild deployment'),('deploy','deploy','Deploy reviewed guild roster'))},
 **{f'conquest.{mode}':dict(label=label,handler=lambda session,payload,progress,mode=mode:conquest.execute(session,payload,progress,mode)) for mode,label in (('scan','Scan Conquest'),('claim','Claim earned Conquest rewards'),('join','Join selected Conquest difficulty'),('step','Complete selected Conquest node'),('run','Run forward through Conquest'))},
 'farming.run':dict(label='Farm a cleared node within a crystal limit',handler=farming.run),
 'energy.refill':dict(label='Manually refill selected energy at the current crystal price',handler=energy_refills.manual_refill),
 'shop.buy':dict(label='Buy current shop offers within currency limits',handler=shop.buy),
 'guild.claim-raid-rewards':dict(label='Claim earned raid personal rewards',handler=guild.claim_rewards),
 'war.claim':dict(label='Claim Galactic War chests',handler=war_handler('claim')),
 'war.sim':dict(label='Sim remaining Galactic War battles',handler=war_handler('sim')),
 'war.run':dict(label='Complete available Galactic War battles',handler=war.run),
 'war.restart':dict(label='Restart completed Galactic War',handler=war_handler('restart')),
}

def descriptors():return [dict(id=id,label=a['label']) for id,a in ACTIONS.items() if not a.get('internal')]
def enrich(initial,profile):
 __import__('local_http').configure_running_companion()
 __import__('roster_identity').attach(initial,profile)
 __import__('daily_reset').attach(initial,profile)
 profile['smartOrderVersion']=getattr(smart,'ORDER_VERSION',0)
 profile['smartNativeBurstVersion']=getattr(smart,'NATIVE_BURST_VERSION',0)
 profile['smartSnapshotPolicy']=getattr(smart,'SNAPSHOT_POLICY','unknown')
 galactic_power.attach(initial,profile)
 profile['portraitId']=protocol.text(protocol.decode(protocol.first(initial,58,b'')),1)
 free_rewards.filter_unavailable(initial,profile)
 profile['eraArena']=era_arena.status(initial,profile['serverTime'])
 profile['fleet']=fleet.overview(initial,profile)
 profile['shipBlueprintOffers']=fleet.blueprints(initial,profile)
 profile['wars']=war.war_quotes(initial,profile['serverTime'])
 profile['guildActivities']=guild.overview(initial)
 profile['farming']=farming.nodes(initial,profile)
 profile['energyRefillQuotes']={kind:farming.refill_quote(initial,kind,profile['serverTime'],apply_policy=False) for kind in energy_refills.NAMES}
 profile['shopOffers']=shop.offers(initial,profile)
 profile['conquest']=conquest.overview(initial)
 profile['conquest']['refill']=farming.refill_quote(initial,7,profile['serverTime'])
 profile['relicFarming']=smart.relic_plan(initial,profile)
 profile['legendGoals']=legends.plans(initial,profile)
 profile['legendUpgrades']={g['id']:upgrades.quotes(initial,profile,g['id']) for g in legends.GOALS}
 profile['objectives']=objectives.overview(initial,profile['serverTime'],include_daily=True)
 profile['questCombat']=questcombat.public_conditions(questcombat.conditions(initial,profile))
 profile['questUpgradePreview']=upgrades.quotes(initial,profile,'QUESTS')
@operation_progress.tracked(lambda id,session,payload,progress:ACTIONS.get(id,{}).get('label',id),result_error=lambda value:value[1].get('error'))
def execute(id,session,payload,progress):
 if id not in ACTIONS:raise ValueError('Unknown activity')
 def report(value):operation_progress.observe(value);progress(value)
 from connection import auth_recovery_message
 from protocol import RpcError
 try:return ACTIONS[id]['handler'](session,payload,report)
 except RpcError as failure:
  message=auth_recovery_message(failure)
  if message:raise RuntimeError(message) from None
  raise
