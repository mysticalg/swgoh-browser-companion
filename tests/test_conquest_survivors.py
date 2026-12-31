"""Declared Conquest survivor state uses native wire lists and exact owned IDs."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from test_conquest_combat import party,packet
import battles,conquest_combat as combat,conquest_feats as feats
from protocol import field,decode,first,text


class ConquestSurvivorTests(unittest.TestCase):
 def test_named_survivors_are_sent_in_both_native_state_lists(self):
  initial,squad=party(('CADBANE','AURRA_SING'));states=combat.reported_survivors(initial,squad)
  payload=battles.win_payload(packet(),10,3,player_states=states)
  state=decode(first(decode(payload),2))
  self.assertEqual(state[6],state[7]);self.assertEqual({text(decode(raw),1) for raw in state[6]},{'CADBANE-owned','AURRA_SING-owned'})
  self.assertTrue(all(text(decode(raw),5)=='100' and first(decode(raw),15)==1 for raw in state[6]))
  self.assertTrue(all(not set(decode(raw))&{8,11,13,16,19} for raw in states),'No invented exact damage/HP fields')

 def test_wire_level_fake_server_can_now_verify_survivor_identity(self):
  initial,squad=party(('CADBANE','AURRA_SING'))
  class Server:
   progress=0
   def account(self):return dict(progress=self.progress)
   def rpc(self,service,method,payload):
    if method=='BattleStart':return {1:[packet()]}
    if method!='BattleFinish':raise AssertionError(method)
    state=decode(first(decode(payload),2))
    players={text(decode(raw),1) for raw in state.get(6,[]) if float(text(decode(raw),5) or '0')>0}
    squad={text(decode(raw),1) for raw in state.get(7,[])}
    if {'CADBANE-owned','AURRA_SING-owned'}<=players&squad:self.progress+=1
    return {}
  server=Server();battles.enter_and_report_win(server,b'fixture-entry',10,stars=3)
  self.assertEqual(server.progress,0)
  profile,_=battles.enter_and_report_win(server,b'fixture-entry',10,stars=3,player_states=combat.reported_survivors(initial,squad))
  self.assertEqual(profile['progress'],1)

 def test_unknown_owned_unit_and_duplicate_slots_are_rejected_before_entry(self):
  initial,squad=party()
  cells=decode(squad)[1]
  for bad in (field(1,field(1,'unknown')+field(2,'CADBANE:SEVEN_STAR')),field(1,cells[0])+field(1,cells[0])):
   with self.assertRaises(ValueError):combat.reported_survivors(initial,bad)

 def test_empty_and_oversize_party_are_rejected(self):
  initial,squad=party();cell=decode(squad)[1][0]
  for bad in (b'',b''.join(field(1,cell) for _ in range(6))):
   with self.assertRaises(ValueError):combat.reported_survivors(initial,bad)

 def test_survivor_state_option_is_restricted_to_explicit_three_star_conquest(self):
  class NoNetwork:
   def rpc(self,*args):raise AssertionError('Validation must precede entry')
  for mode,stars,states in ((1,3,(b'valid',)),(10,1,(b'valid',)),(10,3,[b'valid']),(10,3,(b'',))):
   with self.assertRaises(ValueError):battles.enter_and_report_win(NoNetwork(),b'entry',mode,stars=stars,player_states=states)

 def test_existing_payload_is_unchanged_when_no_survivor_option_is_requested(self):
  raw=packet();self.assertEqual(battles.win_payload(raw,10,3),battles.win_payload(raw,10,3,player_states=()))

 def test_only_survivor_routes_get_a_new_quarantine_version(self):
  survivor=dict(description='Win with Cad Bane and Aurra Sing surviving',current=0,target=1)
  other=dict(description='Attempt to inflict Blind 7 times',current=0,target=7)
  self.assertEqual(feats.stamp(survivor,100)[-1],'owned-conquest-survivors-v4')
  self.assertEqual(feats.stamp(other,100)[-1],'owned-conquest-criteria-v3-current-path-tags')


if __name__=='__main__':unittest.main()
