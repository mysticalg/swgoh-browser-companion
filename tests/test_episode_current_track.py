"""Current public rank IDs; no sessions, claims or account reads."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from test_coliseum_upgrades import setUpModule
import free_rewards as rewards
from protocol import decode, field, first, varint


ROOT = Path(__file__).resolve().parents[1]
PROOF = json.loads((ROOT / 'helper/episode-free-track-source.json').read_text())
NATIVE_TRACK_SHA = '8a11e86399d87f7578df826d2bb1d618df748ee0c3628adddc9a546694e76730'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def claims(identity, points, claimed, *, packed=False):
    definition = next(row for row in rewards.CATALOGUE['episodes'] if row['id'] == identity)
    now = int(definition['startTime']) // 1000 + 60
    encoded = field(1, identity) + field(2, points)
    encoded += (field(3, b''.join(varint(item) for item in claimed)) if packed else
                b''.join(field(3, item) for item in claimed))
    return [row for row in rewards.plan({83: [encoded]}, now) if row['method'] == 'ClaimEpisodeTrackReward']


class CurrentEpisodeTracks(unittest.TestCase):
    def test_both_current_tracks_match_the_two_audited_public_segments(self):
        self.assertEqual(PROOF['nativeGameDataField'], 4021)
        self.assertEqual({row['segment'] for row in PROOF['sources']},
                         {'gvS4reOhRP-BYwt2wV0Izg', 'ZFUcTlojRiCT6tJj6d2c8w'})
        self.assertEqual(set(PROOF['episodes']), {'era11_rogueone_ep2', 'era11_rogueone_ep3'})
        for identity, proof in PROOF['episodes'].items():
            definition = next(row for row in rewards.CATALOGUE['episodes'] if row['id'] == identity)
            track = definition['regularImmediateRankRewardPreview']
            self.assertEqual(len(track), 50)
            self.assertEqual([row['rankStart'] for row in track], proof['rankStarts'])
            self.assertEqual(proof['rankStarts'][:3], [1000, 3000, 6000])
            self.assertEqual(digest(track), NATIVE_TRACK_SHA)
            self.assertEqual(proof['currentRegularTrackSha256'], NATIVE_TRACK_SHA)

    def test_native_claimed_first_two_ranks_do_not_emit_the_stale_5000_request(self):
        for identity in PROOF['episodes']:
            for packed in (False, True):
                with self.subTest(episode=identity, packed=packed):
                    self.assertEqual(claims(identity, 5000, [1000, 3000], packed=packed), [])

    def test_next_real_threshold_is_6000_not_array_position_or_stale_rank(self):
        for identity in PROOF['episodes']:
            rows = claims(identity, 6000, [1000, 3000])
            self.assertEqual(len(rows), 1)
            self.assertEqual(first(decode(rows[0]['payload']), 1), 6000)
            self.assertEqual(rows[0]['key'], 'episode:' + identity + ':6000')
            self.assertEqual(rows[0]['title'], 'Episode free reward 3')
            self.assertEqual(claims(identity, 6000, [1000, 3000, 6000]), [])

    def test_threshold_and_claim_state_both_gate_the_current_free_reward(self):
        for identity in PROOF['episodes']:
            self.assertEqual(claims(identity, 999, []), [])
            self.assertEqual([first(decode(row['payload']), 1) for row in claims(identity, 3000, [])],
                             [1000, 3000])
            self.assertEqual([first(decode(row['payload']), 1) for row in
                              claims(identity, 15000, [1000, 3000, 6000, 10000])], [15000])

    def test_only_the_two_regular_track_arrays_changed(self):
        catalogue = deepcopy(rewards.CATALOGUE)
        for episode in catalogue['episodes']:
            if episode['id'] in PROOF['episodes']:
                episode.pop('regularImmediateRankRewardPreview')
        self.assertEqual(digest(catalogue), PROOF['unrelatedCatalogueSha256'])
        first_episode = next(row for row in rewards.CATALOGUE['episodes'] if row['id'] == 'era11_rogueone_ep1')
        self.assertEqual(digest(first_episode['regularImmediateRankRewardPreview']),
                         'd8a6f5dcae19acfc237adff3ad9f6b3f8af0bdd26769d6e1aa0a976ffd927114')


if __name__ == '__main__':
    unittest.main()
