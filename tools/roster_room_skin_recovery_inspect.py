"""Bounded serialized mesh audit, exact 35 missing-weight cases; no source writes."""
from roster_room_skin_recovery_source import *
import gc
def main():
 cases={}
 for key,old in scope().items():
  s,basis,prior=own_source(key);meshes=[]
  for obj in s['objects']:
   if obj.type.name not in ['SkinnedMeshRenderer','MeshRenderer']:continue
   rr=obj.read();name=rr.m_GameObject.read().m_Name
   if name not in {r['name'] for r in basis['renderers']}:continue
   if obj.type.name=='MeshRenderer':continue
   m=rr.m_Mesh.read();t=rr.m_Mesh.read_typetree();pos,norm,uv,tri,h=source.mesh_arrays(m);data=t['m_VertexData'];channels=data['m_Channels'];compressed=t['m_CompressedMesh'];raw=data['m_DataSize'];raw=bytes(raw) if isinstance(raw,list) else raw
   meshes.append(dict(renderer=name,rendererPathId=str(obj.path_id),rendererTreeSha256=tree_sha(obj.read_typetree()),meshName=m.m_Name,meshPathId=str(rr.m_Mesh.m_PathID),meshTreeSha256=tree_sha(t),vertices=len(pos),rawMeshBytesSha256=sha(rr.m_Mesh.read().object_reader.get_raw_data()),channels=channels,streams=finite(getattr(h,'m_Streams',None)),vertexDataBytes=len(raw),vertexDataSha256=sha(raw),compressed={k:finite(v) for k,v in compressed.items() if 'Weight' in k or 'Bone' in k},variableWeights=finite(t['m_VariableBoneCountWeights']),streamData=finite(t['m_StreamData']),decodedWeightsMissing=h.m_BoneWeights is None,decodedIndicesWidth=len(h.m_BoneIndices[0]) if h.m_BoneIndices else 0,decodedIndexValues=sorted(set(i for row in (h.m_BoneIndices or []) for i in row)),bones=[dict(index=i,transformPathId=str(p.m_PathID),path=s['ids'].get(p.m_PathID,{}).get('path'),name=p.read().m_GameObject.read().m_Name,bindPose=source.mat(source.matrix4(bp))) for i,(p,bp) in enumerate(zip(rr.m_Bones,m.m_BindPose))],boneNameHashes=t['m_BoneNameHashes'],bonesAABB=finite(t['m_BonesAABB']),originalPositionsSha256=sha(pos.astype('<f4').tobytes())))
  cases[key]=dict(modelSha256=old['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],sourceAssetsFile=s['file'],sourceBundle=str(s['bundle']),avatarTreeSha256=tree_sha(s['avatar']),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),priorIdleReason=old['reason'],meshes=meshes);print(key,[(m['renderer'],m['channels'][12:14],m['decodedIndexValues']) for m in meshes if m['decodedWeightsMissing']],flush=True);gc.collect()
 dump(WORK/'serialized-audit.json',dict(baseCommit=BASE,scope=35,cases=cases,importPins=IMPORT_PINS))
 from roster_room_pose_remaining15_native import image,registered,disasm
 raw,pe=image();r=[x for x in registered(raw,pe) if 'Mesh::' in x['name'] and any(n in x['name'] for n in ['Bone','Skin','VertexAttribute','VertexBuffer'])]
 dump(WORK/'native-index.json',dict(engineSha256=sha(raw),icalls=[dict(x,assembly=disasm(raw,pe,x['rva'],320)) for x in r]));print([(x['name'],hex(x['rva'])) for x in r],flush=True)
if __name__=='__main__':main()
