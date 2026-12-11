"""Captured initial CharacterFsm timing, keyed by actual prefab and SHA256.

These profiles are not inferred from a character name or template defaults.
They do not prove runtime renderer-job counts, update order or later variable
mutations. Native DependenciesLoaded1C45601/04 sets PlayDeathSequence to the
inverse of the captured UnitComponent.SuppressDeathSequence (false here).
"""
from dataclasses import dataclass
import re


class UnsupportedCharacterDeathProfile(ValueError):
    pass


@dataclass(frozen=True)
class CharacterDeathProfile:
    prefab: str
    source_sha256: str
    wait_duration: float
    fade_duration: float
    play_sequence: bool
    real_time: bool
    fsm_path_id: int
    component_path_id: int
    template_path_id: int = 8810988801860962172
    suppress_death_sequence: bool = False

    def evidence(self):
        return dict(prefab=self.prefab, sourceSha256=self.source_sha256,
                    fsmPathId=self.fsm_path_id,
                    componentPathId=self.component_path_id,
                    templatePathId=self.template_path_id,
                    variables=dict(DeathDissolveWait=self.wait_duration,
                                   DeathDissolveTime=self.fade_duration,
                                   PlayDeathSequence=self.play_sequence),
                    suppressDeathSequence=self.suppress_death_sequence,
                    realTime=self.real_time, runtimeRendererJobsVerified=False,
                    completeBattleVerified=False)


_CAPTURED = {
    'char_zamwesell_pre': dict(
        hashes=(
            '014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e',
            'bfe613f25323c2b6f8577678b206b45133604188d009f6533d8ad3b2a0876942',
        ),
        fsm_path_id=-6805261821968122803,
        component_path_id=7443443490409496955,
    ),
    'char_wampa_pre': dict(
        hashes=(
            'bb9a0b69f7ceb05c78f7c9ad28baa6ee643efec5fb5f2ef9128436de0994f955',
            'faa7d364a7309af70ce09a198eb3b58a7c6d280b571980c555fcc4f33dd58db2',
        ),
        fsm_path_id=-4549486823360340838,
        component_path_id=4952334341341451202,
    ),
    'char_bb8_pre': dict(
        hashes=(
            'c83a1a1cdafab7ad22af464c2f443cdc61e237b135b1aab40086bf2cbf55a507',
            '1a171ec91f22f46598a740e730f19782a10f939174bfa6529bb1147eeb1f24c1',
        ),
        fsm_path_id=-8699279895874104476,
        component_path_id=868575467205486359,
    ),
    'char_tk_stormtrooper_pre': dict(
        hashes=(
            'd0dfeba6ffd25fc6f6a823925831a6450adab93ccca0bba5d32f3c2480723a88',
            '971f79d24d0ab840de6c9fc0b5b7571df76fd9405ac21f743f917409d231f657',
        ),
        fsm_path_id=4751701158080700404,
        component_path_id=-5385785527403564116,
    ),
}


def profile_for(prefab, source_sha256):
    """Return only the captured initial profile for this exact asset identity."""
    if not isinstance(prefab, str) or prefab not in _CAPTURED:
        raise UnsupportedCharacterDeathProfile('Unverified native character prefab')
    if (not isinstance(source_sha256, str)
            or not re.fullmatch('[0-9a-fA-F]{64}', source_sha256)):
        raise UnsupportedCharacterDeathProfile('Captured prefab SHA256 is required')
    digest = source_sha256.lower()
    row = _CAPTURED[prefab]
    if digest not in row['hashes']:
        raise UnsupportedCharacterDeathProfile('Native prefab revision has no verified death profile')
    return CharacterDeathProfile(prefab=prefab, source_sha256=digest,
                                 wait_duration=0.15000000596046448,
                                 fade_duration=0.699999988079071,
                                 play_sequence=True, real_time=False,
                                 fsm_path_id=row['fsm_path_id'],
                                 component_path_id=row['component_path_id'])


def bind_renderer_free_profiles(runtime,*,asset_revisions,renderer_free_owners):
    """Bind supplied resolved revisions against retained native prefab metadata.

    This does not discover the client's loaded cache revision or renderer state.
    Owners describe an intentional fresh renderer-free engine configuration.
    """
    from journey_death_scheduler import renderer_free_wait_profile
    if getattr(runtime,'native_input_connected',False) is not True:raise UnsupportedCharacterDeathProfile('Actual native input derivation is required for asset binding')
    ids=set(runtime.units);inputs=getattr(runtime,'native_input_units',{})
    if not ids or set(inputs)!=ids or type(asset_revisions) is not dict or set(asset_revisions)!=ids or type(renderer_free_owners) is not dict or set(renderer_free_owners)!=ids:raise UnsupportedCharacterDeathProfile('Complete per-controller asset revisions and renderer-free owner inputs are required')
    profiles={};evidence={}
    for id in runtime.units:
        row=asset_revisions[id];owner=renderer_free_owners[id]
        if type(row) is not dict or set(row)!={'prefab','sourceSha256'}:raise UnsupportedCharacterDeathProfile('Exact prefab/revision fields are required for '+id)
        expected=inputs[id].get('prefab')
        if not expected or row['prefab']!=expected:raise UnsupportedCharacterDeathProfile('Asset prefab disagrees with native unit metadata for '+id)
        captured=profile_for(row['prefab'],row['sourceSha256'])
        if captured.real_time:raise UnsupportedCharacterDeathProfile('Real-time death profile is not connected')
        fields={'owner_present','owner_native_loaded','prior_particle_states','prior_line_states'}
        if type(owner) is not dict or set(owner)!=fields:raise UnsupportedCharacterDeathProfile('Explicit fresh renderer-free owner configuration is required for '+id)
        profiles[id]=renderer_free_wait_profile(captured.wait_duration,captured.fade_duration,captured.play_sequence,**owner)
        evidence[id]=dict(asset=captured.evidence(),ownerConfiguration=dict(owner),rendererFreeEngineConfiguration=True,liveActorRendererVerified=False)
    shadow=runtime._copy();shadow.configure_native_death_wait_profiles(profiles)
    shadow.native_death_profile_bindings=evidence
    shadow.trace.append(dict(action='verified renderer-free death profiles bound',controllers=list(runtime.units),fullCombatReady=False))
    runtime.__dict__.update(shadow.__dict__)
    return dict(controllers=len(ids),fullCombatReady=False,liveRevisionSelectionVerified=False)
