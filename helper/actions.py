"""Fixed activity registry. Browser input never selects a service, module or method."""
import importlib
import war,galactic_war_daily,unlocks
import galactic_war_journal,galactic_war_combat
importlib.reload(galactic_war_journal)
importlib.reload(galactic_war_combat)
importlib.reload(unlocks)
importlib.reload(war)
import guild
import guild_management,social
import energy_refills,receipt_state,farming,shop,credit_policy
importlib.reload(credit_policy)
# Upgrade the idle reload hook even on older linked helper processes.
import helper_reload
importlib.reload(helper_reload)
helper_reload.install()
import character_quests
importlib.reload(character_quests)
import rewards
importlib.reload(rewards)
import free_rewards
import battles
importlib.reload(battles)
import era_progression
importlib.reload(era_progression)
import cantina_dashboard
importlib.reload(cantina_dashboard)
import bonus_energy,bonus_energy_watcher
importlib.reload(bonus_energy)
importlib.reload(bonus_energy_watcher)
import activities
# Adopt changed public reward data and daily routes in the long-lived helper.
importlib.reload(free_rewards)
importlib.reload(activities)
import campaign_enemies
importlib.reload(campaign_enemies)
import character_quest_battles
importlib.reload(character_quest_battles)
import tutorials
importlib.reload(tutorials)
import daily_reset_sync
importlib.reload(daily_reset_sync)
import challenge_bootstrap
importlib.reload(challenge_bootstrap)
import moroff_preparation
importlib.reload(moroff_preparation)
import connection
importlib.reload(connection)
import conquest_blind
importlib.reload(conquest_blind)
import conquest_credits,conquest_resume
importlib.reload(conquest_credits)
importlib.reload(conquest_resume)
import guild_raid_battles
importlib.reload(guild_raid_battles)
import conquest,conquest_feats,conquest_routes,conquest_combat,conquest_loadout,conquest_stamina
importlib.reload(conquest_combat)
importlib.reload(conquest_loadout)
importlib.reload(conquest_stamina)
importlib.reload(conquest_routes)
import territory
import territory_war_enrollment
import grand_arena
import smart_snapshot
import smart_territory_updates
importlib.reload(smart_territory_updates)
importlib.reload(smart_snapshot)
import era_overcharge
importlib.reload(era_overcharge)
import coliseum_retained_retreat
importlib.reload(coliseum_retained_retreat)
import coliseum_reset_entry
importlib.reload(coliseum_reset_entry)
import smart_task_failures
importlib.reload(smart_task_failures)
import smart
importlib.reload(conquest)
importlib.reload(territory_war_enrollment)
import smart_shipments
importlib.reload(smart_shipments)
importlib.reload(smart)
import legends
import upgrade_batch,upgrade_receipt_projection,upgrade_receipt_runner
import upgrades,campaigns,arena,objectives
import traincraft,questcombat,questcomplete,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,questpacks,questera,questtraining,questpromotions
import coliseum_combat_inputs,coliseum_battle_score,coliseum_era_inputs,coliseum_combat_admission,journey_squad_blackboard
import coliseum_loaned_inputs,coliseum_enemy_inputs,coliseum_configuration,coliseum_settings
import coliseum_runtime_inputs,coliseum_encounter,journey_source_damage,journey_scripted_outcome
import journey_damage_modifiers,journey_recovery_modifiers,journey_battle_type_query,journey_bonus_moves,journey_bonus_runtime,journey_selected_targets
import fleet,coliseum_roster,coliseum_upgrades,coliseum_journal,coliseum_scores,coliseum,era_arena
import coliseum_daily_refill
importlib.reload(coliseum_daily_refill)
import objective_resources,scavenger
import modquests,modfarm,mods,modmanage,questmodlevels,mod_reveal,upgrade_inventory,datacrons,lightspeed,galactic_power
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
import coliseum_free_resume
importlib.reload(coliseum_free_resume)
import shipment_watcher
import operation_progress,operation_log,protocol,multi_account
import account_inspection,account_updates
import account_selection
importlib.reload(account_selection)
account_selection.install()
import account_planning
import smart_task_failures
importlib.reload(account_inspection)
importlib.reload(account_updates)
account_updates.refresh()
import live_controls,guild_live_commands
importlib.reload(guild_live_commands)
importlib.reload(live_controls)
live_controls.install()
# The stable facade pins the old minute worker off, then upgrades the daily
# worker through the existing idle-only feature reload without a process kill.
shipment_watcher.enabled=False
importlib.reload(shipment_watcher)
shipment_watcher.refresh()
importlib.reload(operation_progress)
importlib.reload(operation_log)
import operation_log_stream
importlib.reload(operation_log_stream)
operation_log_stream.install()
import status_transport
importlib.reload(status_transport)
status_transport.install()
import account_aliases
importlib.reload(account_aliases)
account_aliases.install()
import account_removal
importlib.reload(account_removal)
account_removal.install()
importlib.reload(protocol)
import job_control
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
importlib.reload(guild_management);importlib.reload(social)
import session_store
if getattr(getattr(session_store,'save',None),'__module__',None)=='session_store_windows' and getattr(getattr(session_store,'__spec__',None),'origin',None):
 import session_store_windows
 if getattr(getattr(session_store_windows,'__spec__',None),'origin',None):
  importlib.reload(session_store_windows);importlib.reload(session_store)
import connection,session_recovery
importlib.reload(connection);importlib.reload(session_recovery)
importlib.reload(energy_refills)
importlib.reload(receipt_state)
import preview_profile;importlib.reload(preview_profile)
import events;importlib.reload(events)
importlib.reload(farming)
importlib.reload(shop)
importlib.reload(conquest_feats)
importlib.reload(conquest)
importlib.reload(territory)
importlib.reload(territory_war_enrollment)
import gac_quest_journal
importlib.reload(gac_quest_journal)
importlib.reload(grand_arena)
import gac_quest_requirements,grand_arena_quests
importlib.reload(gac_quest_requirements)
importlib.reload(grand_arena_quests)
import gac_enrollment_admission
importlib.reload(gac_enrollment_admission)
import gac_auto_setup
importlib.reload(gac_auto_setup)
importlib.reload(smart)
importlib.reload(legends)
for module in (upgrade_batch,upgrade_receipt_projection,upgrade_receipt_runner):importlib.reload(module)
for module in (upgrades,campaigns,arena,objectives):importlib.reload(module)
import quest_counter_evidence,bounty_contracts,bounty_contract_preparation
importlib.reload(bounty_contracts)
importlib.reload(bounty_contract_preparation)
importlib.reload(quest_counter_evidence)
for module in (
 traincraft,questcombat,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,questpacks,questera,questtraining,questpromotions,questcomplete,fleet,coliseum_roster,coliseum_upgrades,coliseum_journal,coliseum_scores,coliseum_combat_inputs,coliseum_battle_score,coliseum_loaned_inputs,coliseum_enemy_inputs,coliseum_configuration,coliseum_settings,coliseum_era_inputs,coliseum_runtime_inputs,coliseum_encounter,journey_source_damage,journey_scripted_outcome,coliseum_combat_admission,journey_squad_blackboard,journey_damage_modifiers,journey_recovery_modifiers,journey_battle_type_query,journey_bonus_moves,journey_bonus_runtime,journey_selected_targets,coliseum,era_arena,multi_account,galactic_war_daily,
 objective_resources,scavenger,modquests,modfarm,mods,modmanage,questmodlevels,mod_reveal,upgrade_inventory,datacrons,lightspeed,galactic_power,journey_rules,journey_state,quest_battle_inputs,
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

# Refresh the headless Coliseum graph after its shared combat/state classes.
# The running helper can adopt this fixed feature set while idle, without a
# process restart or an extra full account download.
import journey_observations,journey_record_translation,journey_speed_runtime
import journey_encounter_end_runtime,journey_update_runtime,journey_combat_update
import coliseum_data_qualification,coliseum_combat_plan,coliseum_records,coliseum_live_clock,coliseum_history_reconcile
import coliseum_combat_runtime,coliseum_combat_environment,coliseum_combat_capture,coliseum_finish,coliseum_combat_driver
for module in (journey_observations,journey_record_translation,journey_speed_runtime,
 journey_encounter_end_runtime,journey_update_runtime,journey_combat_update,
 coliseum_data_qualification,coliseum_combat_plan,coliseum_records,coliseum_live_clock,coliseum_history_reconcile,coliseum_combat_runtime,
 coliseum_combat_environment,coliseum_combat_capture,coliseum_finish,coliseum_combat_driver):
 importlib.reload(module)

import practice_ship_stats,practice_battle,practice_lineups,smart_battle_sim
for module in (practice_ship_stats,practice_battle,practice_lineups,smart_battle_sim):
 importlib.reload(module)

def war_handler(mode):
 return lambda session,payload,progress:war.execute(session,payload,progress,mode)

ACTIONS={
 'rewards.bonus-energy':dict(label='Claim available free bonus energy',handler=bonus_energy_watcher.run),
 'era.overcharge':dict(label='Claim Era rewards and apply recommended Overcharge stats',handler=era_overcharge.run,manual=True),
 'era.upgrade-owned':dict(label='Upgrade current owned Era units with available dedicated resources',handler=era_progression.run,manual=True),
 'coliseum.recover-retreat':dict(label='Close exact retained Coliseum entry',handler=coliseum_retained_retreat.run,manual=True),
 'coliseum.recover-reset':dict(label='Reconcile retained undispatched reset entry',handler=coliseum_reset_entry.run,manual=True),
 'coliseum.prepare':dict(label='Farm free modules and prepare Moroff for Coliseum',handler=moroff_preparation.run,manual=True),
 'challenges.unlock':dict(label='Clear one free Challenge for daily SIM access',handler=challenge_bootstrap.run,manual=True),
 'tutorials.scan':dict(label='Check tutorial progress',handler=tutorials.scan,singleAccountOnly=True),
 'dailyReset.preview':dict(label='Preview a shared UTC daily reset time',handler=daily_reset_sync.preview,manual=True),
 'dailyReset.sync':dict(label='Apply the saved UTC reset time only to differing accounts',handler=daily_reset_sync.sync,manual=True),
 'tutorials.complete':dict(label='Complete tutorials',handler=tutorials.run,singleAccountOnly=True),
 'tutorials.configure':dict(label='Set automatic tutorial completion',handler=tutorials.configure,singleAccountOnly=True),
 'tutorials.defaults':dict(label='Tutorial defaults for new accounts',handler=tutorials.configure_defaults,singleAccountOnly=True),
 'session.restore-current':dict(label='Restore the connected saved account entry',handler=session_recovery.restore_current,manual=True,singleAccountOnly=True),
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
 'journeys.sim':dict(label='Sim eligible cleared Journey tiers',handler=journeys.sim_cleared),
 'resources.farm-available':dict(label='Farm objective materials with available energy only',handler=objective_resources.farm_available),
 'mods.quests':dict(label='Complete eligible mod slicing quests',handler=modquests.run),
 'mods.farm':dict(label='Farm verified five-dot mods with mod energy',handler=modfarm.run),
 'mods.preview':dict(label='Review mod quality',handler=mods.preview,manual=True,singleAccountOnly=True),
 'mods.sell':dict(label='Sell reviewed mods',handler=mods.sell,manual=True,singleAccountOnly=True),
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
 'coliseum.run':dict(label='Coliseum free battles and Era upgrades',handler=coliseum.run),
 'coliseum.resume-daily':dict(label='Resume a queued daily using newly available free Coliseum attempts',handler=coliseum_free_resume.run),
 'quests.complete':dict(label='Systematically complete supported quests',handler=questcomplete.run),
 'quests.combat':dict(label='Run mapped quest battles and verify saved counters',handler=questcombat.run),
 'campaigns.run':dict(label='Clear unlocked campaign and Fleet nodes at three stars',handler=campaigns.run),
 'campaigns.scan':dict(label='Inspect native campaign unlocks and star ratings',handler=campaigns.scan),
 'campaigns.sim':dict(label='Simulate selected cleared campaign mission',handler=campaigns.simulate,manual=True,singleAccountOnly=True),
 'arena.run':dict(label='Complete free Squad and Fleet Arena battles',handler=arena.run),
 'arena.inspect-attempts':dict(label='Inspect Arena free attempts and saved squads',handler=arena.inspect_attempts,manual=True),
 'activities.inspect-current':dict(label='Refresh native event, Arena and guild overview',handler=cantina_dashboard.refresh,manual=True),
 'quests.run':dict(label='Claim completed quests and achievements',handler=objectives.run),
 'upgrades.run':dict(label='Upgrade selected Legend prerequisites',handler=upgrades.run),
 'smart.run':dict(label='Smart complete supported account activities',handler=smart.run),
 'grandArena.run':dict(label='Complete eligible Grand Arena quest attacks',handler=grand_arena.run),
 'grandArena.attack-status':dict(label='Check and verify official-game Grand Arena attacks',handler=grand_arena.attack_status),
 'grandArena.auto':dict(label='Run current Grand Arena phase and bounded attack quests',handler=grand_arena.automatic),
 'grandArena.resume-entry':dict(label='Reconcile and finish one exact retained Grand Arena entry',handler=grand_arena.resume_entry,manual=True),
 'grandArena.setup':dict(label='Enroll and prepare Grand Arena 3v3/5v5 defenses',handler=grand_arena.auto_setup),
 'guild.auto-deploy-tb':dict(label='Automatically deploy eligible TB units following guild orders',handler=territory.auto_deploy_tb),
 **{f'guild.{id}':dict(label=label,handler=lambda session,payload,progress,mode=mode:territory.execute(session,payload,progress,mode)) for id,mode,label in (('scan-territories','scan','Scan guild deployments'),('preview-deployment','preview','Preview guild deployment'),('deploy','deploy','Deploy reviewed guild roster'))},
 **{f'conquest.{mode}':dict(label=label,handler=lambda session,payload,progress,mode=mode:conquest.execute(session,payload,progress,mode)) for mode,label in (('scan','Scan Conquest'),('claim','Claim earned Conquest rewards'),('join','Join selected Conquest difficulty'),('step','Complete selected Conquest node'),('run','Run forward through Conquest'))},
 'farming.run':dict(label='Farm a cleared node within a crystal limit',handler=farming.run),
 'shop.buy':dict(label='Buy current shop offers within currency limits',handler=shop.buy),
 'guild.claim-raid-rewards':dict(label='Claim earned raid personal rewards',handler=guild.claim_rewards),
 'guild.raid-attempts':dict(label='Free raid attempts and saved scores',handler=guild_raid_battles.run),
 'conquest.resume-feat':dict(label='Resume Conquest feat with free resources',handler=conquest_resume.run),
 'guild.view':dict(label='Inspect guild management',handler=guild_management.view,manual=True,singleAccountOnly=True),
 'guild.manage':dict(label='Apply requested guild management change',handler=guild_management.change,manual=True,singleAccountOnly=True),
 'social.ally':dict(label='Connect Cantina accounts as allies',handler=social.ally,manual=True,singleAccountOnly=True),
 'social.joinGuild':dict(label='Join a Cantina account guild',handler=social.join_guild,manual=True,singleAccountOnly=True),
 'territory.tw-enroll':dict(label='Join the open Territory War',handler=territory_war_enrollment.run,manual=True),
 'war.claim':dict(label='Claim Galactic War chests',handler=war_handler('claim')),
 'war.sim':dict(label='Sim remaining Galactic War battles',handler=war_handler('sim')),
 'war.run':dict(label='Advance Galactic War',handler=war_handler('run')),
 'war.restart':dict(label='Restart completed Galactic War',handler=war_handler('restart')),
}

def descriptors():return [dict(id=id,label=a['label']) for id,a in ACTIONS.items() if not a.get('internal') and not a.get('manual')]
def enrich(initial,profile):
 profile['smartCombatCheckpointVersion']=4
 profile["smartSnapshotPolicy"]=getattr(smart,"SNAPSHOT_POLICY","unknown")
 profile['smartBudgetVersion']=2
 profile['smartQuestSummaryVersion']=1
 profile['modStorage']=preview_profile.measure('modStorage',modmanage.storage_summary,initial,profile)
 preview_profile.measure('galacticPower',galactic_power.attach,initial,profile)
 profile['portraitId']=preview_profile.measure('portraitId',lambda:protocol.text(protocol.decode(protocol.first(initial,58,b'')),1))
 preview_profile.measure('freeUnavailable',free_rewards.filter_unavailable,initial,profile)
 profile['eraArena']=preview_profile.measure('eraArena',era_arena.status,initial,profile['serverTime'])
 profile['coliseum']=coliseum.status(initial,profile['serverTime'])
 profile['fleet']=preview_profile.measure('fleet',fleet.overview,initial,profile)
 profile['shipBlueprintOffers']=preview_profile.measure('shipBlueprintOffers',fleet.blueprints,initial,profile)
 profile['wars']=preview_profile.measure('wars',war.war_quotes,initial,profile['serverTime'])
 profile['guildActivities']=preview_profile.measure('guildActivities',guild.overview,initial)
 profile['farming']=preview_profile.measure('farming',farming.nodes,initial,profile)
 profile['fleetProgress']=preview_profile.measure('fleetProgress',fleet.readiness,initial,profile,nodes=profile['farming'])
 profile['battleSimulations']=preview_profile.measure('battleSimulations',smart_battle_sim.forecasts,initial,profile)
 profile['shopOffers']=preview_profile.measure('shopOffers',shop.offers,initial,profile)
 profile['conquest']=preview_profile.measure('conquest',conquest.overview,initial)
 profile['conquest']['refill']=preview_profile.measure('conquestRefill',farming.refill_quote,initial,7,profile['serverTime'])
 profile['relicFarming']=preview_profile.measure('relicFarming',smart.relic_plan,initial,profile,nodes=profile['farming'],offers=profile['shopOffers'])
 profile['legendGoals']=preview_profile.measure('legendGoals',legends.plans,initial,profile,nodes=profile['farming'])
 quote_inputs={}
 profile['legendUpgrades']={g['id']:preview_profile.measure('legendUpgrades',upgrades.quotes,initial,profile,g['id'],_prepared=quote_inputs) for g in legends.GOALS}
 profile['objectives']=preview_profile.measure('objectives',objectives.overview,initial,profile['serverTime'],include_daily=True)
 profile['questCombat']=preview_profile.measure('questCombat',questcombat.conditions,initial,profile)
 profile['characterEvents']=events.character_event_tiers(initial,profile)
 profile['arenaAttempts']=arena.availability(initial,profile)
 questera.attach_character_levels(initial,profile)
 profile['questUpgradePreview']=preview_profile.measure('questUpgradePreview',upgrades.quotes,initial,profile,'QUESTS',_prepared=quote_inputs)
 try:profile['tutorials']=tutorials.overview(initial,profile)
 except ValueError:profile['tutorials']=dict(available=False,reason='Native tutorial state is unavailable')
import battles,marquee_quest_routes,event_first_clears
importlib.reload(battles)
importlib.reload(marquee_quest_routes)
importlib.reload(event_first_clears)

@operation_progress.tracked(lambda id,session,payload,progress:ACTIONS.get(id,{}).get('label',id),result_error=lambda value:value[1].get('error'))
@smart_task_failures.registry_planning
def execute(id,session,payload,progress):
 if id not in ACTIONS:raise ValueError('Unknown activity')
 def report(value):operation_progress.observe(value);progress(value)
 from connection import auth_recovery_message
 from protocol import RpcError
 try:
  before=tutorials.before_action(session) if id in ('smart.run','quests.complete','quests.combat','campaigns.run') else None
  if before and before[1].get('error'):return before
  challenge=challenge_bootstrap.before_action(session,payload,report) if id=='smart.run' else None
  if challenge and challenge[1].get('error'):return challenge
  preparation=moroff_preparation.before_action(session,payload,report) if id=='smart.run' else None
  if preparation and preparation[1].get('error'):return preparation
  cleared=event_first_clears.before_action(session,payload,report) if id=='smart.run' else None
  if cleared and cleared[1].get('error'):return cleared
  if id=='smart.run':smart_snapshot.renew_start_snapshot(session)
  value=ACTIONS[id]['handler'](session,payload,report)
  after=tutorials.after_action(session,value[1]) if id in ('smart.run','quests.complete','quests.combat','campaigns.run') else None
  if after:
   profile,result=value[:2];followup=after[1]
   result=dict(result,tutorialFollowup=followup)
   if followup.get('error'):result['error']='Automatic tutorial cleanup needs attention: '+followup['error']
   value=(after[0],result,*value[2:])
  if before:
   profile,result=value[:2];value=(profile,dict(result,tutorialCompletion=before[1]),*value[2:])
  if challenge:
   profile,result=value[:2];value=(profile,dict(result,challengeFirstClear=challenge[1]),*value[2:])
  if preparation:
   profile,result=value[:2];value=(profile,dict(result,coliseumPreparation=preparation[1]),*value[2:])
  return event_first_clears.attach(value,cleared)
 except RpcError as failure:
  message=auth_recovery_message(failure)
  if message:raise RuntimeError(message) from None
  raise

# Other idle-upgraded handlers can replace their old wrapper chains. Install
# this settings route after the full feature graph so it remains reachable.
daily_reset_sync.install()
