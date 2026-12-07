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
