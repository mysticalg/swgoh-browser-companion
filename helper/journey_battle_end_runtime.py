"""Native134/135 and ordinary PvE outcome-start routing; no finish sender.

HeadlessMode is an actual controller observation, not a browser preference.
Reached send stages93/110/116 remain separate unimplemented/admitted boundaries.
"""
from dataclasses import dataclass
from journey_lifecycle import pending_state,consume_state

class UnsupportedBattleEnd(ValueError):pass

@dataclass(frozen=True)
class PveOutcomeProfile:
    module_type:str
    is_pvp:bool
    headless_mode:bool

    def validate(self):
        if self.module_type!='BattleControllerPveModule' or type(self.is_pvp) is not bool or self.is_pvp:
            raise UnsupportedBattleEnd('Actual ordinary PvE module and IsPvP=false observation are required')
        if type(self.headless_mode) is not bool:
            raise UnsupportedBattleEnd('Actual native controller HeadlessMode observation is required')


def advance_battle_outcome(runtime,profile):
    """Execute source-backed outcome routing without inventing UI callbacks.

    Core outcome must have come through the matching admitted terminal route.
    The native invalid-core fallback has its own OnBattleFinish callback and
    remains guarded. No send/request-builder/finish-completion callback runs.
    """
    if not isinstance(profile,PveOutcomeProfile):raise UnsupportedBattleEnd('Actual PvE outcome profile is required')
    profile.validate();machine=runtime.turn_machine
    if runtime.data.get('version')!='0.41.1:e3_sd4ruRxmH3SwIiNsItA' or machine is None or machine.has_quit or machine.immediate_state is not None:
        raise UnsupportedBattleEnd('Actual pending version-matched terminal battle state is required')
    phase=pending_state(machine)
    if phase not in (134,135,90,108,114):raise UnsupportedBattleEnd('Native outcome-start state is not pending')
    if runtime._pending_death_lifecycle():raise UnsupportedBattleEnd('Complete native death work before outcome routing')
    core=machine.core_status;route=getattr(runtime,'native_encounter_route_status',None)
    if type(core) is not int or core not in (1,2,3) or type(route) is not int or route!={1:2,2:3,3:4}[core]:
        raise UnsupportedBattleEnd('Actual matching terminal core/encounter route is required; invalid-core fallback is unimplemented')
    starts={1:90,2:114,3:108}
    if phase in (90,108,114) and starts[core]!=phase:
        raise UnsupportedBattleEnd('Queued PvE outcome start disagrees with native core status')
    shadow=runtime._copy();consume_state(shadow.turn_machine)
    if phase==134:following=135 # ProcessState134 -> captured-state+1 closure1ADAFE0.
    elif phase==135:following=starts[core] # EvaluateOutcome19ACE30, IsPvP=false.
    else:following={90:93,108:110,114:116}[phase] if profile.headless_mode else phase+1
    shadow.turn_machine.next_state=following
    shadow.trace.append(dict(action='native PvE battle outcome stage executed',state=phase,nextState=following,coreStatus=core,headlessMode=profile.headless_mode,resultSubmitted=False,wholeBattleComplete=False))
    runtime.__dict__.update(shadow.__dict__)
    return dict(state=phase,nextState=following,coreStatus=core,resultSubmitted=False)
