"""One exact original hull; never runs the old room/all83 exporter entrypoint."""
from ship_hangar_tie_silencer_source import *
import copy
from export_roster_room_source_evidence import glb as parse_glb,node_worlds
def main():
 defs=definitions();dump(OUT/'source/unitdef.json',defs);env,path,file=load_bundle(DEFAULT_CACHE,'tie_silencer_pre')
 if sha(path.read_bytes())!=BUNDLE_SHA:raise ValueError('Exact native prefab bundle revision changed')
 container='assets/resourcestobundle/base/unit/ship/tiesilencer/'+PREFAB+'.prefab';ptr=dict(env.container.items()).get(container)
 if ptr is None:raise ValueError('Exact original prefab container missing')
 objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True);root=bygo[ptr.path_id];rid=root.object_reader.path_id
 if gos[root.m_GameObject.m_PathID].m_Name!=PREFAB or root.m_Father.m_PathID:raise ValueError('Native container/root pointer mismatch')
 M=world(rid);F=REFLECTION;exporter.OUT=OUT;g=exporter.NativeGlb();hierarchy=[];node_ids={};renderers=[]
 def visit(tid):
  t=trs[tid];go=gos[t.m_GameObject.m_PathID];index=len(g.nodes);node_ids[tid]=index;local=np.eye(4) if tid==rid else F@local_matrix(t)@F;node=dict(name=go.m_Name,matrix=local.reshape(16,order='F').tolist(),extras=dict(sourceTransformId=str(tid),sourceGameObjectId=str(go.object_reader.path_id),authoredActiveSelf=bool(go.m_IsActive)));g.nodes.append(node);hierarchy.append(dict(transformId=str(tid),gameObjectId=str(go.object_reader.path_id),parentTransformId=str(t.m_Father.m_PathID),name=go.m_Name,sourceLocalMatrix=local_matrix(t).reshape(16,order='F').tolist(),sourceWorldMatrix=world(tid).reshape(16,order='F').tolist(),displayLocalMatrix=local.reshape(16,order='F').tolist(),active=bool(active(go.object_reader.path_id)),authoredActiveSelf=bool(go.m_IsActive)))
  children=[visit(p.m_PathID) for p in t.m_Children]
  if children:node['children']=children
  return index
 visit(rid)
 for o in objects:
  if o.type.name not in ['MeshRenderer','SkinnedMeshRenderer']:continue
  if o.type.name!='MeshRenderer':raise ValueError('Unexpected weighted/animated skin; static rigid recipe not admitted')
  r=o.read();go=r.m_GameObject.read();tid=bygo[go.object_reader.path_id].object_reader.path_id
  if not r.m_Enabled or not active(go.object_reader.path_id):continue
  components=[p.read() for p in go.m_Components];mf=next(c for c in components if type(c).__name__=='MeshFilter');mesh=mf.m_Mesh.read();pos,norm,uv,tri,h=mesh_arrays(mesh);colors=np.asarray(h.m_Colors if h.m_Colors is not None else [],dtype='<f4');mats=[g.material(p.read()) for p in r.m_Materials];pos=pos.copy();norm=norm.copy();pos[:,2]*=-1;norm[:,2]*=-1
  if colors.size:g.source_colors[go.m_Name]=colors
  if len(tri)!=len(mats):raise ValueError('Original submesh/material mapping differs')
  mesh_index=g.mesh(go.m_Name,pos,norm,uv,[(a.reshape(-1,3)[:,[0,2,1]].reshape(-1),material) for a,material in zip(tri,mats)]);g.nodes[node_ids[tid]]['mesh']=mesh_index;g.nodes[node_ids[tid]]['extras']['sourceRendererId']=str(o.path_id)
  renderers.append(dict(rendererId=str(o.path_id),gameObjectId=str(go.object_reader.path_id),transformId=str(tid),displayNodeIndex=node_ids[tid],name=go.m_Name,meshId=str(mf.m_Mesh.m_PathID),meshSha256=sha(mesh.object_reader.get_raw_data()),rendererSha256=sha(o.get_raw_data()),vertices=len(pos),sourceColorComponents=int(colors.size),boneIds=[],sourcePositionSha256=sha(mesh_arrays(mesh)[0].astype('<f4').tobytes()),sourceNormalSha256=sha(mesh_arrays(mesh)[1].astype('<f4').tobytes()),sourceUvSha256=sha(uv.astype('<f4').tobytes()),materials=[dict(pathId=str(p.m_PathID),fileId=p.m_FileID,serializedSha256=sha(p.read().object_reader.get_raw_data()),shader=p.read().m_Shader.read().m_ParsedForm.m_Name,shaderSha256=sha(p.read().m_Shader.read().object_reader.get_raw_data())) for p in r.m_Materials]))
 source_files=[]
 for source_path,bundle in env.files.items():
  source_files.append(dict(path=source_path,sha256=sha(Path(source_path).read_bytes()),assetFiles=list(bundle.files)))
 for receipt in renderers:
  obj=next(o for o in objects if str(o.path_id)==receipt['rendererId']);renderer=obj.read();go=renderer.m_GameObject.read();mf=next(p.read() for p in go.m_Components if type(p.read()).__name__=='MeshFilter');receipt['meshFileId']=mf.m_Mesh.m_FileID;receipt['meshAssetFile']=mf.m_Mesh.read().object_reader.assets_file.name
  for entry,pointer in zip(receipt['materials'],renderer.m_Materials):
   material=pointer.read();entry['assetFile']=material.object_reader.assets_file.name;entry['shaderPathId']=str(material.m_Shader.m_PathID);entry['shaderFileId']=material.m_Shader.m_FileID;entry['shaderAssetFile']=material.m_Shader.read().object_reader.assets_file.name
 dump(OUT/'source/dependencies.json',dict(files=source_files,externals=[dict(path=e.path,guid=str(e.guid),type=e.type) for e in root.object_reader.assets_file.externals],renderers=renderers,policy='Resolved exact external CAB pointers; hashes describe loaded dependency revisions, not newest-mtime identity proof. Full shader/mesh/texture identities separately verified.'))
 body=[r for r in renderers if any(m['shader']=='Custom/MatCap/Master Lit Ship' for m in r['materials'])]
 if len(body)!=1 or body[0]['name']!='tie_silencer_mesh':raise ValueError('Exact original hull shader/renderer unavailable')
 oldcat=json.loads((ACTOR/'assets/ship-hangar/catalogue.json').read_bytes());old_shader=json.loads((ACTOR/'assets/ship-hangar/shader-source/catalogue.json').read_bytes())['Custom/MatCap/Master Lit Ship']
 if body[0]['materials'][0]['shaderSha256']!=old_shader['serializedSha256']:raise ValueError('Native hull shader instructions differ from pinned shared implementation')
 alias=[];alias_receipts=[]
 for prefab,r in oldcat['models'].items():
  old_path='assets/ship-hangar/models/'+r['key']+'.json';alias_receipts.append(dict(prefab=prefab,dependency=pin(old_path)));old=json.loads((ACTOR/old_path).read_bytes())
  if any(m['meshSha256']==body[0]['meshSha256'] for m in old['sourceMeshes']):alias.append(prefab)
 if alias:raise ValueError('Original hull already has a source-proven alias; reuse receipt required '+str(alias))
 shared=[]
 for image in g.images:
  meta=image['extras'];relative=meta['file'];old=ACTOR/'assets/ship-hangar'/relative
  if old.exists() and sha(old.read_bytes())==meta['pngSha256']:
   receipt=pin('assets/ship-hangar/'+relative,binary=True);shared.append(dict(file=relative,sha256=meta['pngSha256'],dependency=receipt));image['uri']='../../ship-hangar/'+relative;p=OUT/relative
   if not p.resolve().is_relative_to(OUT.resolve()) or sha(p.read_bytes())!=meta['pngSha256']:raise ValueError('Unsafe generated texture cleanup')
   p.unlink()
 target=OUT/'models/tie_silencer.glb';g.write(target,dict(sourceBundle='tie_silencer_pre',sourceBundleSha256=BUNDLE_SHA,nativePrefab=PREFAB,sourceContainer=container,sourceRootGameObjectId=str(ptr.path_id),sourceRootTransformId=str(rid),nativeRootWorld=M.reshape(16,order='F').tolist(),normalization=None,pose='original-prefab-reference-static',sourceToDisplay='Fz*inverse(prefabRootWorld)*rendererWorld*rawPosition; original hierarchy Fz*local*Fz; no body/unit normalization'))
 raw,doc,access=parse_glb(target);parents,w=node_worlds(doc);bounds=[];hull=[];vertices=0
 for i,node in enumerate(doc['nodes']):
  if 'mesh' not in node:continue
  for p in doc['meshes'][node['mesh']]['primitives']:
   pos=access(p['attributes']['POSITION']);v=(w(i)@np.column_stack([pos,np.ones(len(pos))]).T).T[:,:3];bounds.append(v);vertices+=len(pos)
   if node['name']=='tie_silencer_mesh':hull.append(v)
 points=np.concatenate(bounds);hp=np.concatenate(hull);record=dict(key='tie_silencer',prefab=PREFAB,bundle='tie_silencer_pre',bundleSha256=BUNDLE_SHA,assetFile=file,file='models/tie_silencer.glb',sha256=sha(raw),bytes=len(raw),vertices=vertices,meshes=len(doc['meshes']),bounds=dict(min=points.min(0).tolist(),max=points.max(0).tolist()),hullBounds=dict(min=hp.min(0).tolist(),max=hp.max(0).tolist()),materialShaders=sorted({m['extras']['nativeMaterial']['shader'] for m in doc['materials']}),pose='original-prefab-reference-static',originalSourceUnitScale=1,normalization=None)
 components=[]
 for o in objects:
  if o.type.name in ['Animator','Animation'] or o.type.name=='MonoBehaviour':
   t=o.read_typetree();name=o.type.name
   if name=='MonoBehaviour':name=o.read().m_Script.read().m_ClassName
   components.append(dict(type=name,pathId=str(o.path_id),serializedSha256=sha(o.get_raw_data()),native=json_safe(t)))
 native=dict(bundlePath=str(path),bundleSha256=BUNDLE_SHA,assetFile=file,container=container,containerRootGameObjectId=str(ptr.path_id),rootTransformId=str(rid),rootWorldMatrix=M.reshape(16,order='F').tolist(),hierarchy=hierarchy,renderers=renderers,components=components,shaderReuse=dict(serializedSha256=old_shader['serializedSha256'],wholeSerializedShaderEqual=True,dependency=PINS['assets/ship-hangar/shader-source/catalogue.json']),aliasAudit=dict(oldPrefabs=len(oldcat['models']),sameOriginalHullMeshPrefabs=alias,policy='Exact body mesh serialized hash comparison; no names/portraits/crew approximation'),omittedOptionalEffects=[dict(rendererId=r['rendererId'],name=r['name'],reason='Original additive shader requires COLOR; serialized mesh has none. No fabricated white/default stream.') for r in renderers if r['sourceColorComponents']==0 and r!=body[0]])
 native['aliasAudit']['pinnedReceipts']=alias_receipts
 dump(OUT/'source/prefab.json',native);owned=[dict(file=p.relative_to(OUT).as_posix(),sha256=sha(p.read_bytes())) for p in sorted(OUT.rglob('*')) if p.is_file() and p.suffix in ['.glb','.png']];cap=dict(schema='exact-tie-silencer-capability/1',baseCommit=BASE,definition=defs['definition'],definitionSourceSha256=DEFS_SHA,model=record,ready=True,readiness='Original complete rigid reference hull with exact pinned Master Lit Ship shader; optional unproved COLOR flames omitted',ownedAssets=owned,sharedBaseTextures=shared,prefabSourceFile='source/prefab.json',prefabSourceSha256=sha((OUT/'source/prefab.json').read_bytes()),definitionProofFile='source/unitdef.json',definitionProofSha256=sha((OUT/'source/unitdef.json').read_bytes()),dependencies=PINS,upstreamCommits=['c3b8aeb6b881648fc38e6c14e2c5af177bc084db',PIN],runtime='Inject original createHangarCache/native material factory; no renderer/context/timer/account source created',sourceDomain='Original Unity prefab units, Fz once, native UV numbers; old raw/Gamma texture/shader/output contract unchanged')
 dump(OUT/'capability.json',cap);print(json.dumps(dict(prefab=PREFAB,vertices=vertices,bounds=record['bounds'],hullBounds=record['hullBounds'],hierarchyNodes=len(hierarchy),sharedTextures=len(shared),ownedAssets=len(owned),shaderHash=old_shader['serializedSha256'])),flush=True)

def json_safe(v):
 if isinstance(v,dict):return {k:str(x) if k=='m_PathID' else json_safe(x) for k,x in v.items()}
 if isinstance(v,(list,tuple)):return [json_safe(x) for x in v]
 if isinstance(v,bytes):return dict(bytes=len(v),sha256=sha(v))
 if isinstance(v,float) and not np.isfinite(v):return str(v)
 return v
if __name__=='__main__':main()
