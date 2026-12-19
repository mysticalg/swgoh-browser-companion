"""Version-bound public targeting data and actual native weight conversion."""
from functools import lru_cache
import gzip, json
from pathlib import Path
from journey_damage import f32
from journey_target_selection import TargetWeight, TargetWeightSet, UnsupportedTargetSelection

DATA_VERSION = '0.41.1:e3_sd4ruRxmH3SwIiNsItA'
WEIGHT_KINDS = {'UNDEFINED': 0, 'CATEGORY': 1, 'HEALTH_PERCENT': 2, 'EXCLUDE_CATEGORY': 3}


@lru_cache(maxsize=1)
def catalogue():
    with gzip.open(Path(__file__).with_name('targeting-catalogue.json.gz'), 'rt', encoding='utf8') as stream:
        data = json.load(stream)
    if data.get('version') != DATA_VERSION:
        raise UnsupportedTargetSelection('Native targeting catalogue version is not verified')
    return data


def weight_set(id, *, version, data=None):
    """GetNewBattleTargetingTactic's actual loaded set, no guessed defaults.

    GameData.PopulateBattleTargetingSets lambda1CDD1C0 converts the signed
    ValueDecimal by repeated DOUBLE division by10 GameConstants.DecimalScale
    times, then CVTSD2SS. The verified0.41.1 scale is4. Preserve row order and
    source exclusion rows; they are meaningful before weighted acquisition.
    """
    data = catalogue() if data is None else data
    if version != DATA_VERSION or data.get('version') != version:
        raise UnsupportedTargetSelection('Native targeting/ability data versions disagree')
    row = data.get('targetingSet', {}).get(id)
    if row is None:
        raise UnsupportedTargetSelection('Actual targeting weight set is unavailable: ' + str(id))
    weights = []
    for source in row['weight']:
        kind = source.get('type')
        value = source.get('valueDecimal')
        if kind not in WEIGHT_KINDS or type(value) is not int or not -(1 << 31) <= value < 1 << 31:
            raise UnsupportedTargetSelection('Native targeting weight definition is invalid')
        numeric = float(value)
        for _ in range(4):
            numeric /= 10.0
        weights.append(TargetWeight(WEIGHT_KINDS[kind], source.get('param'), f32(numeric)))
    result = TargetWeightSet(row['id'], tuple(weights)); result.validate()
    return result


def rule(id, *, version, data=None):
    data = catalogue() if data is None else data
    if version != DATA_VERSION or data.get('version') != version:
        raise UnsupportedTargetSelection('Native targeting rule data version is not verified')
    return data.get('battleTargetingRule', {}).get(id)
