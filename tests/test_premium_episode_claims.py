"""Premium claims require the native active-pass flag and saved premium IDs."""
import hashlib,json,unittest
from pathlib import Path
from protocol import field,decode,first,varint,RpcError
from test_smart_episode_claims import SmartEpisodeClaimTests,ClaimServer
import free_rewards


class PassServer(ClaimServer):
 def __init__(self,code='500000001',active=True):
  self.pass_active=active;self.plus=False;self.premium_claims=set();self.premium_requests=[];self.premium_failure=None
  super().__init__(code)
 def initial(self):
  initial=super().initial();initial[83][0]+=field(4,int(self.pass_active))+field(5,int(self.plus))
  initial[83][0]+=b''.join(field(6,rank) for rank in sorted(self.premium_claims));return initial
 def rpc(self,service,method,payload=b''):
  request=decode(payload)
  if (service,method)!=('SagaRpc','ClaimEpisodeTrackReward') or 2 not in request:return super().rpc(service,method,payload)
  if set(request)!={2} or len(request[2])!=1:raise AssertionError('Invalid premium claim request')
  rank=first(request,2);self.premium_requests.append(rank);self.calls.append(method);self._last_rpc_updates=[]
  if not self.pass_active or rank>self.points or rank in self.premium_claims:raise AssertionError('Unowned, locked or repeated premium reward')
  if self.premium_failure=='decline':raise RpcError(9)
  if self.premium_failure!='not-saved':self.premium_claims.add(rank)
  self.credits+=20
  if self.premium_failure=='lost':raise TimeoutError('Accepted premium claim response lost')
  return {1:[field(1,field(1,field(1,1)+field(2,20)))]}


class PremiumEpisodeTests(unittest.TestCase):
 run_smart=SmartEpisodeClaimTests.run_smart
 def setUp(self):
  SmartEpisodeClaimTests.setUp(self)
  self.definition['premiumImmediateRankRewardPreview']=[dict(rankStart=rank) for rank in (1000,3000,6000)]
 def test_owned_passes_claim_both_tracks_for_all_alts_on_repeated_smart_runs(self):
  for index in range(11):
   session=PassServer(str(500000001+index),active=index%2==0)
   for points in (3000,6000,6000):
    with self.subTest(alt=index,points=points):
     session.points=points;_,result=self.run_smart(session)
     self.assertIsNone(result['error'],result);self.assertTrue(result['episodeRewardProof']['verified'])
     earned={rank for rank in (1000,3000,6000) if rank<=points}
     self.assertEqual(session.claims,earned)
     self.assertEqual(session.premium_claims,earned if session.pass_active else set())
     self.assertEqual(set(result['episodeRewardProof']['claimedPremiumRanks']),session.premium_claims)
     self.assertEqual(result['episodeRewardProof']['remaining'],[])
     self.assertEqual(result['crystalsSpent'],0)
   self.assertEqual(len(session.premium_requests),3 if session.pass_active else 0)
 def test_pass_plus_purchase_alone_is_not_an_active_pass(self):
  session=PassServer(active=False);session.plus=True;session.points=6000
  _,result=self.run_smart(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.premium_requests,[])
 def test_existing_packed_premium_claims_and_point_thresholds_gate_exact_request_ids(self):
  status=field(1,'episode-fixture')+field(2,3000)+field(4,1)+field(3,varint(1000)+varint(3000))+field(6,varint(1000))
  rows=[row for row in free_rewards.plan({83:[status]},100) if row['category']=='Episode premium track']
  self.assertEqual([row['key'] for row in rows],['episode-premium:episode-fixture:3000'])
  self.assertEqual([decode(row['payload']) for row in rows],[{2:[3000]}])
 def test_declined_lost_or_unsaved_premium_claims_do_not_report_success_or_repeat(self):
  for failure in ('decline','lost','not-saved'):
   with self.subTest(failure=failure):
    session=PassServer();session.points=1000;session.claims={1000};session.premium_failure=failure
    _,result=self.run_smart(session)
    self.assertTrue(result['error']);self.assertFalse(result['episodeRewardProof']['verified'])
    self.assertEqual(session.premium_requests,[1000])


class PremiumNativeSourceTests(unittest.TestCase):
 def test_current_premium_tracks_match_the_audited_native_rows(self):
  root=Path(__file__).resolve().parents[1]/'helper'
  proof=json.loads((root/'episode-premium-track-source.json').read_text())
  self.assertEqual(proof['gameDataField'],4021);self.assertEqual(proof['premiumTrackField'],5)
  for identity,source in proof['episodes'].items():
   rows=free_rewards.PREMIUM_TRACKS[identity]
   self.assertEqual(len(rows),50);self.assertEqual([row['rankStart'] for row in rows],source['ranks'])
   self.assertEqual(source['ranks'][:3],[1000,3000,6000])
   self.assertEqual(hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest(),source['premiumTrackSha256'])


if __name__=='__main__':unittest.main()
