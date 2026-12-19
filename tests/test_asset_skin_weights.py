import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from extract_cantina_assets import compressed_skin_weights,Glb,transform_maps,normalized_vertex_weights,compact_skin

class SkinWeightTests(unittest.TestCase):
 def test_two_influence_native_mesh_is_padded_to_gltf_four_component_attributes(self):
  glb=Glb();positions=np.zeros((3,3));glb.mesh('two-bone',positions,positions,np.zeros((3,2)),[(np.array([0,1,2]),None)],dict(indices=np.array([[0,1]]*3),weights=np.array([[.5,.5]]*3)))
  attributes=glb.meshes[0]['primitives'][0]['attributes']
  for name,width in [('JOINTS_0',2),('WEIGHTS_0',4)]:
   accessor=glb.accessors[attributes[name]];view=glb.views[accessor['bufferView']]
   self.assertEqual(accessor['type'],'VEC4');self.assertEqual(view['byteLength'],3*4*width)
  with self.assertRaises(ValueError):glb.accessor(np.zeros((3,2)),'VEC4')

 def test_fourth_weight_uses_remaining_quantized_weight_not_negative_integer_sum(self):
  indices,weights=compressed_skin_weights([5,10,7,31],[0,1,2,3,4],2)
  np.testing.assert_array_equal(indices,[[0,1,2,3],[4,0,0,0]])
  np.testing.assert_allclose(weights,[[5/31,10/31,7/31,9/31],[1,0,0,0]],rtol=1e-6)
  np.testing.assert_allclose(weights.sum(axis=1),[1,1])
 def test_completed_three_weights_do_not_consume_an_implicit_bone(self):
  indices,weights=compressed_skin_weights([10,10,11,31],[1,2,3,4],2)
  self.assertEqual(indices[1,0],4);self.assertEqual(weights[0,3],0)
 def test_malformed_streams_fail_instead_of_exporting_collapsed_vertices(self):
  for weights,indices,count in [([20,20],[0,1],1),([1,1,1],[0,1,2],1),([31],[0],2),([31],[0,1],1)]:
   with self.subTest(weights=weights,indices=indices,count=count):
    with self.assertRaises(ValueError):compressed_skin_weights(weights,indices,count)

 def test_standalone_character_activates_only_pooled_root_not_hidden_child_branches(self):
  from types import SimpleNamespace as N
  class Pointer:
   def __init__(self,path_id,value=None):self.m_PathID=path_id;self.value=value
   def read(self):return self.value
  class Transform:
   pass
  gameobjects=[];transforms={}
  for identifier,parent,enabled in [(1,0,False),(2,1,True),(3,1,False),(4,3,True)]:
   transform=Transform();transform.object_reader=N(path_id=100+identifier);transform.m_GameObject=Pointer(identifier)
   transform.m_Father=Pointer(100+parent,transforms.get(parent)) if parent else Pointer(0)
   go=N(m_IsActive=enabled,m_Components=[Pointer(100+identifier,transform)])
   transform.m_GameObject.value=go;transforms[identifier]=transform
   gameobjects.append(N(type=N(name='GameObject'),path_id=identifier,read=lambda go=go:go))
  _,_,_,_,scene_active=transform_maps(gameobjects)
  _,_,_,_,preview_active=transform_maps(gameobjects,activate_roots=True)
  self.assertFalse(scene_active(2))
  self.assertTrue(preview_active(1));self.assertTrue(preview_active(2))
  self.assertFalse(preview_active(3));self.assertFalse(preview_active(4))

class NativeSkinFormatsTests(unittest.TestCase):
 def test_unorm16_skin_values_use_native_channel_scale(self):
  result=normalized_vertex_weights([[27010,20784,9037,8704],[65535,0,0,0]],4)
  np.testing.assert_allclose(result.sum(axis=1),[1,1],atol=1e-6)
  self.assertEqual(result[1,0],1)
  np.testing.assert_array_equal(normalized_vertex_weights([[.5,.5]],0),[[.5,.5]])
 def test_unused_null_bones_are_removed_without_changing_positive_influences(self):
  skin=compact_skin([17,0,29],np.array([[0,2,1,99]]),np.array([[.25,.75,0,0]]))
  self.assertEqual(skin['bones'],[17,29]);np.testing.assert_array_equal(skin['indices'],[[0,1,0,0]])
  np.testing.assert_array_equal(skin['weights'],[[.25,.75,0,0]])

if __name__=='__main__':unittest.main()
