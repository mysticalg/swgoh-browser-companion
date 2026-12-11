"""Native prefab metadata and verified profile binding; no renderer/account claim."""
import unittest
from copy import deepcopy
import test_journey_input_unlocks as inputs
import journey_combat as combat
import journey_character_death_profile as profiles
import journey_death_callbacks as deaths
import journey_death_scheduler as scheduler
import journey_state
from protocol import field
ZAM='014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e'
BB8='c83a1a1cdafab7ad22af464c2f443cdc61e237b135b1aab40086bf2cbf55a507'

class NativeDeathAssetBindingTests(unittest.TestCase):
 def runtime(self):
  state,initial=inputs.NativeInputUnlockTests().inputs()
  # Controlled native definition inputs: model identity is independent of
  # skill/stat identity and is supplied explicitly, never inferred by name.
  data=combat.catalogue();owned=deepcopy(data['unit']['ZAMWESELL:FOUR_STAR']);owned['prefab']='char_zamwesell_pre'
  data=dict(data,unit=dict(data['unit'],**{'ZAMWESELL:FOUR_STAR':owned}))
  state['definitions'][0]['prefab']='char_bb8_pre'
  r=combat.from_native_inputs(state,initial,data)
  r.configure_native_targeting(dict(player=[dict(id='owned',slot=0,role=1)],opponent=[dict(id='enemy',slot=0,role=1)]),dict(player=4,opponent=0))
  r.configure_native_headless_death_callbacks(deaths.CallbackMode(1,'BattleUnitControllerPvePlayerModule','BattleUnitControllerPveOpponentModule',1,'NoOpBattleView','HeadlessUnitComponent','GameObjectHeadless'),{id:dict(summoned=False,transformed=False,active=True) for id in r.units})
  return r
 def options(self):
  return dict(asset_revisions={'owned':dict(prefab='char_zamwesell_pre',sourceSha256=ZAM),'enemy':dict(prefab='char_bb8_pre',sourceSha256=BB8)},renderer_free_owners={id:dict(owner_present=False,owner_native_loaded=False,prior_particle_states=0,prior_line_states=0) for id in ('owned','enemy')})
 def snapshot(self,r):return deepcopy((r.native_death_wait_profiles,getattr(r,'native_death_profile_bindings',None),r.trace))
 def test_decoded_unit_definition_retains_exact_server_prefab_field(self):
  raw=field(11,field(1,'UNIT:SEVEN_STAR')+field(2,'char_bb8_pre'))
  self.assertEqual(journey_state.adapt(raw)['definitions'][0]['prefab'],'char_bb8_pre')
 def test_bindings_connect_native_prefab_revision_and_renderer_free_gate(self):
  r=self.runtime();result=r.configure_native_asset_death_profiles(**self.options())
  self.assertEqual(result,dict(controllers=2,fullCombatReady=False,liveRevisionSelectionVerified=False))
  self.assertEqual(set(r.native_death_wait_profiles),{'owned','enemy'})
  for id in r.units:
   self.assertEqual(r.native_death_wait_profiles[id],scheduler.WaitProfile(.15000000596046448,.699999988079071,True,0))
   self.assertFalse(r.native_death_profile_bindings[id]['liveActorRendererVerified'])
   self.assertFalse(r.native_death_profile_bindings[id]['asset']['runtimeRendererJobsVerified'])
  self.assertFalse(r.full_encounter_ready)
 def test_cross_prefab_revision_does_not_bind_or_replace_any_profile(self):
  r=self.runtime();options=self.options();options['asset_revisions']['enemy']['sourceSha256']=ZAM;before=self.snapshot(r)
  with self.assertRaises(profiles.UnsupportedCharacterDeathProfile):r.configure_native_asset_death_profiles(**options)
  self.assertEqual(self.snapshot(r),before)
 def test_unknown_native_prefab_is_not_guessed_from_definition_name(self):
  r=self.runtime();r.native_input_units['owned']['prefab']=None;before=self.snapshot(r)
  with self.assertRaisesRegex(profiles.UnsupportedCharacterDeathProfile,'metadata'):r.configure_native_asset_death_profiles(**self.options())
  self.assertEqual(self.snapshot(r),before)
 def test_loaded_renderer_owner_remains_guarded_despite_known_asset_timings(self):
  r=self.runtime();options=self.options();options['renderer_free_owners']['enemy'].update(owner_present=True,owner_native_loaded=True);before=self.snapshot(r)
  with self.assertRaises(scheduler.UnsupportedDeathScheduler):r.configure_native_asset_death_profiles(**options)
  self.assertEqual(self.snapshot(r),before)
 def test_unknown_revision_and_incomplete_controller_maps_are_atomic(self):
  for change in ('revision','owner','asset'):
   r=self.runtime();options=self.options();before=self.snapshot(r)
   if change=='revision':options['asset_revisions']['enemy']['sourceSha256']='0'*64
   elif change=='owner':options['renderer_free_owners'].pop('enemy')
   else:options['asset_revisions'].pop('enemy')
   with self.assertRaises(profiles.UnsupportedCharacterDeathProfile):r.configure_native_asset_death_profiles(**options)
   self.assertEqual(self.snapshot(r),before)
 def test_four_new_asset_revisions_keep_independent_object_identity(self):
  rows=[('char_bb8_pre',BB8,-8699279895874104476,868575467205486359),('char_bb8_pre','1a171ec91f22f46598a740e730f19782a10f939174bfa6529bb1147eeb1f24c1',-8699279895874104476,868575467205486359),('char_tk_stormtrooper_pre','d0dfeba6ffd25fc6f6a823925831a6450adab93ccca0bba5d32f3c2480723a88',4751701158080700404,-5385785527403564116),('char_tk_stormtrooper_pre','971f79d24d0ab840de6c9fc0b5b7571df76fd9405ac21f743f917409d231f657',4751701158080700404,-5385785527403564116)]
  for name,digest,fsm,component in rows:
   p=profiles.profile_for(name,digest)
   self.assertEqual((p.fsm_path_id,p.component_path_id),(fsm,component))
   self.assertFalse(p.suppress_death_sequence);self.assertFalse(p.real_time)

if __name__=='__main__':unittest.main()
