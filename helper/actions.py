"""Fixed activity registry. Browser input never selects a service, module or method."""
import war
import guild
import farming,shop
import conquest
import territory
import smart
import legends
import upgrades,campaigns,arena,objectives
import traincraft,questcombat,questcomplete
import fleet,coliseum
import mods
import dailies
import native_combat
import refill_policy
import importlib
import credit_policy
importlib.reload(credit_policy)
importlib.reload(dailies)
importlib.reload(guild)
importlib.reload(farming)
importlib.reload(shop)
importlib.reload(conquest)
importlib.reload(territory)
importlib.reload(smart)
importlib.reload(legends)
for module in (upgrades,campaigns,arena,objectives):importlib.reload(module)
for module in (traincraft,questcombat,questcomplete,fleet,coliseum):importlib.reload(module)
for module in (refill_policy,native_combat):importlib.reload(module)

def war_handler(mode):
 return lambda session,payload,progress:war.execute(session,payload,progress,mode)

ACTIONS={
 'refills.configure':dict(label='Save exactly-50-crystal energy refill policy',handler=refill_policy.configure),
 **{f'native.{name}':dict(label=label,handler=getattr(native_combat,name)) for name,label in (('prepare','Prepare a real official-client combat plan'),('heartbeat','Connect the official-client visual driver'),('start','Arm bounded real-client battles'),('preflight','Check mission entry energy with the daily 50-crystal policy'),('before','Verify mission/squad and reserve battle energy'),('verify','Verify actual server quest progress after a real battle'),('cancel','Stop official-client combat after the current battle'))},
 'dailies.run':dict(label='Run dailies within ordinary-credit policy',handler=dailies.run),
 'mods.preview':dict(label='Review mod quality without selling',handler=mods.preview),
 'mods.sell':dict(label='Sell explicitly confirmed reviewed mods',handler=mods.sell),
 'marquee.run':dict(label='Complete eligible Marquee tiers',handler=__import__('events').run_marquee),
 'fleet.run':dict(label='Ship blueprints, unlocks and upgrades',handler=fleet.run),
 'coliseum.run':dict(label='Coliseum daily and quest attempts',handler=coliseum.run),
 'quests.complete':dict(label='Systematically complete supported quests',handler=questcomplete.run),
 'quests.combat':dict(label='Run objective-specific combat conditions',handler=questcombat.run),
 'campaigns.run':dict(label='Clear unlocked campaign nodes at three stars',handler=campaigns.run),
 'arena.run':dict(label='Complete free Squad and Fleet Arena battles',handler=arena.run),
 'quests.run':dict(label='Claim completed quests and achievements',handler=objectives.run),
 'upgrades.run':dict(label='Upgrade selected Legend prerequisites',handler=upgrades.run),
 'smart.run':dict(label='Smart complete supported account activities',handler=smart.run),
 **{f'guild.{id}':dict(label=label,handler=lambda session,payload,progress,mode=mode:territory.execute(session,payload,progress,mode)) for id,mode,label in (('scan-territories','scan','Scan guild deployments'),('preview-deployment','preview','Preview guild deployment'),('deploy','deploy','Deploy reviewed guild roster'))},
 **{f'conquest.{mode}':dict(label=label,handler=lambda session,payload,progress,mode=mode:conquest.execute(session,payload,progress,mode)) for mode,label in (('scan','Scan Conquest'),('claim','Claim earned Conquest rewards'),('join','Join selected Conquest difficulty'),('step','Complete selected Conquest node'),('run','Run forward through Conquest'))},
 'farming.run':dict(label='Farm a cleared node within a crystal limit',handler=farming.run),
 'shop.buy':dict(label='Buy current shop offers within currency limits',handler=shop.buy),
 'guild.claim-raid-rewards':dict(label='Claim earned raid personal rewards',handler=guild.claim_rewards),
 'war.claim':dict(label='Claim Galactic War chests',handler=war_handler('claim')),
 'war.sim':dict(label='Sim remaining Galactic War battles',handler=war_handler('sim')),
 'war.restart':dict(label='Restart completed Galactic War',handler=war_handler('restart')),
}

def descriptors():return [dict(id=id,label=a['label']) for id,a in ACTIONS.items()]
def enrich(initial,profile):
 profile['refillPolicy']=refill_policy.overview(initial,profile)
 import sys
 profile['nativeCombatCoordinator']=bool(getattr(getattr(sys.modules.get('__main__'),'Handler',None),'native_combat_guard',False))
 profile['creditSpendingPolicy']=dict(version=1,fullBalanceCurrencies=[1,19],defaultMode='balance',otherCurrenciesUnchanged=True)
 profile['fleet']=fleet.overview(initial,profile)
 profile['shipBlueprintOffers']=fleet.blueprints(initial,profile)
 profile['wars']=war.war_quotes(initial,profile['serverTime'])
 profile['guildActivities']=guild.overview(initial)
 profile['farming']=farming.nodes(initial,profile)
 profile['shopOffers']=shop.offers(initial,profile)
 profile['conquest']=conquest.overview(initial)
 profile['conquest']['refill']=farming.refill_quote(initial,7,profile['serverTime'])
 profile['relicFarming']=smart.relic_plan(initial,profile)
 profile['legendGoals']=legends.plans(initial,profile)
 profile['legendUpgrades']={g['id']:upgrades.quotes(initial,profile,g['id']) for g in legends.GOALS}
 profile['objectives']=objectives.overview(initial,profile['serverTime'])
 profile['questCombat']=questcombat.conditions(initial,profile)
 profile['questUpgradePreview']=upgrades.quotes(initial,profile,'QUESTS')
def execute(id,session,payload,progress):
 if id not in ACTIONS:raise ValueError('Unknown activity')
 return ACTIONS[id]['handler'](session,payload,progress)
