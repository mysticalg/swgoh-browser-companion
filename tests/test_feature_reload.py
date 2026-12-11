"""Exercise the server updater without starting its HTTP listener or loading accounts."""
import ast
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


class FeatureReloadTests(unittest.TestCase):
 def test_resource_dependencies_are_reloaded_before_quest_runner(self):
  source=Path(__file__).resolve().parents[1]/'helper'/'server.py'
  function=next(n for n in ast.parse(source.read_text(encoding='utf8')).body if isinstance(n,ast.FunctionDef) and n.name=='reload_features')
  calls=[]
  dependencies=('energy_refills','receipt_state','traincraft','modquests','modfarm','modmanage','questmodlevels','upgrade_inventory','datacrons','lightspeed','galactic_power','fleet','objective_resources','scavenger','journey_state','journey_ability_grants','journey_npc_adapter','journey_runtime_state','journey_combat','journey_update_runtime','journey_encounter_route_runtime','journey_battle_end_runtime','journey_record_translation','journey_finish_request','journey_combat_update','verified_quest_battles','questmissions','questlevels','questshipments','questcollection','questskills','questgear','questcomplete','smart')
  modules={name:SimpleNamespace(__name__=name) for name in dependencies}
  imports=SimpleNamespace(reload=lambda module:calls.append(module.__name__),import_module=lambda name:calls.append(name))
  state=dict(session=None,profile=None,busy=True,error='old error')
  namespace=dict(importlib=imports,sys=SimpleNamespace(modules=modules),lock=threading.Lock(),state=state)
  exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
  namespace['reload_features']()
  for name in dependencies:self.assertEqual(calls.count(name),1,name)
  for name in dependencies[:-2]:self.assertLess(calls.index(name),calls.index('questcomplete'))
  self.assertLess(calls.index('journey_state'),calls.index('journey_combat'))
  self.assertLess(calls.index('journey_runtime_state'),calls.index('journey_combat'))
  self.assertLess(calls.index('journey_combat'),calls.index('verified_quest_battles'))
  self.assertLess(calls.index('questcomplete'),calls.index('actions'))
  self.assertFalse(state['busy']);self.assertIsNone(state['error'])

 def test_reload_failure_stops_with_a_restart_message(self):
  source=Path(__file__).resolve().parents[1]/'helper'/'server.py'
  function=next(n for n in ast.parse(source.read_text(encoding='utf8')).body if isinstance(n,ast.FunctionDef) and n.name=='reload_features')
  state=dict(busy=True,error=None)
  namespace=dict(importlib=SimpleNamespace(import_module=Mock(side_effect=RuntimeError('unavailable'))),sys=SimpleNamespace(modules={}),lock=threading.Lock(),state=state)
  exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
  namespace['reload_features']()
  self.assertFalse(state['busy']);self.assertIn('Restart the companion',state['error'])


if __name__=='__main__':unittest.main()
