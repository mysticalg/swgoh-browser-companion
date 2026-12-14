"""Episode pushes replace the native status on lookups and accepted SIMs."""
import copy,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,IDENTIFIER
import account_updates,smart_snapshot as local,smart_episode_updates as episode
from protocol import field,decode,first,text,varint,account_snapshot


def message(kind,data):return field(2,kind)+field(3,data)


class EpisodeUpdateTests(unittest.TestCase):
 def test_aliases_keep_the_complete_record_exactly_and_preserve_other_state(self):
  # Interleaved order, packed/unpacked reward IDs, explicit default flags and
  # repeated headlines remain byte-for-byte intact in the held snapshot.
  record=field(8,'headline-a')+field(3,varint(100)+varint(200))+field(1,'episode')+field(2,345)+field(3,300)+field(4,1)+field(5,0)+field(6,varint(100))+field(7,2)+field(8,'headline-b')+field(9,1)
  for kind in (17,'17','EPISODESTATUS','EPISODESTATUSUPDATE','episode_status'):
   with self.subTest(kind=kind):
    inventory=[b'inventory'];quests=[b'quests'];other=[b'era'];initial={5:inventory,21:quests,84:other}
    self.assertEqual(local.dynamic_updates(initial,[message(kind,record)]),{17})
    self.assertEqual(initial[83],[record]);self.assertIs(initial[5],inventory);self.assertIs(initial[21],quests);self.assertIs(initial[84],other)
    self.assertEqual(local.repeated_int32(decode(record)[3]),[100,200,300])

 def test_complete_replacement_resets_omitted_values_and_empty_collections(self):
  old=field(1,'episode')+field(2,100)+field(3,50)+field(4,1)+field(5,1)+field(6,50)+field(7,2)+field(8,'old-headline')+field(9,1)
  initial={83:[old]};returned=field(1,'episode')
  episode.apply(initial,returned)
  self.assertEqual(initial[83],[returned])
  status=decode(initial[83][0]);self.assertEqual(first(status,2),0);self.assertFalse(first(status,4));self.assertEqual(status.get(3,[]),[]);self.assertEqual(status.get(6,[]),[]);self.assertEqual(status.get(8,[]),[])

 def test_episode_rollover_replaces_the_old_episode_and_absent_id_clears_it(self):
  for cleared in (b'',field(1,''),field(2,10)):
   with self.subTest(cleared=cleared):
    other=[b'unchanged'];initial={83:[field(1,'old-episode')+field(3,100)],5:other}
    episode.apply(initial,field(1,'new-episode')+field(2,20))
    self.assertEqual(text(decode(initial[83][0]),1),'new-episode');self.assertNotIn(3,decode(initial[83][0]))
    episode.apply(initial,cleared);self.assertNotIn(83,initial);self.assertIs(initial[5],other)

 def test_unknown_malformed_and_ambiguous_records_are_rejected_atomically(self):
  valid=field(1,'episode')
  bad=[field(10,1),field(10,0),field(1,'duplicate'),field(1,7),field(2,b'1'),field(2,2**31),field(2,1)+field(2,2),field(3,b'\x80'),field(3,2**40),field(4,2),field(5,b''),field(7,2**31),field(8,b'\xff'),field(9,2)]
  for suffix in bad:
   with self.subTest(suffix=suffix):
    initial={83:[field(1,'old')],5:[b'unchanged']};before=copy.deepcopy(initial)
    with self.assertRaises((ValueError,UnicodeError)):episode.apply(initial,valid+suffix)
    self.assertEqual(initial,before)
  with self.assertRaisesRegex(ValueError,'Unsupported dynamic state update'):local.dynamic_updates({},[message('EPISODESTATUSUNKNOWN',valid)])

 def test_get_events_and_mod_sim_pushes_continue_with_exactly_two_snapshots(self):
  class EpisodeFixture(NativeFixture):
   def __init__(self):super().__init__();self.episode=field(1,'episode')+field(2,10)+field(3,5);self.tickets=10;self.stored[6]=120
   def initial(self):
    initial=super().initial();initial[83]=[self.episode];initial[5][0]+=field(9,field(1,15)+field(2,self.tickets));return initial
   def rpc(self,service,method,payload=b''):
    if method not in ('GetEvents','RedeemGrindTicketsMulti'):return super().rpc(service,method,payload)
    self.calls.append(method)
    points=20 if method=='GetEvents' else 30
    self.episode=field(1,'episode')+field(2,points)+field(3,5)
    self._last_rpc_updates=[message('EPISODESTATUS',self.episode)]
    if method=='GetEvents':return {}
    self.tickets-=1;self.stored[6]-=10
    return {2:[field(2,field(1,field(1,15)+field(2,1)))],3:[self.player()]}
  session=EpisodeFixture()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('BattleRpc','GetEvents');self.assertTrue(session._smart_snapshot.valid)
   self.assertEqual(session._initial[83],[session.episode]);self.assertEqual(first(decode(session._initial[83][0]),2),20)
   session.rpc('BattleRpc','RedeemGrindTicketsMulti',field(1,field(1,IDENTIFIER)+field(2,1)))
   self.assertTrue(session._smart_snapshot.valid);self.assertEqual(session._initial[83],[session.episode])
   return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='episode-push-fixture'):
   profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertNotIn('snapshotIssue',result)
  self.assertEqual(session.calls,['GetInitialData','GetEvents','RedeemGrindTicketsMulti','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['localUpdates'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(next(row['current'] for row in profile['energy'] if row['type']==6),110)
  self.assertEqual(next(row['quantity'] for row in profile['currencies'] if row['type']==15),9)


if __name__=='__main__':unittest.main()
