"""Native squad-scoped counters, checked against the original module branches."""
from test_coliseum_upgrades import setUpModule
import unittest
from test_journey_combat import combat
import journey_squad_blackboard as boards

EPSILON=1.401298464324817e-45


def effect(kind=35,side=4,**changes):
 row=dict(id='fixture-squad-effect',type=kind,target=[dict(battleSide=side)],
          blackboardName='counter',param=[],applyType=1,additiveAmountDecimal=10000,
          multiplierAmountDecimal=0,contextMultiplierDecimal=0)
 row.update(changes);return row


class SquadBlackboards(unittest.TestCase):
 def apply(self,board,row,**changes):
  calls=[]
  args=dict(owner_id='boss',owner_side='opponent',targets=('a','b'),scalar=0,
            chance_failures=set(),emit=lambda *a,**k:calls.append(a),on_change=lambda:calls.append('changed'))
  args.update(changes)
  result=board.apply(row,**args)
  return result,calls

 def test_player_scope_updates_once_for_multiple_qualified_units(self):
  board=boards.SquadBlackboards(epsilon=EPSILON)
  result,calls=self.apply(board,effect(),chance_failures={'a'})
  self.assertEqual(board.values,{'player':{'counter':1.0},'opponent':{}})
  self.assertEqual(result,{'a':1.0,'b':1.0})
  self.assertEqual(calls[-1],'changed')
  self.assertEqual(len([c for c in calls if c!='changed']),2)

 def test_relative_ally_enemy_sides_use_the_owner_not_the_first_target(self):
  for side,chosen in [(2,'opponent'),(3,'player'),(4,'player'),(5,'opponent'),(1,'player')]:
   with self.subTest(side=side):
    board=boards.SquadBlackboards(epsilon=EPSILON)
    self.apply(board,effect(side=side))
    self.assertEqual(board.values[chosen]['counter'],1)

 def test_override_uses_current_context_and_separate_float_operations(self):
  board=boards.SquadBlackboards(epsilon=EPSILON);board.values['player']['counter']=10
  row=effect(param=['BLACKBOARD_OVERRIDE'],multiplierAmountDecimal=5000,
             additiveAmountDecimal=20000,contextMultiplierDecimal=30000)
  self.apply(board,row,scalar=4)
  self.assertEqual(board.values['player']['counter'],19)

 def test_native_direction_compares_delta_to_old_for_an_addition(self):
  board=boards.SquadBlackboards(epsilon=EPSILON);board.values['player']['counter']=10
  _,calls=self.apply(board,effect(),targets=('a',))
  self.assertEqual(board.values['player']['counter'],11)
  self.assertEqual(calls[0][0],105) # Native reported direction, despite positive net change.

 def test_queries_zero_only_failed_chance_targets(self):
  board=boards.SquadBlackboards(epsilon=EPSILON);board.values['player']['counter']=13
  result,calls=self.apply(board,effect(36,param=['ODD']),chance_failures={'b'})
  self.assertEqual(result,{'a':1.0,'b':0.0});self.assertEqual(calls,[])

 def test_compare_uses_another_board_value_and_leaves_both_intact(self):
  board=boards.SquadBlackboards(epsilon=EPSILON);board.values['player'].update(counter=3,other=5)
  result,_=self.apply(board,effect(41,param=['LESS_THAN'],blackboardCompareName='other'))
  self.assertEqual(result,{'a':1.0,'b':1.0})
  self.assertEqual(board.values['player'],dict(counter=3,other=5))

 def test_limit_registers_lifetime_and_clamps_before_change_callback(self):
  board=boards.SquadBlackboards(epsilon=EPSILON);board.values['player']['counter']=13
  observed=[]
  self.apply(board,effect(43,param=['MAX_STAT_LIMIT'],additiveAmountDecimal=100000),
             install_limit=lambda *args:observed.append(('install',args[2],args[3])),
             on_change=lambda:observed.append(('change',board.values['player']['counter'])))
  self.assertEqual(observed,[('install','player',10.0),('change',10.0)])
  self.apply(board,effect(additiveAmountDecimal=50000));self.assertEqual(board.values['player']['counter'],10)
  board.remove_limit('player','counter','fixture-squad-effect')
  self.apply(board,effect(additiveAmountDecimal=50000));self.assertEqual(board.values['player']['counter'],15)

 def test_missing_side_or_unknown_flag_never_invents_a_scope(self):
  for row in [effect(side=0),effect(param=['UNKNOWN']),effect(type=34),effect(41),effect(43)]:
   with self.subTest(row=row),self.assertRaises(boards.UnsupportedSquadBlackboard):
    self.apply(boards.SquadBlackboards(epsilon=EPSILON),row)


if __name__=='__main__':unittest.main()
